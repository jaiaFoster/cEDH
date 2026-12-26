"""Five ability scores for a cEDH list, 1 to 20 against every stored tournament list. Used by build_stats.py; the page does the same sum in src/scores.js."""
import gzip
import json
from collections import defaultdict

import numpy as np

from build_cards import OUT, VIZ, front

KEYS = ["speed", "resilience", "consistency", "flow", "combos"]
ZONE = 3      # a commander is always there, so it counts as three cards
ENOUGH = 40


def raw(rows, cards):
    """One row of five sums per list. The last is how many of its cards are in a combo the list holds whole."""
    worth = json.loads((VIZ / "data/ability_cards.json").read_text())
    at = {front(c[0]): i for i, c in enumerate(cards)}
    W = np.array([worth.get(front(c[0]), [0] * 4) for c in cards])
    n = len(rows)
    X, held, zone = np.zeros((n, 5)), np.zeros((len(cards), n // 8 + 1), np.uint8), np.zeros((len(cards), n // 8 + 1), np.uint8)
    for i, r in enumerate(rows):
        main, cmd = [at[c] for c in r[1] if c in at], [at[c] for c in r[0] if c in at]
        X[i, :4] = W[main].sum(0) + ZONE * W[cmd].sum(0)
        for ids, bits in ((main, held), (cmd, zone)):
            for j in ids:
                bits[j, i >> 3] |= 1 << (i & 7)
    either, piece = held | zone, defaultdict(lambda: np.zeros(n // 8 + 1, np.uint8))
    for _, ids, _ in json.loads(gzip.decompress((OUT / "combos.json.gz").read_bytes()))["combos"]:
        has = np.full(n // 8 + 1, 255, np.uint8)
        for i in ids:
            has = has & (either[i] if i >= 0 else zone[-i - 1])
        if has.any():
            for i in ids:
                piece[i if i >= 0 else -i - 1] |= has
    for bits in piece.values():
        X[:, 4] += np.unpackbits(bits, bitorder="little")[:n]
    return X.round(2)


def effect(X, y, games):
    """Change in y for a step of one standard deviation in each score, the others held still: [value, low, high], 90%."""
    A = X * games[:, None]
    H = np.linalg.inv(A.T @ X)
    b = H @ A.T @ y
    e = X * ((y - X @ b) * games)[:, None]
    half = 1.645 * np.sqrt((H @ (e.T @ e) @ H).diagonal())
    return [[round(float(v), 4) for v in (m, m - h, m + h)] for m, h in zip(b, half)]


def abilities(rows, cards, slug):
    X = raw(rows, cards)
    cuts = [[round(float(v), 2) for v in np.quantile(X[:, k], np.arange(1, 20) / 20)] for k in range(5)]
    by = defaultdict(list)
    for i, r in enumerate(rows):
        by[r[0]].append(i)
    usual, Z, Y, G = {}, [], [], []
    for cmd, l in by.items():
        if len(l) < ENOUGH:
            continue
        usual[slug(cmd)] = [len(l), *(round(float(v), 2) for v in X[l].mean(0))]
        l = [i for i in l if rows[i][3]]
        g = np.array([rows[i][3] for i in l])
        mid = lambda v: (v.T * g).T.sum(0) / g.sum()
        y = np.array([[rows[i][2] / rows[i][3], (rows[i][2] - 5 * rows[i][5]) / rows[i][3]] for i in l])  # points and draws per game
        sd = X[l].std(0)
        Z.append((X[l] - mid(X[l])) / np.where(sd > 0, sd, 1))
        Y.append(y - mid(y))
        G.append(g)
    Z, Y, G = np.concatenate(Z), np.concatenate(Y), np.concatenate(G).astype(float)
    worth = json.loads((VIZ / "data/ability_cards.json").read_text())
    return {"zone": ZONE, "cuts": cuts, "usual": usual, "cards": worth, "lists": len(rows), "judged": len(G),
            "ppg": effect(Z, Y[:, 0], G), "draw": effect(Z, Y[:, 1], G)}
