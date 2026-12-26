"""Cards that travel together, and how lists holding both did. Needs numpy. Used by build_stats.py.

Two cards travel together if one commander's lists hold both more often than chance would (phi of at least .2, and far past luck).
For each such pair, lists with both are compared with the commander's other lists, in points per game. One player often enters the
same list many times, so the error is worked out per player. Many pairs are tried, so a result only counts as clear if it survives
a 10% false discovery rate (Benjamini-Hochberg).
"""
import math
from collections import Counter

import numpy as np

EACH = 40  # lists on each side


def pairs(rows, skip=()):
    """rows: (commander, cards, points, games, ..., player last). Returns [[card, card, effect, low, high, 1 if clear]], 90% ranges."""
    rows = sorted((r for r in rows if r[3]), key=lambda r: r[-1])
    n, seen = len(rows), Counter(c for r in rows for c in r[1])
    names = sorted(c for c in seen if EACH <= seen[c] <= n - 10 and c not in skip)
    has = np.array([[c in r[1] for c in names] for r in rows])
    pts, games = np.array([r[2] for r in rows], float), np.array([r[3] for r in rows], float)
    starts = [i for i in range(n) if not i or rows[i][-1] != rows[i - 1][-1]]
    share, both = has.mean(0), has.T.astype(float) @ has / n
    sd = np.sqrt(share * (1 - share))
    phi = (both - np.outer(share, share)) / np.outer(sd, sd)
    I, J = np.nonzero(np.triu((phi >= .2) & (phi * math.sqrt(n) > 4.5) & (both * n >= EACH) & (both * n <= n - EACH), 1))
    if not len(I):
        return []
    effect, error = np.zeros(len(I)), np.zeros(len(I))
    for a in range(0, len(I), 1500):
        s = slice(a, a + 1500)
        A, resid = has[:, I[s]] & has[:, J[s]], 0
        for cell, sign in ((A, 1), (~A, -1)):
            g = cell * games[:, None]
            total = g.sum(0)
            mean = pts @ cell / total
            effect[s] += sign * mean
            resid = resid + sign * (cell * pts[:, None] - g * mean) / total  # each list's pull on this side's average
        error[s] = np.sqrt((np.add.reduceat(resid, starts, axis=0) ** 2).sum(0))
    p = np.array([math.erfc(abs(z) / math.sqrt(2)) for z in effect / error])
    rank = np.argsort(p)
    good = [k for k, i in enumerate(rank) if p[i] <= .1 * (k + 1) / len(p)]
    clear = set(rank[:good[-1] + 1].tolist()) if good else set()
    return [[names[I[i]], names[J[i]], *(round(float(effect[i] + d * error[i]), 2) for d in (0, -1.645, 1.645)), int(i in clear)] for i in rank.tolist()]
