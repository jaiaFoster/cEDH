"""What the page's Cards and Edit tabs load: cedhstats' card numbers, and the known packages measured against tournament lists.

    python3 viz/build_stats.py        # a few seconds, no network

Reads  data/card_stats.json (fetch_stats.py), data/known_packages.json, data/reps.json and the TopDeck snapshots
Writes viz/dist/cloud/data/stats.json.gz

A list runs a package if it holds every card in `needs`. Results are points per game, as cedhstats counts them: 5 for a win, 1 for a
draw. The difference compares lists of one commander with and without the package, with a 90% range. It needs 40 lists on each side.
"""
import gzip
import json
import math
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

from build_cards import EVENTS, OUT, SNAP, VIZ, dump, front, read_event

ENOUGH = 40


def results(tid):
    norm = {e["player_id"]: e for e in json.loads((SNAP / EVENTS[tid]["normalized_event"]).read_text())["entries"]}
    out = []
    for r in read_event(tid):
        e = norm[r["pid"]]
        games = e["wins"] + e["draws"] + e["losses"]
        out.append((r["cmd"], frozenset(r["main"]), 5 * e["wins"] + e["draws"], games, r["date"]))
    return out


def mean(rows):
    """Points per game over all games, and its variance from list to list."""
    games = sum(r[3] for r in rows)
    m = sum(r[2] for r in rows) / games
    return m, sum((r[2] - m * r[3]) ** 2 for r in rows) / games ** 2


def versus(a, b):
    """Difference in points per game, with a 90% range."""
    (x, vx), (y, vy) = mean(a), mean(b)
    half = 1.645 * math.sqrt(vx + vy)
    return [round(x - y, 2), round(x - y - half, 2), round(x - y + half, 2)]


def main():
    stats = json.loads((VIZ / "data/card_stats.json").read_text())
    reps = json.loads((VIZ / "data/reps.json").read_text())["decks"]
    table = {front(c[0]) for c in json.loads(gzip.decompress((OUT / "cards.json.gz").read_bytes()))["cards"]}
    with ProcessPoolExecutor() as pool:
        rows = [r for chunk in pool.map(results, sorted(EVENTS), chunksize=40) for r in chunk]
    by = defaultdict(list)
    for r in rows:
        by[r[0]].append(r)
    known = json.loads((VIZ / "data/known_packages.json").read_text())
    for kind in known["builds"]:  # the same rule as buildOf() in swaps.js
        mine = [r for d in reps if d["lists"] == kind["lists"] for r in by[tuple(d["commanders"])]]
        def build(cards):
            n = [sum(c in cards for c in b["marks"]) for b in kind["builds"]]
            return 0 if max(n) < kind["least"] or n.count(max(n)) > 1 else n.index(max(n))
        parts = defaultdict(list)
        for r in mine:
            parts[build(r[1])].append(r)
        kind["cards"] = {}
        count = [Counter(c for r in parts[i] for c in r[1]) for i in range(len(kind["builds"]))]
        for c in sorted(set().union(*count)):
            share = [round(count[i][c] / len(parts[i]), 2) for i in range(len(count))]
            if max(share) >= .1:
                kind["cards"][c] = share
        for i, b in enumerate(kind["builds"]):
            assert not [n for n in b["marks"] if n not in table]
            a, z = [r for r in parts[i] if r[3]], [r for j in parts if j != i for r in parts[j] if r[3]]
            b["who"] = [len(parts[i]), round(len(parts[i]) / len(mine), 3), *versus(a, z)]
            print(b["name"], b["who"])
    packs = []
    for p in known["packages"]:
        assert not [n for n in p["needs"] + p["extra"] if n not in table], p["id"]
        need, who = set(p["needs"]), {}
        for d in reps:
            mine = by[tuple(d["commanders"])]
            a, b = [r for r in mine if need <= r[1]], [r for r in mine if not need <= r[1]]
            if len(a) < max(3, .01 * len(mine)):
                continue
            who[d["lists"]] = [len(a), round(len(a) / len(mine), 3)]
            a, b = [r for r in a if r[3]], [r for r in b if r[3]]
            if min(len(a), len(b)) >= ENOUGH:
                who[d["lists"]] += versus(a, b)
        every = [r for r in rows if need <= r[1]]
        packs.append({**p, "lists": len(every), "who": dict(sorted(who.items(), key=lambda w: -w[1][1]))})
        print(p["name"], len(every), {k[:12]: v[1:] for k, v in list(packs[-1]["who"].items())[:4]})
    decks = {d["lists"]: {"slug": d["slug"], "name": d["nick"] or d["name"], **stats["decks"][d["slug"]]} for d in reps}
    dump(OUT / "stats.json.gz", {"read": stats["retrieved"], "decks": decks, "packs": packs, "builds": known["builds"], "lists": len(rows), "from": min(r[4] for r in rows), "to": max(r[4] for r in rows)})


if __name__ == "__main__":
    main()
