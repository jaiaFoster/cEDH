"""Ability scores for a list, seven in cEDH and six elsewhere, the same way in every format. Used by build_stats.py (cEDH) and build_mtgo.py (Modern, Legacy);
the page does the same sums in src/scores.js.

Scores:   sums over the list, each ranked against every stored list of the format. They say what a deck does, and nothing about how it finishes.
Strength: how a deck finishes once its pilots are taken out (`strength`), kept apart from the scores.
"""
import math
from collections import Counter, defaultdict

import numpy as np

ZONE = 3       # a commander is always there, so it counts as three cards
SHARP = 1.1    # how far from the middle of the triangle an unusual list lands
KNOWN = 5      # a card this many lists play is a known one
ENOUGH = 40    # lists before a deck gets an average list of its own
SHOW = 10      # lists before a deck's strength is shown, with its margin


def raw(rows, worth, lead):
    """Sums per list, one for each number a card has. rows: {deck, main: {card: copies}, heads, points, games}. lead: what the commanders with numbers of their own give."""
    X = np.zeros((len(rows), len(next(iter(worth.values())))))
    for i, r in enumerate(rows):
        for n, q in r["main"].items():
            if n in worth:
                X[i] += np.multiply(worth[n], q)
        for n in r["heads"]:
            if n in lead or n in worth:
                X[i] += np.multiply(lead.get(n) or worth[n], ZONE)
    return X.round(2)


def effect(X, y, games):
    """Change in y for a step of one standard deviation in each score, the others held still: [value, low, high], 90%."""
    A = X * games[:, None]
    H = np.linalg.pinv(A.T @ X)
    b = H @ A.T @ y
    e = X * ((y - X @ b) * games)[:, None]
    half = 1.645 * np.sqrt((H @ (e.T @ e) @ H).diagonal())
    return [[round(float(v), 4) for v in (m, m - h, m + h)] for m, h in zip(b, half)]


def across(e, g, one, other):
    """Covariance of results between lists that share `one` but not `other`: what the first has in common once the second is different."""
    def ends(key):
        s, w = np.zeros(key.max() + 1), np.zeros(key.max() + 1)
        np.add.at(s, key, g * e)
        np.add.at(w, key, g)
        return (s * s).sum(), (w * w).sum()
    both = np.unique(np.stack([one, other]), axis=1, return_inverse=True)[1].ravel()
    (a, b), (c, d) = ends(one), ends(both)
    return max(1e-4, (a - c) / (b - d))


def strength(rows):
    """Each deck's result with its pilots taken out, and each list's pilot. A list's points per game are the deck, the pilot, the field it met and luck. Pilots who
    play several decks tell the two apart. Decks and pilots with few games are pulled toward the average, by how far decks and pilots really differ.
    Returns {deck: [points per game above an average deck, half of a 90% range, the same before pilots are taken out, its pilots]}, the pilot of each row, and the spreads."""
    number = lambda key: np.unique([str(r.get(key, "")) for r in rows], return_inverse=True)
    names, D = number("deck")
    P, E = number("who")[1], number("event")[1]
    g = np.array([r["games"] for r in rows], float)
    y = np.array([r["points"] / r["games"] if r["games"] else 0 for r in rows])
    mean, nd, np_, met = (g @ y) / g.sum(), len(names), P.max() + 1, 0
    vd, vp = across(y - mean, g, D, P), across(y - mean, g, P, D)
    ve = max(.01, ((y - mean) ** 2 * g)[g > 0].mean() - (vd + vp) * g.mean())
    gd, gp = np.bincount(D, g, nd), np.bincount(P, g, np_) + ve / vp
    G = np.zeros((np_, nd), np.float32)
    np.add.at(G, (P, D), g)
    A = np.linalg.inv(np.diag(gd + ve / vd) - (G / gp[:, None]).T.astype(float) @ G)
    for _ in range(8 if E.max() else 1):  # the stronger the field at an event, the fewer points for everyone
        r = g * (y - mean + met)
        p_ = np.bincount(P, r, np_)
        d = A @ (np.bincount(D, r, nd) - G.T @ (p_ / gp))
        p = (p_ - G @ d) / gp
        if E.max():
            met = (np.bincount(E, g * (d[D] + p[P])) / np.maximum(1, np.bincount(E, g)))[E]
            met -= g @ met / g.sum()
    middle = gd @ d / gd.sum()
    first, crew = np.bincount(D, g * (y - mean), nd) / (gd + ve / vd), np.bincount(D, g * p[P], nd) / np.maximum(1, gd)
    first, crew = first - gd @ first / gd.sum(), crew - gd @ crew / gd.sum()
    half = 1.645 * np.sqrt(ve * A.diagonal())
    return ({n: [round(float(v), 3) for v in (d[i] - middle, half[i], first[i], crew[i])] for i, n in enumerate(names)}, p[P] - met,
            {"decks": round(float(vd ** .5), 3), "pilots": round(float(vp ** .5), 3), "game": round(float(ve ** .5), 3), "both": int((np.bincount(np.unique(np.stack([P, D]), axis=1)[0]) > 1).sum()), "players": int(np_)})


def shares(A, mean, sd):
    """Turbo, midrange, slop as shares that add up to 1. A list with an average amount of each sits in the middle."""
    e = np.exp(SHARP * (A - mean) / sd)
    return e / e.sum(1, keepdims=True)


