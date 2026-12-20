"""TNT-SLOP-001: reproducible observational cohort and card-inclusion analysis."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import re
import platform
from collections import Counter, defaultdict
from datetime import date, timedelta
from itertools import combinations
from pathlib import Path

import numpy as np

from sim.ingestion.deck_identity import Resolver, name_key
from sim.ingestion.tnt_slop_acquire import ROOT, dump
from sim.analysis.build_deckbuild008_package_census import fisher_two_sided, wilson, bh
from sim.validation.run_classification import RunClass, format_run_banner

COHORTS = ("strict", "broad", "broad_only", "outside", "overall")
PERIODS = ("all", "30d", "60d", "90d", "top_cut")


def month_labels(start,end):
    d=date.fromisoformat(start).replace(day=1);last=date.fromisoformat(end)
    result=[]
    while d<=last:
        result.append(d.strftime("%Y-%m"))
        d=date(d.year+(d.month==12),1 if d.month==12 else d.month+1,1)
    return result


def multiset(deck):
    return Counter({c["oracle_id"]:c["quantity"] for c in deck["cards"]})


def share(a,b):
    return sum((a & b).values())


def classify(shared, config):
    strict = math.ceil(config["strict_threshold"]*98)
    broad = math.ceil(config["broad_threshold"]*98)
    return "strict" if shared >= strict else "broad_only" if shared >= broad else "outside"


def rate(k,n):
    if not n:
        return {"count":k,"denominator":n,"fraction":None,"ci95":[None,None]}
    lo,hi=wilson(k,n)
    return {"count":k,"denominator":n,"fraction":k/n,"ci95":[max(0,lo),min(1,hi)]}


def inclusion_class(p):
    if p is None:return "Unavailable"
    for threshold,label in [(0.95,"Locked core"),(0.80,"Archetype standard"),(0.60,"Preferred inclusion"),
                            (0.40,"Contested slot"),(0.20,"Flex choice"),(0.05,"Spice"),(0,"Experimental")]:
        if p >= threshold:return label


def category(c, config):
    n=c["name"]
    signatures=[group for group,names in config["signature_packages"].items() if n in names]
    typ=c["type_line"]
    text=c.get("oracle_text", "")+"\n".join(f.get("oracle_text", "") for f in c.get("card_faces", []))
    tags=[]
    if "Land" in typ:tags.append("land / land face")
    if re.search(r"[Aa]dd .*\{[WUBRGC]|[Aa]dd .*mana", text) or "Treasure token" in text:tags.append("mana / resource")
    if "search your library" in text.lower():tags.append("tutor / access")
    if re.search(r"[Cc]ounter target .*spell|[Cc]ounter target spell", text):tags.append("stack interaction")
    if re.search(r"[Dd]raw .*card", text):tags.append("card advantage / selection")
    if re.search(r"[Dd]estroy .*target|[Ee]xile .*target|[Rr]eturn .*target", text):tags.append("removal / bounce / recursion")
    if "Flash" in text or "as though they had flash" in text:tags.append("timing / flash")
    if "Creature" in typ:tags.append("creature / body")
    if n in {"Silence","Grand Abolisher","Voice of Victory","Ranger-Captain of Eos"}:tags.append("proactive protection")
    if n=="Notion Thief":tags.append("reactive draw denial")
    return signatures+tags or [typ.split(" — ")[0]]


def review_flags(deck):
    names={c["name"] for c in deck["cards"]}
    flags=[]
    if "Basalt Monolith" in names and "Kinnan, Bonder Prodigy" in names or "Power Artifact" in names and bool(names & {"Grim Monolith","Basalt Monolith"}):
        flags.append("Monolith package")
    if "Ad Nauseam" in names or len(names & {"Necropotence","Lion's Eye Diamond","Culling the Weak","Bolas's Citadel"})>=2:
        flags.append("Turbo markers")
    if len(names & {"Entomb","Reanimate","Animate Dead","Necromancy","Dance of the Dead"})>=2:
        flags.append("Reanimation package")
    if "Birthing Pod" in names and bool(names & {"Abhorrent Oculus","Formidable Speaker","Recruiter of the Guard","Imperial Recruiter"}):
        flags.append("Creature toolbox package")
    if "Gaea's Cradle" in names and len(names & {"Oboro Breezecaller","Springheart Nantuko","Earthcraft","Ashaya, Soul of the Wild","Quirion Ranger","Scryb Ranger"})>=2:
        flags.append("Tree Farm markers")
    return flags


def write_csv(path, rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    fields=list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", newline="") as f:
        writer=csv.DictWriter(f,fieldnames=fields,lineterminator="\n")
        writer.writeheader()
        writer.writerows({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v for k,v in r.items()} for r in rows)


def interval_appearances(decks, period, cutoff):
    selected=[]
    for d in decks:
        apps=d["eligible_appearances"]
        if period.endswith("d"):
            start=(date.fromisoformat(cutoff)-timedelta(days=int(period[:-1])-1)).isoformat()
            apps=[a for a in apps if start<=a["date"]<=cutoff]
        elif period=="top_cut":apps=[a for a in apps if a["top_cut"] is True]
        if apps:selected.append((d,apps))
    return selected


def inclusion_grid(decks, vocabulary, config):
    """Distinct composition, registration, and equal-pilot/equal-version estimates."""
    index={oid:i for i,oid in enumerate(vocabulary)}
    grid={}
    rng=np.random.default_rng(config["bootstrap_seed"])
    for cohort in COHORTS:
        group=[d for d in decks if cohort=="overall" or
               cohort=="broad" and d["cohort"] in {"strict","broad_only"} or d["cohort"]==cohort]
        grid[cohort]={}
        for period in PERIODS:
            selected=interval_appearances(group,period,config["end"])
            unique=Counter();registrations=Counter();pilot_decks=defaultdict(set)
            by_hash={d["deck_hash"]:d for d,_ in selected}
            for d,apps in selected:
                ids=set(multiset(d))
                unique.update(ids)
                registrations.update({oid:len(apps) for oid in ids})
                for a in apps:pilot_decks[a["pilot_id"]].add(d["deck_hash"])
            n=len(selected);nreg=sum(len(apps) for _,apps in selected);npil=len(pilot_decks)
            pilot_matrix=np.zeros((npil,len(vocabulary)))
            for i,hashes in enumerate(pilot_decks.values()):
                for h in hashes:
                    for oid in multiset(by_hash[h]):pilot_matrix[i,index[oid]]+=1/len(hashes)
            means=pilot_matrix.mean(axis=0) if npil else np.full(len(vocabulary),np.nan)
            # Equal-pilot bootstrap for all-time primary estimates. Other periods
            # retain pilot point estimates, counts, and Wilson intervals for decks.
            if npil and period=="all":
                weights=rng.multinomial(npil,np.full(npil,1/npil),size=config["bootstrap_trials"])
                estimates=weights @ pilot_matrix / npil
                bounds=np.quantile(estimates,[.025,.975],axis=0)
            else:bounds=None
            rows={}
            for oid,j in index.items():
                rows[oid]={"unique_decks":rate(unique[oid],n),"registrations":rate(registrations[oid],nreg),
                    "pilot_weighted":{"pilot_denominator":npil,
                      "effective_inclusion_count":float(means[j]*npil) if npil else None,
                      "fraction":float(means[j]) if npil else None,
                      "ci95":[float(bounds[0,j]),float(bounds[1,j])] if bounds is not None else [None,None]}}
            grid[cohort][period]={"unique_decks":n,"registrations":nreg,"pilots":npil,"cards":rows}
        print("statistics",cohort,len(group),flush=True)
    return grid


def monthly_grid(decks, ids, config):
    records=[]
    for month in month_labels(config["start"],config["end"]):
        for cohort in ("strict","broad","overall"):
            group=[d for d in decks if any(a["date"].startswith(month) for a in d["eligible_appearances"]) and
                   (cohort=="overall" or d["cohort"]=="strict" or cohort=="broad" and d["cohort"]=="broad_only")]
            for name,oid in ids.items():
                records.append({"month":month,"cohort":cohort,"card":name,**rate(sum(oid in multiset(d) for d in group),len(group))})
    return records


def paired_pilot_trends(decks, ids, cutoff):
    end=date.fromisoformat(cutoff)
    start_recent=(end-timedelta(days=29)).isoformat();start_old=(end-timedelta(days=89)).isoformat()
    result=[]
    for cohort in ("strict","broad"):
        before={};after={}
        for d in decks:
            if d["cohort"]!="strict" and not (cohort=="broad" and d["cohort"]=="broad_only"):continue
            for a in d["eligible_appearances"]:
                if not start_old<=a["date"]<=cutoff:continue
                target=after if a["date"]>=start_recent else before
                pid=a["pilot_id"]
                if pid not in target or (a["date"],a["tournament_id"])>target[pid][0]:target[pid]=((a["date"],a["tournament_id"]),d)
        common=sorted(before.keys() & after.keys())
        for name,oid in ids.items():
            added=dropped=kept=absent=0
            for pid in common:
                old=oid in multiset(before[pid][1]);new=oid in multiset(after[pid][1])
                added+=not old and new;dropped+=old and not new;kept+=old and new;absent+=not old and not new
            discordant=added+dropped
            p=min(1,2*sum(math.comb(discordant,i) for i in range(min(added,dropped)+1))/2**discordant) if discordant else 1
            result.append({"cohort":cohort,"card":name,"paired_pilots":len(common),"added":added,"dropped":dropped,
                "retained":kept,"absent_both":absent,"exact_paired_p":p,"definition":"latest observed version per pilot in days 31-90 versus days 1-30"})
    return result


def md(headers,rows):
    esc=lambda x:str(x).replace("|","\\|").replace("\n"," ")
    return "| "+" | ".join(map(esc,headers))+" |\n| "+" | ".join("---" for _ in headers)+" |\n"+"\n".join("| "+" | ".join(map(esc,row))+" |" for row in rows)


def display(r):
    return "unavailable (n=0)" if r["fraction"] is None else f"{r['count']}/{r['denominator']} ({100*r['fraction']:.1f}%)"


def analyze(config):
    print(format_run_banner(RunClass.TOURNAMENT_CALIBRATION,True,False),flush=True)
    data=ROOT/config["dataset_path"];source=ROOT/config["deck_dataset_path"];out=ROOT/config["results_path"]
    out.mkdir(parents=True,exist_ok=True)
    oracle=json.loads((source/"oracle_cards.json").read_text())
    resolver=Resolver(oracle["cards"],oracle["exact_name_bindings"])
    anchor=json.loads((source/"anchor.json").read_text());personal=json.loads((source/"glacial_factory.json").read_text())
    decks=json.loads((source/"unique_decks.json").read_text())
    excluded_events=[]
    for d in decks:
        d["eligible_appearances"]=[]
        for a in d["appearances"]:
            if re.search(config.get("exclude_event_regex",r"(?!x)x"),a["tournament_name"],re.I):
                excluded_events.append(dict(a,reason="explicit non-cEDH event label"))
            else:d["eligible_appearances"].append(a)
        d["eligibility_status"]="eligible" if d["eligible_appearances"] else "excluded_event_only"
    population=[d for d in decks if d["eligible_appearances"]]
    ref=multiset(anchor);person=multiset(personal)
    counts=Counter(oid for d in population for oid in multiset(d))
    ubiquitous={oid for oid,k in counts.items() if k/len(population)>=config["ubiquitous_staple_threshold"]}
    is_land=lambda oid:any("Land" in f.get("type_line","") for f in resolver.cards[oid].get("card_faces",[])) or "Land" in resolver.cards[oid]["type_line"]
    nonland_ref=Counter({oid:q for oid,q in ref.items() if not is_land(oid)})
    nostaple_ref=Counter({oid:q for oid,q in ref.items() if oid not in ubiquitous})
    signatures={group:{resolver.resolve(n)["oracle_id"] for n in names} for group,names in config["signature_packages"].items()}
    signature_union=set.union(*signatures.values())
    for d in decks:
        cards=multiset(d);shared=share(cards,ref)
        nonland=Counter({oid:q for oid,q in cards.items() if not is_land(oid)})
        nostaple=Counter({oid:q for oid,q in cards.items() if oid not in ubiquitous})
        d.update(cohort=classify(shared,config),reference_shared_cards=shared,reference_similarity=shared/98,
            nonland_shared_cards=share(nonland,nonland_ref),nonland_reference_denominator=sum(nonland_ref.values()),
            nonland_similarity=share(nonland,nonland_ref)/sum(nonland_ref.values()),
            jaccard_similarity=shared/sum((cards|ref).values()),
            no_staples_shared_cards=share(nostaple,nostaple_ref),no_staples_reference_denominator=sum(nostaple_ref.values()),
            no_staples_similarity=share(nostaple,nostaple_ref)/sum(nostaple_ref.values()) if nostaple_ref else None,
            signature_scores={g:{"count":len(set(cards)&ids),"denominator":len(ids),"fraction":len(set(cards)&ids)/len(ids)} for g,ids in signatures.items()},
            signature_similarity=len(set(cards)&signature_union)/len(signature_union),
            signature_anchor_shared=len(set(cards)&signature_union&set(ref)),
            signature_anchor_denominator=len(signature_union&set(ref)),archetype_review_flags=review_flags(d))
        d["ambiguous_archetype_review"]=d["cohort"]!="outside" and bool(d["archetype_review_flags"])
    dump(source/"classified_decks.json",decks)
    for cohort in COHORTS:
        group=[d for d in population if cohort=="overall" or cohort=="broad" and d["cohort"] in {"strict","broad_only"} or d["cohort"]==cohort]
        dump(source/(cohort+"_cohort.json"),group)
    dump(data/"event_exclusions.json",excluded_events)
    ids=set(counts)|set(person)|{resolver.resolve(n)["oracle_id"] for n in config["focus_cards"]}
    vocabulary=sorted(ids,key=lambda oid:resolver.cards[oid]["name"])
    grid=inclusion_grid(population,vocabulary,config)
    dump(out/"card_inclusion.json",{"cohorts":grid,"uncertainty":"Wilson for deck/registration counts; all-time equal-pilot bootstrap; not population-random sampling"})
    focus={n:resolver.resolve(n)["oracle_id"] for n in config["focus_cards"]}
    monthly=monthly_grid(population,focus,config);paired=paired_pilot_trends(population,focus,config["end"])
    dump(out/"focus_trends.json",{"monthly":monthly,"paired_pilots":paired})
    write_csv(out/"focus_monthly.csv",monthly);write_csv(out/"focus_paired_pilots.csv",paired)
    rows=[];long_rows=[];pvalues=[]
    for oid in vocabulary:
        c=resolver.cards[oid]
        row={"card":c["name"],"oracle_id":oid,"strategic_category":"; ".join(category(c,config))}
        for cohort in COHORTS:
            for period in PERIODS:
                rr=grid[cohort][period]["cards"][oid]
                prefix=cohort if period=="all" else cohort+"_"+period
                for scheme,estimate in rr.items():
                    long_rows.append({"card":c["name"],"oracle_id":oid,"cohort":cohort,"period":period,"weighting":scheme,**estimate})
                r=rr["unique_decks"]
                row.update({prefix+"_count":r["count"],prefix+"_n":r["denominator"],prefix+"_pct":None if r["fraction"] is None else 100*r["fraction"],prefix+"_ci95":r["ci95"]})
                if period=="all":
                    row[prefix+"_registration_pct"]=100*rr["registrations"]["fraction"] if rr["registrations"]["fraction"] is not None else None
                    row[prefix+"_registration_n"]=rr["registrations"]["denominator"]
                    row[prefix+"_pilot_weighted_pct"]=100*rr["pilot_weighted"]["fraction"] if rr["pilot_weighted"]["fraction"] is not None else None
                    row[prefix+"_pilot_n"]=rr["pilot_weighted"]["pilot_denominator"]
                    row[prefix+"_pilot_ci95"]=rr["pilot_weighted"]["ci95"]
            row[cohort+"_classification"]=inclusion_class(grid[cohort]["all"]["cards"][oid]["unique_decks"]["fraction"])
        overall=grid["overall"]["all"]["cards"][oid]["unique_decks"]["fraction"]
        for cohort in ("strict","broad","broad_only"):
            p=grid[cohort]["all"]["cards"][oid]["unique_decks"]["fraction"]
            row[cohort+"_lift_vs_overall"]=p/overall if p is not None and overall else None
            row[cohort+"_delta_pp_vs_overall"]=100*(p-overall) if p is not None and overall is not None else None
        a=row["broad_count"];b=row["broad_n"]-a;cc=row["outside_count"];dd=row["outside_n"]-cc
        row["broad_vs_outside_fisher_p"]=fisher_two_sided(a,b,cc,dd)
        pvalues.append(row["broad_vs_outside_fisher_p"])
        row["anchor_mainboard"]=oid in ref
        rows.append(row)
    for row,q in zip(rows,bh(pvalues)):row["broad_vs_outside_bh_q"]=q
    write_csv(out/"card_inclusion.csv",rows);write_csv(out/"card_inclusion_long.csv",long_rows)
    live=personal.get("live_supplement",{});live_ids={c["oracle_id"] for c in live.get("cards",[])}
    considering=personal.get("considering_original_names")
    live_considering={name_key(n) for n in live.get("maybeboard_original_names",[])}
    audit=[];omissions=[]
    for row in rows:
        oid=row["oracle_id"]
        extra={"canonical_mainboard":oid in person,"canonical_version":personal["source_metadata"]["moxfield_version"],
            "considering_board":None if considering is None else name_key(row["card"]) in {name_key(n) for n in considering},
            "live_mainboard":oid in live_ids if live else None,"live_version":live.get("version"),
            "live_considering_board":name_key(row["card"]) in live_considering if live else None,
            "recent_strict_delta_pp_30d_vs_all":None if row["strict_30d_pct"] is None else row["strict_30d_pct"]-row["strict_pct"],
            "recent_broad_delta_pp_30d_vs_all":None if row["broad_30d_pct"] is None else row["broad_30d_pct"]-row["broad_pct"]}
        enriched=dict(row,**extra)
        if oid in person:audit.append(enriched)
        else:omissions.append(enriched)
    audit.sort(key=lambda r:(r["strict_pct"],r["broad_pct"],r["card"]))
    omissions.sort(key=lambda r:(-r["strict_pct"],-r["broad_pct"],r["card"]))
    assert len(audit)==len(person)
    write_csv(out/"glacial_factory_comparison.csv",audit);dump(out/"glacial_factory_comparison.json",audit)
    write_csv(out/"glacial_factory_omissions.csv",omissions)
    header=["Card","Strict Slop","Broad Slop","Overall T&T","Broad lift",f"Live v{live.get('version')} main?","Category"]
    reportrow=lambda r:[r["card"],f"{r['strict_count']}/{r['strict_n']} ({r['strict_pct']:.1f}%)",f"{r['broad_count']}/{r['broad_n']} ({r['broad_pct']:.1f}%)",f"{r['overall_count']}/{r['overall_n']} ({r['overall_pct']:.1f}%)",f"{r['broad_lift_vs_overall']:.2f}" if r['broad_lift_vs_overall'] is not None else "undefined",r["live_mainboard"],r["strategic_category"]]
    (out/"glacial_factory_unusual.md").write_text(f"# Canonical Glacial Factory, lowest strict-cohort inclusion first\n\nVersion {personal['source_metadata']['moxfield_version']}, modified {personal['source_metadata']['moxfield_updated_at']}; {personal['mainboard_count']} maindeck cards. Live v{live.get('version')} status is supplementary and does not redefine the comparison. Low inclusion alone is not a cut recommendation.\n\n"+md(header,[reportrow(r) for r in audit])+"\n")
    high=[r for r in omissions if r["strict_pct"]>=80 or r["broad_pct"]>=80]
    (out/"high_inclusion_omissions.md").write_text("# High-inclusion cards absent from canonical Glacial Factory\n\nThreshold: at least 80% in either strict or broad cohort. The live-status column identifies cards already added after the canonical snapshot.\n\n"+md(header,[reportrow(r) for r in high])+"\n")
    pair_rows=[];pair_values=[]
    broad=[d for d in population if d["cohort"]!="outside"]
    counters={d["deck_id"]:multiset(d) for d in broad}
    for a,b in combinations(broad,2):
        common=share(counters[a["deck_id"]],counters[b["deck_id"]]);sim=common/98
        pair_values.append(sim);pair_rows.append({"deck_a":a["deck_id"],"deck_b":b["deck_id"],"shared_cards":common,"similarity":sim,"jaccard":common/(196-common)})
    buf=io.StringIO();writer=csv.DictWriter(buf,fieldnames=["deck_a","deck_b","shared_cards","similarity","jaccard"],lineterminator="\n");writer.writeheader();writer.writerows(pair_rows)
    (out/"pairwise_broad_similarity.csv.gz").write_bytes(gzip.compress(buf.getvalue().encode(),mtime=0))
    write_csv(out/"archetype_review.csv",[{"deck_id":d["deck_id"],"cohort":d["cohort"],"shared":d["reference_shared_cards"],"flags":d["archetype_review_flags"],"pilot_ids":sorted({a["pilot_id"] for a in d["eligible_appearances"]})} for d in population if d["ambiguous_archetype_review"]])
    discovery=json.loads((data/"discovery_eligible.json").read_text())
    retrieved=json.loads((data/"registered_contents_raw.json").read_text())
    validation=json.loads((data/"validation_errors.json").read_text());failures=json.loads((data/"acquisition_errors.json").read_text())
    provenance={"task":"TNT-SLOP-001","evidence_type":"observational_tournament_decklists","run_class":"TOURNAMENT_CALIBRATION",
        "window":[config["start"],config["end"]],"config":config,"anchor_hash":anchor["deck_hash"],"personal_hash":personal["deck_hash"],
        "base_repository_commit":config.get("base_repository_commit"),"attribution":[{"name":"cEDHstats","url":"https://cedhstats.org"},{"name":"TopDeck.gg","url":"https://topdeck.gg"},{"name":"Scryfall","url":"https://scryfall.com"}],
        "runtime":{"python":platform.python_version(),"numpy":np.__version__},
        "code_sha256":{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [ROOT/"sim/analysis/tnt_slop.py",ROOT/"sim/analysis/report_tnt_slop.py",ROOT/"sim/ingestion/tnt_slop_acquire.py",ROOT/"sim/ingestion/deck_identity.py",ROOT/"sim/analysis/build_deckbuild008_package_census.py"]},
        "source_sha256":{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [source/"unique_decks.json",source/"anchor.json",source/"glacial_factory.json",source/"oracle_cards.json",data/"discovery_eligible.json"]}}
    summary={"provenance":provenance,"registrations_discovered":len(discovery),"complete_contents_retrieved":len(retrieved),
        "unresolved_extractions":len(failures),"invalid_decklists":len(validation),"excluded_personal_registrations":len(json.loads((data/"personal_exclusions.json").read_text())),
        "valid_registrations":sum(len(d["eligible_appearances"]) for d in population),"excluded_event_registrations":len(excluded_events),
        "valid_unique_before_event_filter":len(decks),"unique_eligible_tnt":len(population),"unique_pilots":grid["overall"]["all"]["pilots"],
        "duplicate_registrations":sum(len(d["eligible_appearances"])-1 for d in population),
        "cohorts":{c:{k:v for k,v in grid[c]["all"].items() if k!="cards"} for c in COHORTS},
        "similarity_shared_histogram":dict(sorted(Counter(d["reference_shared_cards"] for d in population).items())),
        "pairwise_broad":{"pairs":len(pair_values),"quantiles":dict(zip(["min","p25","median","p75","max"],map(float,np.quantile(pair_values,[0,.25,.5,.75,1])))) if pair_values else None},
        "ambiguous_broad_decks":sum(d["ambiguous_archetype_review"] for d in population),
        "review_flags_by_cohort":{c:dict(Counter(flag for d in population if c=="overall" or c=="broad" and d["cohort"]!="outside" or d["cohort"]==c for flag in d["archetype_review_flags"])) for c in COHORTS},
        "ubiquitous_staples":[resolver.cards[oid]["name"] for oid in sorted(ubiquitous)],
        "personal_canonical_count":personal["mainboard_count"],"personal_live_count":live.get("mainboard_count"),
        "target_met":len(broad)>=config["target_unique_broad"],"full_eligible_source_population_retrieved":not failures,
        "monthly_coverage":{m:{"discovered":sum(a["date"].startswith(m) for a in discovery),"retrieved":sum(a["registration"]["date"].startswith(m) for a in retrieved)} for m in month_labels(config["start"],config["end"])}}
    dump(out/"summary.json",summary)
    dump(out/"provenance.json",provenance)
    print("ANALYSIS_COMPLETE",json.dumps({k:summary[k] for k in ["unique_eligible_tnt","unique_pilots","cohorts","target_met"]}),flush=True)
    return summary


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--config",type=Path,required=True)
    args=p.parse_args(argv);analyze(json.loads(args.config.read_text()))


if __name__=="__main__":main()
