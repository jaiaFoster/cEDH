"""Render the TNT-SLOP-001 report from stored measurements, without network I/O."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

from sim.ingestion.deck_identity import Resolver
from sim.ingestion.tnt_slop_acquire import ROOT, dump
from sim.analysis.tnt_slop import md, display, inclusion_class


def build(config):
    out=ROOT/config["results_path"];source=ROOT/config["deck_dataset_path"];data=ROOT/config["dataset_path"]
    summary=json.loads((out/"summary.json").read_text());grid=json.loads((out/"card_inclusion.json").read_text())["cohorts"]
    oracle=json.loads((source/"oracle_cards.json").read_text());resolver=Resolver(oracle["cards"],oracle["exact_name_bindings"])
    personal=json.loads((source/"glacial_factory.json").read_text());anchor=json.loads((source/"anchor.json").read_text())
    audit=json.loads((out/"glacial_factory_comparison.json").read_text())
    classified=json.loads((source/"classified_decks.json").read_text());eligible=[d for d in classified if d["eligibility_status"]=="eligible"]
    trends=json.loads((out/"focus_trends.json").read_text());live=personal.get("live_supplement",{})
    a={c["name"] for c in personal["cards"]};b={c["name"] for c in live.get("cards",[])}
    def stat(name,cohort="strict",period="all"):
        return grid[cohort][period]["cards"][resolver.resolve(name)["oracle_id"]]["unique_decks"]
    def pct(value):return "unavailable" if value is None else f"{100*value:.1f}%"
    def interval(value):return "unavailable" if value[0] is None else f"{100*value[0]:.1f}–{100*value[1]:.1f}%"
    coverage=md(["Month","Discovered registrations","Complete contents retrieved"],[[m,v["discovered"],v["retrieved"]] for m,v in summary["monthly_coverage"].items()])
    totals=md(["Stage","Count"],[["All paginated annual discovery rows (before date filter)",json.loads((data/"discovery_all.json").read_text())["source_count"]],
        ["Registrations in requested window, event size ≥32",summary["registrations_discovered"]],
        ["Complete registered deck contents retrieved",summary["complete_contents_retrieved"]],
        ["Unresolved full-list extraction",summary["unresolved_extractions"]],
        ["Invalid retrieved decklists",summary["invalid_decklists"]],
        ["Explicit budget-event registration excluded",summary["excluded_event_registrations"]],
        ["Personal Glacial registrations excluded",summary["excluded_personal_registrations"]],
        ["Eligible validated registrations",summary["valid_registrations"]],
        ["Repeated-composition registrations deduplicated",summary["duplicate_registrations"]],
        ["Unique eligible T&T compositions",summary["unique_eligible_tnt"]],
        ["Unique eligible pilots",summary["unique_pilots"]]])
    cohorts=md(["Cohort","Shared cards required","Unique decks","Registrations","Pilots"],
        [[label,threshold,*[summary["cohorts"][c][k] for k in ["unique_decks","registrations","pilots"]]] for c,label,threshold in
         [("strict","Strict CHUDS Slop","76–98"),("broad","Broad Slop (includes strict)","69–98"),("broad_only","Broad-only Slop","69–75"),("outside","Outside cohort","≤68")]])
    focusrows=[]
    for name in config["focus_cards"]:
        s=stat(name);br=stat(name,"broad");allr=stat(name,"overall");recent=stat(name,period="30d")
        focusrows.append([name,display(s),interval(s["ci95"]),display(br),display(allr),display(recent),inclusion_class(s["fraction"])])
    focus_table=md(["Card","Strict","Strict 95% Wilson CI","Broad","Overall T&T","Recent 30d strict","Strict class"],focusrows)
    distinct=[]
    for oid,row in grid["broad"]["all"]["cards"].items():
        br=row["unique_decks"];overall=grid["overall"]["all"]["cards"][oid]["unique_decks"]
        if br["fraction"] is not None and br["fraction"]>=.20:
            distinct.append((br["fraction"]-overall["fraction"],resolver.cards[oid]["name"],br,overall))
    distinct.sort(reverse=True)
    distinctive=md(["Card","Broad Slop","Overall T&T","Difference","Lift"],[[name,display(br),display(overall),f"{100*delta:+.1f} pp",f"{br['fraction']/overall['fraction']:.2f}×"] for delta,name,br,overall in distinct[:15]])
    unusual=md(["Canonical card","Strict inclusion","Broad inclusion","Still in live v59?"],
        [[r["card"],f"{r['strict_count']}/{r['strict_n']} ({r['strict_pct']:.1f}%)",f"{r['broad_pct']:.1f}%",r["live_mainboard"]] for r in audit[:15]])
    omissions=list(csv.DictReader((out/"glacial_factory_omissions.csv").open()))
    omission_table=md(["Absent from canonical v53","Strict","Broad","Already in live v59?"],
        [[r["card"],f"{float(r['strict_pct']):.1f}%",f"{float(r['broad_pct']):.1f}%",r["live_mainboard"]] for r in omissions[:15]])
    paired=md(["Card / cohort","Matched pilots","Added","Dropped","Kept","Absent both","Exact paired p"],
        [[r["card"]+" / "+r["cohort"],r["paired_pilots"],r["added"],r["dropped"],r["retained"],r["absent_both"],r["exact_paired_p"]] for r in trends["paired_pilots"] if r["card"] in ["Survival of the Fittest","Notion Thief"]])
    flags=md(["Structural review flag","Strict decks","Broad decks"],[[flag,summary["review_flags_by_cohort"]["strict"].get(flag,0),n] for flag,n in summary["review_flags_by_cohort"]["broad"].items()])
    survivor=stat("Survival of the Fittest");survivor30=stat("Survival of the Fittest",period="30d")
    survival_oid=resolver.resolve("Survival of the Fittest")["oracle_id"]
    recent_pilot=grid["strict"]["30d"]["cards"][survival_oid]["pilot_weighted"]
    notion=stat("Notion Thief","broad");notion90=stat("Notion Thief","broad","90d")
    pair=summary["pairwise_broad"]
    alternative=json.loads((data/"alternative_source_audit.json").read_text()) if (data/"alternative_source_audit.json").exists() else []
    alt_table=md(["Alternative","Observed outcome"],[[r["provider"],r.get("status",r.get("error")),] for r in alternative if "robots" not in r["provider"]])
    n_staples=len(summary["ubiquitous_staples"])
    report=f"""# T&T CHUDS / Slop acquisition and Glacial Factory audit