def pays(cuts, decks, fair, spread, pull=10, tries=1000):
    """Which scores the stronger decks have more of, pilots taken out, all scores at once: change in points per game for a step of one standard deviation between decks, with a 90%
    range. `hold` says how well the same sum foretells a deck left out of it, from 0 to 1. Decks count by how sure their strength is."""
    place = lambda k, x: 1 + (sum(v < x for v in cuts[k]) + sum(v <= x for v in cuts[k])) / 2
    X = np.array([[place(k, x) for k, x in enumerate(decks[d]["sums"])] for d in decks])
    by, half = np.array([fair[d][:2] for d in decks]).T
    sure = np.clip(1 - (half / 1.645 / spread["decks"]) ** 2, .05, 1)
    y, mid, sd = by / sure, X.mean(0), X.std(0)  # undo the pull toward average, which would count twice
    Z = np.hstack([np.ones((len(X), 1)), (X - mid) / sd])
    R = np.diag([0] + [pull] * len(cuts))
    fit = lambda i: np.linalg.solve((Z[i] * sure[i, None]).T @ Z[i] + R, (Z[i] * sure[i, None]).T @ y[i])
    every, draw = np.arange(len(X)), np.random.default_rng(1)
    b, runs = fit(every), np.array([fit(draw.integers(0, len(X), len(X)))[1:] for _ in range(tries)])
    left = np.array([Z[i] @ fit(np.delete(every, i)) for i in every])
    mean = lambda v: v - np.average(v, weights=sure)
    hold = (sure * mean(left) * mean(y)).sum() / math.sqrt((sure * mean(left) ** 2).sum() * (sure * mean(y) ** 2).sum())
    lo, hi = np.quantile(runs, [.05, .95], axis=0)
    return {"base": round(float(b[0]), 4), "mid": mid.round(2).tolist(), "sd": sd.round(2).tolist(), "by": [[round(float(v), 4) for v in t] for t in zip(b[1:], lo, hi)], "hold": round(float(hold), 2)}


def abilities(rows, worth, scores, lead=None):
    """worth: {card: a number for each score, then in cEDH its pull toward turbo, midrange and slop}. lead: the same for commanders judged by hand."""
    N, lead = scores, lead or {}
    X = raw(rows, worth, lead)
    X, A = X[:, :N], X[:, N:]
    if A.shape[1]:
        mid_a, sd_a = A.mean(0).round(3), A.std(0).round(3)
        place = shares(A, mid_a, sd_a)
    cuts = [[round(float(v), 2) for v in np.quantile(X[:, k], np.arange(1, 20) / 20)] for k in range(N)]
    at = defaultdict(list)
    for i, r in enumerate(rows):
        at[r["deck"]].append(i)
    fair, pilot, spread = strength(rows)
    decks, Z, Y, G = {}, [], [], []
    for d, l in at.items():
        if not d or len(l) < ENOUGH:
            continue
        decks[d] = {"n": len(l), "sums": [round(float(v), 2) for v in X[l].mean(0)], **({"arch": [round(float(v), 3) for v in place[l].mean(0)]} if A.shape[1] else {})}
        l = [i for i in l if rows[i]["games"]]
        g = np.array([rows[i]["games"] for i in l], float)
        mid_ = lambda v: (v.T * g).T.sum(0) / g.sum()
        y = np.array([[rows[i]["points"] / rows[i]["games"] - pilot[i], rows[i].get("draws", 0) / rows[i]["games"]] for i in l])
        sd = X[l].std(0)
        Z.append((X[l] - mid_(X[l])) / np.where(sd > 0, sd, 1))
        Y.append(y - mid_(y))
        G.append(g)
    Z, Y, G = np.concatenate(Z), np.concatenate(Y), np.concatenate(G)
    count = Counter(n for r in rows for n in r["main"])
    out = {"zone": ZONE, "cuts": cuts, "decks": decks, "cards": {n: w[:N] for n, w in worth.items() if any(w[:N])}, "known": (known := sorted(n for n, k in count.items() if k >= KNOWN)), "field": [round(1000 * count[n] / len(rows)) for n in known],  # field: lists in 1000 that play each known card
           "fair": {d: [*fair[d], len(l)] for d, l in sorted(at.items()) if d and len(l) >= SHOW}, "spread": spread, "lists": len(rows), "ppg": effect(Z, Y[:, 0], G)}
    goes = pays(cuts, decks, fair, spread)
    if goes["hold"] >= .3:  # else the scores say nothing of how a deck does, as in Modern and Legacy (December 2026)
        out["pays"] = goes
    if A.shape[1]:
        out["lead"] = {n: w[:N] for n, w in lead.items()}
        out["arch"] = {"cards": {n: w[N:] for n, w in worth.items() if any(w[N:])}, "lead": {n: w[N:] for n, w in lead.items()}, "mean": mid_a.tolist(), "sd": sd_a.tolist(), "sharp": SHARP}
    if any("draws" in r for r in rows):
        out["draw"] = effect(Z, Y[:, 1], G)
    print(f"scores: {len(rows)} lists, {len(decks)} decks, spreads {spread}, results {out['ppg']}")
    print("pays", goes)
    print("strongest", {d: v[:2] for d, v in sorted(out["fair"].items(), key=lambda x: x[1][1] - x[1][0])[:8]})
    return out
