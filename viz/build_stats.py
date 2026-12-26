"""What the page's Cards and Edit tabs load: cedhstats' card numbers, and the known packages measured against tournament lists.

    python3 viz/build_stats.py        # a few seconds, no network

Reads  data/card_stats.json (fetch_stats.py), data/known_packages.json, data/reps.json and the TopDeck snapshots
Writes viz/dist/cloud/data/stats.json.gz, scores.json.gz (ability scores, see abilities.py) and pairs.json.gz (cards that travel together and how lists with both did, see pairs.py). Needs numpy.

A list runs a package if it holds every card in `needs`. Results are points per game, as cedhstats counts them: 5 for a win, 1 for a
draw. The difference compares lists of one commander with and without the package, with a 90% range. It needs 40 lists on each side.
"""
import gzip
import json
import math
import re
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from abilities import RULES, abilities, check
from build_cards import EVENTS, OUT, SNAP, VIZ, dump, front, read_event
from pairs import pairs

ENOUGH = 40


def results(tid):
    norm = {e["player_id"]: e for e in json.loads((SNAP / EVENTS[tid]["normalized_event"]).read_text())["entries"]}
    out = []
    for r in read_event(tid):
        e = norm[r["pid"]]
        games = e["wins"] + e["draws"] + e["losses"]
        out.append((r["cmd"], frozenset(r["main"]), 5 * e["wins"] + e["draws"], games, r["date"], e["wins"], r["pid"]))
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


def value(cost):
    """Mana value of a printed cost."""
    return sum(int(m) if m.isdigit() else 0 if m == "X" else 1 for m in re.findall(r"{([^}]+)}", cost.split(" // ")[0]))


def profile(lists, jobs):
    """What an average list of a build is made of, and how it did."""
    games, n = sum(r[3] for r in lists), len(lists)
    out = {"ppg": round(sum(r[2] for r in lists) / games, 2), "win": round(sum(r[5] for r in lists) / games, 3), "draw": round(sum(r[2] - 5 * r[5] for r in lists) / games, 3)}
    known = [[jobs[c] for c in r[1] if c in jobs] for r in lists]
    out["land"] = round(sum(l for r in known for *_, l in r) / n, 1)
    out["mv"] = round(sum(v for r in known for _, v, l in r if not l) / sum(not l for r in known for *_, l in r), 2)
    for job in ("fast", "tutor", "answer", "cardeng"):
        out[job] = round(sum(j == job for r in known for j, *_ in r) / n, 1)
    return out


