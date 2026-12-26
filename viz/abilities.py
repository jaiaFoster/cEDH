"""Six ability scores for a list, the same way in every format. Used by build_stats.py (cEDH) and build_mtgo.py (Modern, Legacy);
the page does the same sums in src/scores.js.

Shape: six sums over the list, each ranked against every stored list of the format. It shows where a deck puts its strength.
Size:  how lists like this finish. The deck's own results, pulled toward the middle when there are few, then what its cards add.
A card's effect compares lists of one deck with and without it, and is also pulled in. `check` tests it on later events and new players.
"""
import math
from collections import Counter, defaultdict

import numpy as np

KEYS = ["speed", "mana", "resilience", "consistency", "flow", "finish"]
ZONE = 3       # a commander is always there, so it counts as three cards
KNOWN = 5      # a card this many lists play is a known one
HOLD = 3000    # games' worth of doubt about a single card
# pull: games of doubt about a deck's own results. cards: how much of the summed card effects to believe, from `check`.
# In 60-card formats card effects failed the check for new players (December 2026), so size comes from the deck alone.
# least: decks whose results lie closer together than this are drawn as nearly the same size, not stretched apart.
RULES = {"cedh": {"enough": 40, "pull": 150, "cards": .11, "least": 0}, "sixty": {"enough": 40, "pull": 400, "cards": 0, "least": .04}}


def raw(rows, worth, pieces=None):
    """Six sums per list. rows: {deck, main: {card: copies}, heads, points, games}. pieces: cards in whole combos, per list."""
    X = np.zeros((len(rows), 6))
    for i, r in enumerate(rows):
        for n, q in r["main"].items():
            if n in worth:
                X[i] += np.multiply(worth[n], q)
        for n in r["heads"]:
            if n in worth:
                X[i] += np.multiply(worth[n], ZONE)
    if pieces is not None:
        X[:, 5] += pieces
    return X.round(2)


def effect(X, y, games):
    """Change in y for a step of one standard deviation in each score, the others held still: [value, low, high], 90%."""
    A = X * games[:, None]
    H = np.linalg.pinv(A.T @ X)
    b = H @ A.T @ y
    e = X * ((y - X @ b) * games)[:, None]
    half = 1.645 * np.sqrt((H @ (e.T @ e) @ H).diagonal())
    return [[round(float(v), 4) for v in (m, m - h, m + h)] for m, h in zip(b, half)]


def by_deck(rows):
    d = defaultdict(list)
    for r in rows:
        d[r["deck"]].append(r)
    return d


def card_effects(l):
    """{card: points per game with it, less without it}, pulled toward zero. Cards nearly all or hardly any of the lists play tell nothing."""
    g, p, a = sum(r["games"] for r in l), sum(r["points"] for r in l), defaultdict(lambda: [0, 0])
    for r in l:
        for n in r["main"]:
            a[n][0] += r["points"]
            a[n][1] += r["games"]
    out = {}
    for n, (pp, gg) in a.items():
        if min(gg, g - gg) >= 20:
            m = gg * (g - gg) / g
            out[n] = (pp / gg - (p - pp) / (g - gg)) * m / (m + HOLD)
    return out


def check(rows, enough):
    """Do card effects from the first 60% of lists say anything about later lists? Slope with its standard error, for all players and for new ones."""
    rows = sorted(rows, key=lambda r: r["date"])
    cut = rows[len(rows) * 6 // 10]["date"]
    old, new = [r for r in rows if r["date"] < cut], [r for r in rows if r["date"] >= cut and r["games"]]
    seen, eff = {r["who"] for r in old}, {d: card_effects(l) for d, l in by_deck(old).items() if len(l) >= enough}
    for name, part in (("later lists", new), ("later lists by new players", [r for r in new if r["who"] not in seen])):
        F, Y, G = [], [], []
        for d, l in by_deck(part).items():
            if d in eff:
                f, y, g = (np.array(v, float) for v in zip(*[(sum(eff[d].get(n, 0) for n in r["main"]), r["points"] / r["games"], r["games"]) for r in l]))
                F.append(f - np.average(f, weights=g)); Y.append(y - np.average(y, weights=g)); G.append(g)
        f, y, g = map(np.concatenate, (F, Y, G))
        b = (g * f * y).sum() / (g * f * f).sum()
        print(f"card effects on {name}: {len(f)} lists, slope {b:.3f} +- {np.sqrt((g * g * f * f * (y - b * f) ** 2).sum()) / (g * f * f).sum():.3f}, spread {f.std():.2f}")


def abilities(rows, worth, rules, pieces=None):
    enough, pull = rules["enough"], rules["pull"]
    X = raw(rows, worth, pieces)
    cuts = [[round(float(v), 2) for v in np.quantile(X[:, k], np.arange(1, 20) / 20)] for k in range(6)]
    at = defaultdict(list)
    for i, r in enumerate(rows):
        at[r["deck"]].append(i)
    ppg = lambda l: sum(rows[i]["points"] for i in l) / max(1, sum(rows[i]["games"] for i in l))
    mean = ppg(range(len(rows)))
    rare = ppg([i for d, l in at.items() if len(l) < enough or not d for i in l]) if any(len(l) < enough or not d for d, l in at.items()) else mean
    decks, names, number, Z, Y, G = {}, [], {}, [], [], []
    for d, l in at.items():
        if not d or len(l) < enough:
            continue
        games = sum(rows[i]["games"] for i in l)
        eff = card_effects([rows[i] for i in l]) if rules["cards"] else {}
        for n in eff:
            if n not in number:
                number[n] = len(names)
                names.append(n)
        mid = sum(sum(eff.get(n, 0) for n in rows[i]["main"]) for i in l) / len(l)
        decks[d] = {"n": len(l), "sums": [round(float(v), 2) for v in X[l].mean(0)], "result": round((ppg(l) * games + mean * pull) / (games + pull), 4), "mid": round(mid, 4),
                    "cards": {number[n]: round(v * 1000) for n, v in eff.items() if abs(v) >= .003}}
        l = [i for i in l if rows[i]["games"]]
        g = np.array([rows[i]["games"] for i in l], float)
        mid_ = lambda v: (v.T * g).T.sum(0) / g.sum()
        y = np.array([[rows[i]["points"] / rows[i]["games"], rows[i].get("draws", 0) / rows[i]["games"]] for i in l])
        sd = X[l].std(0)
        Z.append((X[l] - mid_(X[l])) / np.where(sd > 0, sd, 1))
        Y.append(y - mid_(y))
        G.append(g)
    Z, Y, G = np.concatenate(Z), np.concatenate(Y), np.concatenate(G)
    spread = math.sqrt(np.average([(x["result"] - mean) ** 2 for x in decks.values()], weights=[x["n"] for x in decks.values()]))
    count = Counter(n for r in rows for n in r["main"])
    out = {"zone": ZONE, "pieces": pieces is not None, "cuts": cuts, "decks": decks, "names": names, "cards": worth, "known": (known := sorted(n for n, k in count.items() if k >= KNOWN)), "field": [round(1000 * count[n] / len(rows)) for n in known],  # field: lists in 1000 that play each known card
           
           "mean": round(mean, 4), "rare": round(rare, 4), "spread": round(max(spread, rules["least"]), 4), "believe": rules["cards"], "lists": len(rows), "ppg": effect(Z, Y[:, 0], G)}
    if any("draws" in r for r in rows):
        out["draw"] = effect(Z, Y[:, 1], G)
    print(f"scores: {len(rows)} lists, {len(decks)} decks, mean {mean:.3f}, rare {rare:.3f}, spread {spread:.3f}, results {out['ppg']}")
    return out