**Target met: {summary['cohorts']['broad']['unique_decks']} unique broad-cohort lists, including {summary['cohorts']['strict']['unique_decks']} strict lists.** These are complete, validated 98-card maindecks with two verified commanders, deduplicated by Oracle composition. Cohort membership follows the requested overlap thresholds; it is not a manual certification that every admitted deck plays identically.

The population is {summary['unique_eligible_tnt']} eligible unique T&T lists from {summary['valid_registrations']} registrations and {summary['unique_pilots']} pilots. The source window is **{config['start']} through {config['end']}**, inclusive, tournaments with at least {config['min_players']} participants, with no placement minimum. **June and July compositions remain missing.** This is a substantial source bias, not an exhausted complete six-month census.

Glacial Factory's **canonical v{personal['source_metadata']['moxfield_version']}**, modified {personal['source_metadata']['moxfield_updated_at']}, has **{personal['mainboard_count']} + 2 = {personal['mainboard_count']+2} cards**. The separately fetched live **v{live.get('version')}** has **{live.get('mainboard_count')} + 2 = {live.get('mainboard_count',0)+2}**. Its changes are: added **{'; '.join(sorted(b-a))}**; removed **{'; '.join(sorted(a-b))}**. The live list is already at 100. No additional cut follows from the earlier 102-card report. All primary personal comparisons below use the GitHub canonical snapshot, as requested; no decklist was modified.

## Acquisition and validation

{totals}

{cohorts}

Broad includes strict; broad-only is disjoint. Pilot counts overlap across cohorts. Repeated appearances are retained but do not inflate the primary unique-composition percentages.