def pieces(rows, cards):
    """How many cards of each list are in a combo it holds whole."""
    at, n = {front(c[0]): i for i, c in enumerate(cards)}, len(rows)
    held, zone = np.zeros((len(cards), n // 8 + 1), np.uint8), np.zeros((len(cards), n // 8 + 1), np.uint8)
    for i, r in enumerate(rows):
        for names, bits in ((r[1], held), (r[0], zone)):
            for c in names:
                if c in at:
                    bits[at[c], i >> 3] |= 1 << (i & 7)
    either, piece = held | zone, defaultdict(lambda: np.zeros(n // 8 + 1, np.uint8))
    for _, ids, _ in json.loads(gzip.decompress((OUT / "combos.json.gz").read_bytes()))["combos"]:
        has = np.full(n // 8 + 1, 255, np.uint8)
        for i in ids:
            has = has & (either[i] if i >= 0 else zone[-i - 1])
        if has.any():
            for i in ids:
                piece[i if i >= 0 else -i - 1] |= has
    return sum(np.unpackbits(bits, bitorder="little")[:n].astype(int) for bits in piece.values())


def main():
    stats = json.loads((VIZ / "data/card_stats.json").read_text())
    reps = json.loads((VIZ / "data/reps.json").read_text())["decks"]
    cards = json.loads(gzip.decompress((OUT / "cards.json.gz").read_bytes()))["cards"]
    table = {front(c[0]) for c in cards}
    with ProcessPoolExecutor() as pool:
        rows = [r for chunk in pool.map(results, sorted(EVENTS), chunksize=40) for r in chunk]
    by = defaultdict(list)
    for r in rows:
        by[r[0]].append(r)
    plain = {front(c[0]) for c in cards if c[3] == "land"}  # lands that only make mana follow a deck's colors, not its plan
    with ProcessPoolExecutor() as pool:
        found = {}
        for d, l in zip(reps, pool.map(pairs, [by[tuple(d["commanders"])] for d in reps], [plain] * len(reps))):
            names = sorted({c for p in l for c in p[:2]} & table)
            at = {c: i for i, c in enumerate(names)}
            found[d["lists"]] = {"names": names, "pairs": [[at[p[0]], at[p[1]], *p[2:]] for p in l if p[0] in at and p[1] in at and (p[3] > 0 or p[4] < 0)]}
    dump(OUT / "pairs.json.gz", found)
    print("pairs", {k[:12]: (len(v["pairs"]), sum(p[-1] for p in v["pairs"])) for k, v in found.items()})
    known = json.loads((VIZ / "data/known_packages.json").read_text())
    jobs = {front(c[0]): (c[3].split(" ")[0], value(c[1]), "Land" in c[2].split(" // ")[0]) for c in cards}
    middle = sorted(r[4] for r in rows)[len(rows) // 2]
    for kind in known["builds"]:  # the same rule as buildOf() in swaps.js
        mine = next(by[tuple(d["commanders"])] for d in reps if d["lists"] == kind["lists"])
        parts = defaultdict(list)
        for r in mine:
            parts[next(i for i, b in enumerate(kind["builds"]) if not b["marks"] or sum(c in r[1] for c in b["marks"]) >= b["least"])].append(r)
        count, kind["cards"] = [Counter(c for r in parts[i] for c in r[1]) for i in range(len(kind["builds"]))], {}
        for c in sorted(set().union(*count)):
            share = [round(count[i][c] / len(parts[i]), 2) for i in range(len(count))]
            if max(share) >= .1:
                kind["cards"][c] = share
        for i, b in enumerate(kind["builds"]):
            assert not [n for n in b["marks"] if n not in table]
            a, z = [r for r in parts[i] if r[3]], [r for j in parts if j != i for r in parts[j] if r[3]]
            b["who"] = [len(parts[i]), round(len(parts[i]) / len(mine), 3), *(versus(a, z) if len(a) >= 25 else [])]
            b["stats"] = profile(parts[i], jobs)
            old, new = [[r for r in q if r[4] < middle] for q in (parts[i], mine)], [[r for r in q if r[4] >= middle] for q in (parts[i], mine)]
            b["stats"]["trend"] = [round(len(x) / max(1, len(y)), 3) for x, y in (old, new)]
        print(kind["lists"][:30], [(b["name"], b["who"][1], b["stats"]) for b in kind["builds"]][:2])
    known["middle"] = middle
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
    slug = lambda names: re.sub(r"[^a-z0-9]+", "-", " ".join(sorted(names)).lower().replace("'", "")).strip("-")  # slugOf() in shape.js
    lists = [{"deck": slug(r[0]), "main": dict.fromkeys(r[1], 1), "heads": r[0], "points": r[2], "games": r[3], "draws": r[2] - 5 * r[5], "date": r[4], "who": r[6]} for r in rows]
    check(lists, RULES["cedh"]["enough"])
    dump(OUT / "scores.json.gz", abilities(lists, json.loads((VIZ / "data/ability_cards.json").read_text()), RULES["cedh"], pieces(rows, cards)))
    dump(OUT / "stats.json.gz", {"read": stats["retrieved"], "decks": decks, "packs": packs, "builds": known["builds"], "middle": known["middle"], "lists": len(rows), "from": min(r[4] for r in rows), "to": max(r[4] for r in rows)})


if __name__ == "__main__":
    main()
