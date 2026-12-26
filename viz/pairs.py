"""Cards that travel together, and how lists holding both did. Needs numpy. Used by build_stats.py, and by build_mtgo.py for the check in hold_up.

Two cards travel together if one commander's lists hold both more often than chance would (phi of at least .2, and far past luck).
For each such pair, the points per game of lists with both are set against what the two cards do on their own: the gain from one card
plus the gain from the other, over lists with neither. So a line is about the pair, not about one strong or weak card in it. Cards that
more than COMMON of the lists play get no line: the few lists without them are odd ones, and say little. One player often enters the same list many times, so the error is worked out per player. Many pairs are tried, so a result only counts as clear if it survives
a 10% false discovery rate (Benjamini-Hochberg).
"""
import math
from collections import Counter

import numpy as np

EACH = 40     # lists with both cards
ALONE = 20    # lists with only one of them, for each, and with neither
COMMON = .75  # of the commander's lists


def contrast(has, I, J, rows):
    """For card columns I and J: the points per game of lists with both, less what each card does alone, and each player's pull on that number.
    The rows must be sorted by player."""
    pts, games = np.array([r[2] for r in rows], float), np.array([r[3] for r in rows], float)
    starts = [i for i in range(len(rows)) if not i or rows[i][-1] != rows[i - 1][-1]]
    effect, pull = np.zeros(len(I)), []
    for a in range(0, len(I), 1500):
        s = slice(a, a + 1500)
        (A, B), resid = (has[:, I[s]], has[:, J[s]]), 0
        for cell, sign in ((A & B, 1), (A & ~B, -1), (~A & B, -1), (~A & ~B, 1)):
            g = cell * games[:, None]
            total = g.sum(0)
            mean = pts @ cell / total
            effect[s] += sign * mean
            resid = resid + sign * (cell * pts[:, None] - g * mean) / total  # each list's pull on this group's average
        pull.append(np.add.reduceat(resid, starts, axis=0))
    return effect, pull


def pairs(rows, skip=(), each=EACH, alone=ALONE, luck=4.5):
    """rows: (commander, cards, points, games, ..., player last). Returns [[card, card, effect, low, high, 1 if clear]], 90% ranges."""
    rows = sorted((r for r in rows if r[3]), key=lambda r: r[-1])
    n, seen = len(rows), Counter(c for r in rows for c in r[1])
    names = sorted(c for c in seen if each <= seen[c] <= COMMON * n and c not in skip)
    has = np.array([[c in r[1] for c in names] for r in rows])
    share, both = has.mean(0), has.T.astype(float) @ has / n
    sd = np.sqrt(share * (1 - share))
    phi = (both - np.outer(share, share)) / np.outer(sd, sd)
    I, J = np.nonzero(np.triu((phi >= .2) & (phi * math.sqrt(n) > luck) & (both * n >= each) & (both.diagonal()[:, None] * n - both * n >= alone) & (both.diagonal()[None] * n - both * n >= alone)
                              & (n * (1 - share[:, None] - share[None] + both) >= alone), 1))
    if not len(I):
        return []
    effect, pull = contrast(has, I, J, rows)
    error = np.sqrt(np.concatenate([(x ** 2).sum(0) for x in pull]))
    p = np.array([math.erfc(abs(z) / math.sqrt(2)) for z in effect / error])
    rank = np.argsort(p)
    good = [k for k, i in enumerate(rank) if p[i] <= .1 * (k + 1) / len(p)]
    clear = set(rank[:good[-1] + 1].tolist()) if good else set()
    return [[names[I[i]], names[J[i]], *(round(float(effect[i] + d * error[i]), 2) for d in (0, -1.645, 1.645)), int(i in clear)] for i in rank.tolist()]


def hold_up(decks, date, skip=(), each=EACH, alone=ALONE, luck=4.5, new_players=False):
    """Do pair results from the first 60% of lists show up again in later ones? decks: lists of rows, one per deck. date(row) gives its day.
    Returns (pairs compared, slope, its error). A slope of 1 means they come back in full, 0 means not at all. The error is per player."""
    days = sorted(date(r) for l in decks for r in l)
    cut, top, low, voice, n = days[len(days) * 6 // 10], 0, 0, Counter(), 0
    known = {r[-1] for l in decks for r in l if date(r) < cut}
    for l in decks:
        new = sorted((r for r in l if date(r) >= cut and r[3] and not (new_players and r[-1] in known)), key=lambda r: r[-1])
        old = pairs([r for r in l if date(r) < cut], skip, each, alone, luck)
        if not old or not new:
            continue
        names = sorted({c for p in old for c in p[:2]})
        has = np.array([[c in r[1] for c in names] for r in new])
        I, J = (np.array([names.index(p[k]) for p in old]) for k in (0, 1))
        A, B = has[:, I], has[:, J]
        ok = np.min([(A & B).sum(0), (A & ~B).sum(0), (~A & B).sum(0), (~A & ~B).sum(0)], axis=0) >= 3
        if not ok.any():
            continue
        was = np.array([p[2] for p in old])[ok]
        now, pull = contrast(has, I[ok], J[ok], new)
        pull = np.concatenate(pull, axis=1)
        w = was / np.maximum((pull ** 2).sum(0), 1e-9)
        n, top, low = n + int(ok.sum()), top + w @ now, low + w @ was
        for who, v in zip(sorted({r[-1] for r in new}), pull @ w):
            voice[who] += v
    return (n, round(float(top / low), 3), round(float(math.sqrt(sum(v * v for v in voice.values())) / low), 3)) if low else (0, math.nan, math.nan)
