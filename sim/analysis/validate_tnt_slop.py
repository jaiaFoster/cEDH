"""Audit saved TNT-SLOP-001 outputs, provenance, membership, counts, and tests."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import unittest
import uuid
from collections import Counter
from pathlib import Path

from sim.ingestion.deck_identity import Resolver, composition_hash
from sim.ingestion.tnt_slop_acquire import ROOT, dump
from sim.analysis.tnt_slop import multiset, classify, share, interval_appearances, COHORTS, PERIODS


def validate(config):
    source=ROOT/config["deck_dataset_path"];data=ROOT/config["dataset_path"];out=ROOT/config["results_path"]
    read=lambda p:json.loads(p.read_text(),parse_constant=lambda x:(_ for _ in ()).throw(ValueError("nonfinite JSON: "+x)))
    decks=read(source/"classified_decks.json");original=read(source/"unique_decks.json")
    oracle=read(source/"oracle_cards.json");resolver=Resolver(oracle["cards"],oracle["exact_name_bindings"])
    anchor=read(source/"anchor.json");personal=read(source/"glacial_factory.json")
    ref=multiset(anchor);expected_pair={resolver.resolve(n)["oracle_id"] for n in ["Thrasios, Triton Hero","Tymna the Weaver"]}
    assert len({d["deck_hash"] for d in original})==len(original)
    assert {d["deck_hash"] for d in original}=={d["deck_hash"] for d in decks}
    for d in decks:
        assert d["mainboard_count"]==sum(c["quantity"] for c in d["cards"])==98
        assert sum(c["quantity"] for c in d["commanders"])==2
        assert {c["oracle_id"] for c in d["commanders"]}==expected_pair
        assert composition_hash(d["cards"],d["commanders"])==d["deck_hash"]
        assert not d["current_legality_review"]
        for c in d["cards"]:
            uuid.UUID(c["oracle_id"])
            assert "Fixture card" not in c["name"]
        shared=share(multiset(d),ref)
        assert d["reference_shared_cards"]==shared and d["cohort"]==classify(shared,config)
        assert all(config["start"]<=a["date"]<=config["end"] and a["registered_tournament_size"]>=config["min_players"] for a in d["appearances"])
    population=[d for d in decks if d["eligible_appearances"]]
    grid=read(out/"card_inclusion.json")["cohorts"]
    for cohort in COHORTS:
        group=[d for d in population if cohort=="overall" or cohort=="broad" and d["cohort"] in {"strict","broad_only"} or d["cohort"]==cohort]
        stored=read(source/(cohort+"_cohort.json"))
        assert {d["deck_hash"] for d in stored}=={d["deck_hash"] for d in group}
        for period in PERIODS:
            selected=interval_appearances(group,period,config["end"])
            counts=Counter(oid for d,_ in selected for oid in multiset(d))
            apps=sum(len(a) for _,a in selected)
            cell=grid[cohort][period]
            assert cell["unique_decks"]==len(selected) and cell["registrations"]==apps
            for oid,r in cell["cards"].items():
                rr=r["unique_decks"]
                assert rr["count"]==counts[oid] and rr["denominator"]==len(selected)
                assert rr["fraction"]==(counts[oid]/len(selected) if selected else None)
                for estimate in r.values():
                    p=estimate["fraction"]
                    assert p is None or math.isfinite(p) and -1e-12<=p<=1+1e-12
                    bounds=estimate["ci95"]
                    assert bounds==[None,None] or all(math.isfinite(v) and -1e-12<=v<=1+1e-12 for v in bounds)
    audit=read(out/"glacial_factory_comparison.json")
    assert {r["oracle_id"] for r in audit}==set(multiset(personal))
    assert len(audit)==len(multiset(personal))
    assert hashlib.sha256((ROOT/config["personal_current_path"]).read_bytes()).hexdigest()==config["personal_snapshot_sha256"]
    summary=read(out/"summary.json")
    discovery=read(data/"discovery_eligible.json");raw=read(data/"registered_contents_raw.json");errors=read(data/"acquisition_errors.json")
    assert len(discovery)==len(raw)+len(errors)
    assert {r["registration_id"] for r in discovery}=={r["registration"]["registration_id"] for r in raw}|{r["registration_id"] for r in errors}
    broad=grid["broad"]["all"]["unique_decks"]
    assert broad==grid["strict"]["all"]["unique_decks"]+grid["broad_only"]["all"]["unique_decks"]
    assert summary["pairwise_broad"]["pairs"]==math.comb(broad,2)
    assert broad>=config["target_unique_broad"] or summary.get("source_exhaustion_documented") is True
    index=read(data/"http/http_index.json")
    for meta in index.values():
        if meta.get("status")==200:
            body=gzip.decompress((data/"http"/meta["file"]).read_bytes())
            assert hashlib.sha256(body).hexdigest()==meta["sha256"]
    stream=io.StringIO()
    suite=unittest.defaultTestLoader.discover(str(ROOT/"rules_tests/regression"),pattern="test_tnt_slop_dataset.py")
    result=unittest.TextTestRunner(stream=stream).run(suite)
    assert result.wasSuccessful(),stream.getvalue()
    manifest={"schema_version":1,"base_repository_commit":config["base_repository_commit"],
        "as_of":config["end"],"tests_run":result.testsRun,"tests_passed":True,
        "validated_unique_tnt":len(population),"strict":grid["strict"]["all"]["unique_decks"],"broad":broad,
        "all_canonical_maindeck_cards_covered":len(audit),"canonical_source_unchanged":True,
        "checks":["complete decks and pairing","Oracle identity and composition hashes","date and size eligibility",
                  "cohort membership and boundaries","all unique-card numerators and denominators","nonfinite-value rejection",
                  "canonical Glacial coverage","discovery/extraction accounting","HTTP cache checksums","focused unit tests"]}
    dump(out/"validation.json",manifest)
    print("VALIDATED",json.dumps(manifest,sort_keys=True))
    return manifest


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--config",type=Path,required=True)
    args=p.parse_args(argv);validate(json.loads(args.config.read_text()))


if __name__=="__main__":main()