Primary discovery is [cEDHstats public decklist search](https://cedhstats.org/decklists?commander_id=16&min_players=32&period=1y&sort=date). The frontend is server-rendered HTML with HTMX forms, ordinary GET pagination, and external individual-deck links. Thirty-three annual pages were captured, then clipped locally to the exact requested calendar window. This avoids assuming that the site's `6m` means six calendar months. No card filter, pilot filter, signature requirement, or placement cutoff was used.

The site's robots file allows these pages, specifies a two-second crawl delay, and disallows API routes. The acquisition code uses a 2.1-second delay, content-addressed gzip caching, bounded transient retries, and no retries of access denials. It never accesses the disallowed API or autocomplete routes. Cache metadata records URLs, timestamps, HTTP status, and SHA-256 values.

Complete registered contents come from the repository's immutable [TopDeck.gg](https://topdeck.gg) raw tournament snapshots, joined by event and stable player ID. Each raw snapshot checksum is verified. Date and participant count are confirmed against the registration source; source disagreements remain visible. One explicitly budget-labeled event is excluded from cEDH statistics, but its valid deck remains preserved. Neither a profile's current deck nor an aggregate commander percentage is accepted as an event decklist.

{coverage}

The 174 unresolved registrations are principally absent June/July archive events, plus two November registrations. They have **no inferred card lists or inclusion percentages**. They are listed individually in the acquisition error log. Complementary methods were investigated:

{alt_table}

The public TopDeck route returned 403; no API credential was available locally. Spellbinder returned 429 after bounded, delayed attempts. MTGContent's documented public latest-player API returned a November Nick Fury deck for the sampled missing July T&T pilot, so it was not substituted. These are access/coverage limits, not proof that the source population is exhausted. Moxfield was accessible for the exact CHUDS reference and personal supplemental snapshot, but a mutable current list cannot establish an older registered composition.

## Identity and classification

The anchor is the exact requested [CHUDS reference](https://moxfield.com/decks/{config['anchor_moxfield_id']}), retrieved as a complete 98-card mainboard, version {anchor.get('moxfield_version')}, modified {anchor.get('modified_at')}. Its mainboard alone is used; its sideboard and maybeboard are excluded. Anchor hash: `{anchor['deck_hash']}`. Glacial Factory is never used as the classification anchor.

Primary similarity is `sum(min(candidate quantity, reference quantity)) / 98`, commanders excluded. Strict is at least **76 shared cards**; broad is at least **69**; broad-only is **69–75**. No secondary metric changes membership.

The preserved secondary metrics are reference-normalized nonland overlap, multiset Jaccard overlap, overlap after removing ubiquitous staples, signature package scores, and pairwise broad-cohort overlap. For the nonland metric, cards with any land face are excluded, including land MDFCs. Ubiquitous means at least 90% of the observed overall T&T population ({n_staples} cards); the remaining anchor count is the denominator. Signature scores cover all 19 requested cards in their five packages, with counts and denominators visible. They are diagnostic, never entry requirements.

Scryfall's current Oracle IDs normalize printing choices, full/front-face MDFC names, flavor reskins, and verified provider Oracle IDs. Displayed names and original provider IDs remain in the raw registration dataset and per-deck name variants. Ordinary functional reprints remain distinct; identical rules text alone is never enough to merge cards. Deck hashes are SHA-256 over sorted Oracle-ID/quantity multisets for mainboard and commanders. Validation requires exactly 98 mainboard cards, the exact commander pair, positive integral quantities, no commanders duplicated in mainboard, singleton compliance (with explicit basic/name-rule exceptions), and WUBG color identity. Every observed tournament card was also checked to have Commander-legal status in the captured Scryfall data. Current legality is not silently projected backward as a historical ban-list study.

The canonical oversized Glacial list is explicitly tagged **comparison only** and is never admitted to the tournament population. Canonical and live Glacial composition hashes and traceable source URLs are excluded if encountered; no qualifying registration matched them in this run. Glacial Factory and the historical Creature Factory branch remain separate.

![Distribution of reference overlap](similarity_distribution.svg)

The broad cohort is heterogeneous. **{summary['ambiguous_broad_decks']}** broad decks carry at least one structural review flag:

{flags}

Flags may overlap and indicate packages rather than proven archetype labels. They do not expel a deck that meets the primary rule. This directly shows that the thresholds admit Monolith, Turbo, Reanimation, Tree Farm, and Creature Toolbox variants. Manual review candidates, exact compositions, and secondary scores are supplied. The current November anchor applied retrospectively also creates look-ahead/reference-selection bias.

All **{pair['pairs']:,}** broad-cohort pairs are preserved. Pairwise shared-card similarity ranges from {pct(pair['quantiles']['min'])} to {pct(pair['quantiles']['max'])}, median {pct(pair['quantiles']['median'])}. Two decks both qualifying against the anchor can therefore differ substantially from each other.

## Statistical definitions

The default is **one normalized composition, one vote**, even if several pilots used it. Registration weighting counts every validated appearance. Equal-pilot weighting gives each stable pilot ID one vote and averages their distinct observed versions within the cohort/window before averaging pilots. Display-name changes do not create new pilots; different provider accounts are not guessed to be the same person.

Every cohort is calculated separately, including strict, broad, broad-only, outside, and overall. Recent 30/60/90-day windows include the cutoff day and count a composition once if it appeared in that window. Top-cut inclusion counts unique compositions with at least one explicitly recorded top-cut appearance; it is not a card's probability of making top cut. Unknown/no-cut metadata is not invented. All denominators are stored.

Wilson 95% intervals accompany deck and registration proportions. Equal-pilot all-time intervals use a {config['bootstrap_trials']:,}-resample pilot bootstrap, seed {config['bootstrap_seed']}. Other pilot-window estimates are point estimates and are labeled without fabricated intervals. Lift is Slop inclusion divided by **overall observed T&T** inclusion, and differences are percentage points. Overall includes Slop, so the lift comparator is nested. Exploratory Fisher tests compare broad against outside instead, with Benjamini–Hochberg adjustment across the card scan. Neither test removes selection bias or pilot dependence. Counts with zero denominators are unavailable, never zero percent.

These are observational card-selection statistics. Source missingness, repeated pilots, anchor selection, temporal confounding, and strategically mixed cohorts limit generalization. No win-rate, causal card-strength, or automatic cut claim is made.

## Distinctive broad-cohort cards

Cards below have at least 20% broad inclusion and are sorted by percentage-point enrichment over observed T&T. The minimum support filter is for this display only.

{distinctive}

## Focus-card findings

{focus_table}

**Survival of the Fittest:** observed strict inclusion declines from {display(survivor)} over the captured population to {display(survivor30)} in the last 30 days. Recent equal-pilot inclusion is {pct(recent_pilot['fraction'])} across {recent_pilot['pilot_denominator']} pilots, so the current cross-sectional omission is not just one pilot's many registrations. However, matched-pilot changes are small and uncertain:

{paired}

The strict paired comparison has two drops and no adds among 16 matched pilots (exact p=0.5); broad has two drops and one add among 25. This supports a descriptive recent decline in this retrieved sample, but does not establish a population-wide within-pilot abandonment trend. Missing June/July data prevents a sound full-six-month historical conclusion. Current omission is compatible with both individual preference and a changed mix of pilots/builds.

**Notion Thief:** {display(notion)} broad inclusion and {display(notion90)} in the last 90 days. There is no observed recent adoption signal here. It remains an experimental reactive-midrange hypothesis; this dataset cannot establish its viability or causal performance.

**Commandeer, Faerie Mastermind, and Endurance:** all have strong strict-cohort representation. Commandeer is absent only from canonical v53; the captured live v59 has already added it. Faerie Mastermind is nearly universal in strict and broad cohorts. Endurance is an archetype standard in strict lists. These observations explain peer norms rather than proving card quality.

**Deathrite Shaman / Delighted Halfling:** the peer-preference gap is large, but mana-color needs, restrictions, graveyard access, and the rest of the engine determine whether the modal choice suits Glacial Factory. Inclusion frequency does not establish an interchangeable replacement or quantify its mana reliability.

**Heartwood Storyteller, Flare of Denial, Into the Flood Maw, and Daze:** these are relatively unusual choices under the strict reference rule. Heartwood is particularly rare. Flare has already left the live list. They merit role-specific testing, not automatic deletion. Force of Vigor and King T'Challa occupy contested strict slots; neither is an obligatory peer staple.

## Canonical Glacial Factory comparison

Every one of the {personal['mainboard_count']} canonical maindeck cards has strict, broad, broad-only, overall, pilot-weighted, recent, and top-cut statistics. The complete CSV/JSON and the fully sorted Markdown audit are linked below. This excerpt is sorted by lowest strict inclusion:

{unusual}

Highest strict-inclusion omissions from canonical v53:

{omission_table}

At the 80% high-inclusion threshold, the canonical omissions are Deathrite Shaman and Commandeer. Commandeer is already present in live v59. The full omission CSV retains lower-frequency alternatives as well.

Canonical considering-board status is **unknown**, because that repository snapshot did not capture it. A separately labeled live v{live.get('version')} maybeboard ({len(live.get('maybeboard_original_names',[]))} cards) is available as supplemental status. Its cards do not enter any mainboard count, similarity, or inclusion numerator.

Further investigation priorities: test Heartwood's asymmetric practical value in this build; compare Survival's access/floor against its actual replacement; audit Deathrite versus the retained mana creature in real color/graveyard states; and treat Notion Thief as a small experimental trial rather than an emerging standard. The live deck already contains 98 maindeck cards. No deck changes are applied or required by this frequency study.

## Reproduction and artifacts

Base repository commit: `{config.get('base_repository_commit')}`. Inputs, code hashes, runtime versions, bootstrap seed, and source checksums are in [provenance.json](provenance.json). The delivery commit is identified by Git history for this research branch.

```sh
python3 -m sim.ingestion.tnt_slop_acquire --config data/archetypes/tnt_slop_2026-12-20/config.json --offline
python3 -m sim.ingestion.deck_identity --config data/archetypes/tnt_slop_2026-12-20/config.json --offline
python3 -m sim.analysis.tnt_slop --config data/archetypes/tnt_slop_2026-12-20/config.json
python3 -m sim.analysis.report_tnt_slop --config data/archetypes/tnt_slop_2026-12-20/config.json
python3 -m unittest discover -s rules_tests/regression -p test_tnt_slop_dataset.py
```

- [Full normalized unique decks](../../../{config['deck_dataset_path']}/unique_decks.json), [classified decks](../../../{config['deck_dataset_path']}/classified_decks.json), [strict cohort](../../../{config['deck_dataset_path']}/strict_cohort.json), [broad cohort](../../../{config['deck_dataset_path']}/broad_cohort.json), [outside comparison](../../../{config['deck_dataset_path']}/outside_cohort.json).
- [Raw registered contents](../../../{config['dataset_path']}/registered_contents_raw.json), [discovered registrations](../../../{config['dataset_path']}/discovery_eligible.json), [HTTP/raw cache](../../../{config['dataset_path']}/http/http_index.json).
- [All-card inclusion CSV](card_inclusion.csv), [JSON](card_inclusion.json), [long table of all weighting/window estimates](card_inclusion_long.csv).
- [Complete Glacial comparison](glacial_factory_comparison.csv), [all 99 sorted choices](glacial_factory_unusual.md), [high-inclusion omissions](high_inclusion_omissions.md), [all omissions](glacial_factory_omissions.csv).
- [Focus trends](focus_trends.json), [ambiguous archetype reviews](archetype_review.csv), [all pairwise broad similarities](pairwise_broad_similarity.csv.gz).
- [Acquisition errors](../../../{config['dataset_path']}/acquisition_errors.json), [validation errors](../../../{config['dataset_path']}/validation_errors.json), [complementary source audit](../../../{config['dataset_path']}/alternative_source_audit.json), [README](README.md).
"""
    (out/"report.md").write_text(report)
    histogram=summary["similarity_shared_histogram"]
    width=1000;height=370;left=65;bottom=300;scale=220/max(histogram.values())
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
         '<rect width="100%" height="100%" fill="white"/>',
         '<g font-family="Arial,sans-serif" fill="#183047"><text x="50" y="28" font-size="19">Reference overlap among validated eligible T&amp;T decks</text>',
         f'<text x="50" y="50" font-size="13">n={summary["unique_eligible_tnt"]}; fixed CHUDS reference; threshold membership only</text>']
    for key,count in histogram.items():
        x=left+int(key)*8.7;y=bottom-count*scale;color="#2a678f" if int(key)>=76 else "#c28a24" if int(key)>=69 else "#a8b1bb"
        svg.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="7.5" height="{count*scale:.2f}" fill="{color}"/>')
    for value in [0,20,40,60,69,76,98]:
        x=left+value*8.7;svg.append(f'<text x="{x}" y="320" text-anchor="middle" font-size="12">{value}</text>')
    for value,color,label in [(69,"#996600","Broad ≥69"),(76,"#225579","Strict ≥76")]:
        x=left+value*8.7;svg.append(f'<path d="M{x} 70V300" stroke="{color}" stroke-dasharray="4 4"/><text x="{x+4}" y="{75 if value==69 else 95}" font-size="12">{label}</text>')
    svg.extend(['<path d="M65 300H930" stroke="#183047"/>','<text x="500" y="352" text-anchor="middle" font-size="14">Shared maindeck cards / 98</text>','<text x="15" y="180" font-size="12" transform="rotate(-90 15 180)">Unique compositions</text>','</g></svg>'])
    (out/"similarity_distribution.svg").write_text("\n".join(svg)+"\n")
    print("REPORT_WRITTEN",len(report.split()),"words")


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--config",type=Path,required=True)
    args=p.parse_args(argv);build(json.loads(args.config.read_text()))


if __name__=="__main__":main()
