"""How the cards and decks that Discord players talk about did in tournaments. Standard library and numpy, no network, a few seconds.

    python3 viz/build_talk.py

Reads  data/discord.json, data/known_packages.json and the TopDeck snapshots
Writes data/discord_results.json    no player names or ids

A card's number is points per game of lists with it against lists of the same build without it, after taking out how well each pilot does
with their other lists. The 90% range comes from drawing the pilots again 1,000 times, so one busy pilot cannot decide it. With about 50
cards tested, a few will look clear by luck. A card needs 40 games on both sides of a build to count there, and 25 lists in all.
"""
import json
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from build_stats import EVENTS, VIZ, results

ENOUGH, LISTS, DRAWS = 40, 25, 1000


def main():
    talk = json.loads((VIZ / "data/discord.json").read_text(encoding="utf-8"))
    kind = next(k for k in json.loads((VIZ / "data/known_packages.json").read_text(encoding="utf-8"))["builds"] if k["lists"] == talk["lists"])["builds"]
    with ProcessPoolExecutor() as pool:
        rows = [r for chunk in pool.map(results, sorted(EVENTS), chunksize=40) for r in chunk if r[3]]
    part = lambda main: next(i for i, b in enumerate(kind) if not b["marks"] or sum(c in main for c in b["marks"]) >= b["least"])
    field, theirs = defaultdict(lambda: [1.25 * 50, 50]), defaultdict(lambda: [0, 0])
    for cmd, _, points, games, *_ in rows:
        field[cmd][0] += points
        field[cmd][1] += games
    usual = {k: p / g for k, (p, g) in field.items()}
    for cmd, _, points, games, *_, who in rows:
        theirs[who][0] += points - usual[cmd] * games
        theirs[who][1] += games
    mine = [r for r in rows if r[0] == tuple(sorted(talk["commanders"]))]
    points, games, build, main = np.zeros(len(mine)), np.array([r[3] for r in mine], float), np.array([part(r[1]) for r in mine]), [r[1] for r in mine]
    for i, (cmd, _, p, g, *_, who) in enumerate(mine):  # the pilot's edge, from their other lists only
        a, n = theirs[who][0] - (p - usual[cmd] * g), theirs[who][1] - g
        points[i] = p - a / (n + 20) * g
    pilots = {w: i for i, w in enumerate(dict.fromkeys(r[7] for r in mine))}
    who = np.array([pilots[r[7]] for r in mine])
    times = np.random.default_rng(1).multinomial(len(pilots), [1 / len(pilots)] * len(pilots), DRAWS)[:, who]
    times = np.vstack([np.ones(len(mine)), times])  # the first row is the real thing
    out = {}
    for card in talk["cards"]:
        has = np.array([card in m for m in main])
        num = den = np.zeros(DRAWS + 1)
        for b in range(len(kind)):
            (ga, pa), (gb, pb) = [(times[:, at] @ games[at], times[:, at] @ points[at]) for at in ((build == b) & has, (build == b) & ~has)]
            if min(ga[0], gb[0]) < ENOUGH:
                continue
            w = ga * gb / np.maximum(1, ga + gb)
            num, den = num + w * (pa / np.maximum(1, ga) - pb / np.maximum(1, gb)), den + w
        n = int(has.sum())
        out[card] = [n] if n < LISTS or not np.all(den > 0) else [n, *(round(float(x), 2) for x in (num[0] / den[0], *np.quantile(num[1:] / den[1:], [.05, .95])))]
        print(f"{card:32}", out[card])
    decks = {}
    for slug, d in talk["beat"].items():
        l = [r for r in rows if r[0] == tuple(sorted(d["commanders"]))]
        when = [[r for r in l if a <= r[4][:7] <= z] for a, z in (("2026-07", "2026-10"), ("2026-11", "2026-12"))]
        decks[slug] = [[len(x), round(sum(r[5] for r in x) / sum(r[3] for r in x), 3)] for x in when]
        print(slug, decks[slug])
    (VIZ / "data/discord_results.json").write_text(json.dumps({"lists": len(mine), "from": min(r[4] for r in rows), "to": max(r[4] for r in rows), "cards": out, "decks": decks}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
