"""One real tournament list for every build in known_packages.json. Standard library only, no network, a few seconds.

    python3 viz/pick_builds.py

Reads  data/known_packages.json, data/reps.json and the TopDeck snapshots
Writes data/build_lists.json    no player names or ids

The pick is the list most like its build: of the build's best finishes in the last four months of the data, the one whose cards the
build plays most. A commander's typical list in reps.json already stands for the build it belongs to, so that build is not picked again.
"""
import json
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

from build_cards import EVENTS, OUT, VIZ, front, read_event

RECENT, BEST, FIELD = "2026-08-20", .15, 30  # best: finished in the top 15% of a field of at least 30


def kind_of(builds, main):  # the same rule as buildOf() in src/swaps.js
    return next(b["id"] for b in builds if not b["marks"] or sum(c in main for c in b["marks"]) >= b["least"])


def main():
    import gzip
    table = {front(c[0]) for c in json.loads(gzip.decompress((OUT / "cards.json.gz").read_bytes()))["cards"]}
    reps = {d["lists"]: d for d in json.loads((VIZ / "data/reps.json").read_text())["decks"]}
    with ProcessPoolExecutor() as pool:
        by = defaultdict(list)
        for chunk in pool.map(read_event, sorted(EVENTS), chunksize=40):
            for r in chunk:
                by[r["cmd"]].append(r)
    out = {}
    for kind in json.loads((VIZ / "data/known_packages.json").read_text())["builds"]:
        rep, out[kind["lists"]] = reps[kind["lists"]], {}
        typical = kind_of(kind["builds"], rep["main"])
        for b in kind["builds"]:
            if b["id"] == typical:
                out[kind["lists"]][b["id"]] = {"slug": rep["slug"]}
                continue
            mine = [r for r in by[tuple(rep["commanders"])] if kind_of(kind["builds"], r["main"]) == b["id"]]
            plays = Counter(c for r in mine for c in r["main"])
            whole = [r for r in mine if sum(r["main"].values()) == 100 - len(r["cmd"]) and all(c in table for c in r["main"])]
            for best, since in ((BEST, RECENT), (.3, RECENT), (.3, ""), (1, "")):
                top = [r for r in whole if r["field"] >= FIELD and r["place"] <= best * r["field"] and r["date"] >= since]
                if len(top) >= 5:
                    break
            pick = max(top, key=lambda r: (sum(plays[c] for c in r["main"]), r["date"]))
            out[kind["lists"]][b["id"]] = {"slug": f"{rep['slug']}-{b['id'][2:]}", "tid": pick["tid"], "event": pick["event"], "date": pick["date"], "place": pick["place"], "field": pick["field"],
                                           "from": len(top), "shared": round(sum(plays[c] for c in pick["main"]) / len(mine)), "main": dict(sorted(pick["main"].items()))}
            print(rep["slug"], b["name"], "|", len(mine), "lists,", len(top), "candidates |", pick["event"][:40], pick["place"], "/", pick["field"], pick["date"], out[kind["lists"]][b["id"]]["shared"])
    (VIZ / "data/build_lists.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
