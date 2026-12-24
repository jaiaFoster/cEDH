"""VIZ-001: compute and SAVE the 3D layout for the Creature Factory deck.

    python3 viz/build_layout.py        # needs numpy; writes viz/data/creature_factory.json

Run this only when the map itself should change. viz/build_page.py reads the saved coordinates,
so ordinary page edits never move a card.

Distance between two cards = (1 - W_PACKAGE) * play distance + W_PACKAGE * package distance
  play distance     1 - phi, where phi is the correlation of the two cards' presence across
                    distinct Thrasios/Tymna tournament lists (negative phi pushes cards apart).
                    phi is shrunk toward 0 when few lists decide it (staples everyone plays)
  package distance  1 - cosine of package membership (primary weight 1, secondary 0.6)
3D coordinates come from stress-majorization MDS (SMACOF) with a fixed seed, then a small
minimum-spacing pass so points stay tappable.

List selection reuses sim/analysis/build_deckbuild008_package_census.py: its event filter, minus
the owner's own lists. Repeat registrations of an identical list by one player count once.
No player names or ids are written out.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
VIZ = ROOT / "viz"
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "sim" / "analysis"))
import build_deckbuild008_package_census as census  # noqa: E402

CUTOFF = "2026-12-21"
SEED = 7
W_PACKAGE = 0.25
SECONDARY = 0.6
SHRINK = 25
MIN_GAP = 0.17
DECK = ROOT / "data/deck_sources/moxfield/tymna-thrasios/current.json"
SOURCES = VIZ / "data/label_sources.json"


def front(name):
    return name.split(" // ")[0]


def load_cards():
    cache = {}
    for d in sorted((ROOT / "data/cards_cache").glob("oracle-*")):
        for f in d.glob("*.json"):
            c = json.loads(f.read_text(encoding="utf-8"))
            if "name" in c:
                cache[c["name"]] = c
    return cache


def label_cards(deck, cache, cfg, src):
    out = []
    for c in deck["cards"]:
        n = c["name"]
        facts = cache.get(n) or cfg["card_facts_not_in_cache"][n]
        have = set(src["cards"][n]["tags"]) | set(src["cards"][n]["parents"])
        is_land = "Land" in facts["type_line"].split(" // ")[0]
        why = {}
        for pk, rules in cfg["tags"].items():
            hit = [r for r in rules if all(t in have for t in r.split("+"))]
            if hit:
                why[pk] = hit
        if is_land:
            why.pop("tutor", None)  # fetchlands are tagged as land tutors
            why.pop("fast", None)
        if "Land" in facts["type_line"]:
            why["land"] = ["land type"]
        if "manaeng" in why:
            why.pop("fast", None)
        if any(n in v["cards"] for v in src["combos"]):
            why["combo"] = ["Commander Spellbook"]
        if "oracle" in why:
            why.pop("combo", None)
        extra = cfg["extra"].get(n)
        for pk in extra["packages"] if extra else []:
            why.setdefault(pk, [extra["why"]])
        pks = [x for x in cfg["order"] if x in why]
        if "land" in pks and not is_land:  # spell // land cards lead with the spell
            pks = [x for x in pks if x != "land"] + ["land"]
        if n in cfg["extra"]:
            pks = [x for x in pks if x not in extra["packages"]] + extra["packages"]
        if not pks:
            pks, why = ["toolbox"], {"toolbox": []}
        out.append({"name": n, "cost": facts["mana_cost"], "type": facts["type_line"],
                    "packages": pks, "why": [", ".join(why[x]) for x in pks]})
    return out


def smacof(D, X, iters=3000, tol=1e-10):
    n = len(D)
    last = None
    for _ in range(iters):
        d = np.linalg.norm(X[:, None] - X[None], axis=2)
        stress = ((d - D) ** 2).sum() / (D ** 2).sum()
        if last is not None and last - stress < tol:
            break
        last = stress
        with np.errstate(divide="ignore", invalid="ignore"):
            B = np.where(d > 1e-12, -D / d, 0.0)
        np.fill_diagonal(B, 0)
        np.fill_diagonal(B, -B.sum(1))
        X = B @ X / n
    return X, last


def layout(D):
    rng = np.random.default_rng(SEED)
    n = len(D)
    J = np.eye(n) - 1 / n
    vals, vecs = np.linalg.eigh(-0.5 * J @ (D ** 2) @ J)
    classical = vecs[:, -3:] * np.sqrt(np.maximum(vals[-3:], 0))
    starts = [classical] + [rng.normal(size=(n, 3)) for _ in range(12)]
    X, stress = min((smacof(D, s) for s in starts), key=lambda t: t[1])
    X = X - X.mean(0)
    X /= np.linalg.norm(X, axis=1).max()
    for _ in range(400):  # minimum spacing
        diff = X[:, None] - X[None]
        d = np.linalg.norm(diff, axis=2) + np.eye(n) * 9
        push = np.maximum(MIN_GAP - d, 0)
        if push.max() < 1e-4:
            break
        X = X + 0.5 * (diff / d[..., None] * push[..., None]).sum(1)
    _, _, Vt = np.linalg.svd(X - X.mean(0), full_matrices=False)  # widest axis across, fixed signs
    Vt *= np.sign(Vt[np.arange(3), np.abs(Vt).argmax(1)])[:, None]
    X = (X - X.mean(0)) @ Vt.T
    return X / np.linalg.norm(X, axis=1).max(), float(np.sqrt(stress))


def main():
    cfg = json.loads((VIZ / "packages.json").read_text(encoding="utf-8"))
    deck = json.loads(DECK.read_text(encoding="utf-8"))
    src = json.loads(SOURCES.read_text(encoding="utf-8"))
    assert src["deck_content_hash"] == deck["content_hash"], "deck changed: rerun fetch_labels.py"
    cards = label_cards(deck, load_cards(), cfg, src)
    n = len(cards)
    assert n == 98

    census.DATA_CUTOFF = CUTOFF
    rows, _ = census.load_population()
    rows = [r for r in rows if not r["subject"]]
    lists = {}
    for r in rows:
        key = (r["player_id"], frozenset(front(c) for c in r["cards"]))
        lists.setdefault(key, r)
    M = np.array([[front(c["name"]) in k[1] for c in cards] for k in sorted(
        lists, key=lambda k: (k[0], sorted(k[1])))], float)
    N = len(M)
    both = M.T @ M
    cnt = M.sum(0)
    p = cnt / N
    sd = np.sqrt(p * (1 - p))
    denom = np.outer(sd, sd)
    phi = np.where(denom > 0, (both / N - np.outer(p, p)) / np.where(denom > 0, denom, 1), 0.0)
    # Near-universal cards: phi rests on the few lists that skip them, so shrink by that count.
    rare = np.minimum(cnt, N - cnt)
    evidence = np.minimum.outer(rare, rare)
    phi *= evidence / (evidence + SHRINK)
    np.fill_diagonal(phi, 1)

    ids = [x["id"] for x in cfg["packages"]]
    P = np.zeros((n, len(ids)))
    for i, c in enumerate(cards):
        for j, pk in enumerate(c["packages"]):
            P[i, ids.index(pk)] = 1 if j == 0 else SECONDARY
    P /= np.linalg.norm(P, axis=1, keepdims=True)
    D = (1 - W_PACKAGE) * (1 - phi) + W_PACKAGE * (1 - P @ P.T)
    np.fill_diagonal(D, 0)
    D = np.maximum(D, 0)
    X, stress = layout(D)

    d3 = np.linalg.norm(X[:, None] - X[None], axis=2) + np.eye(n) * 99
    prim = np.array([c["packages"][0] for c in cards])
    near5 = np.argsort(d3, axis=1, kind="stable")[:, :5]
    iu = np.triu_indices(n, 1)
    quality = {
        "stress1": round(stress, 3),
        "same_package_share_of_5_nearest": round(float((prim[near5] == prim[:, None]).mean()), 3),
        "same_package_share_by_chance": round(float(np.mean([(prim == x).sum() - 1 for x in prim]) / (n - 1)), 3),
        "corr_map_distance_vs_target": round(float(np.corrcoef(d3[iu], D[iu])[0, 1]), 3),
        "corr_map_distance_vs_play_distance": round(float(np.corrcoef(d3[iu], 1 - phi[iu])[0, 1]), 3),
    }
    for i, c in enumerate(cards):
        c["xyz"] = [round(float(v), 4) for v in X[i]]
        c["lists"] = int(cnt[i])
        c["near"] = [int(j) for j in near5[i][:4]]
        order = np.argsort(-phi[i], kind="stable")
        c["pairs"] = [{"card": int(j), "with": round(float(both[i, j] / cnt[i]), 3),
                       "phi": round(float(phi[i, j]), 3)}
                      for j in order if j != i and phi[i, j] >= 0.15][:4]
    out = {
        "deck": {"name": deck["deck_name"], "url": deck["source"]["url"],
                 "commanders": [c["name"] for c in deck["commanders"]],
                 "moxfield_version": deck["moxfield_version"], "updated": deck["moxfield_updated_at"][:10],
                 "content_hash": deck["content_hash"]},
        "tournaments": {"lists": N, "players": len({k[0] for k in lists}),
                        "events": len({r["tid"] for r in rows}),
                        "from": min(r["date"] for r in rows), "to": max(r["date"] for r in rows),
                        "source": "TopDeck.gg", "url": "https://topdeck.gg"},
        "layout": {"seed": SEED, "package_weight": W_PACKAGE, "quality": quality},
        "labels": {"scryfall_tags_updated": src["scryfall_tags_updated"][:10]},
        "combos": [{"id": v["id"], "result": v["result"],
                    "cards": [next(i for i, c in enumerate(cards) if c["name"] == n) for n in v["cards"]]}
                   for v in src["combos"]],
        "packages": cfg["packages"], "cards": cards,
    }
    (VIZ / "data/creature_factory.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({**out["tournaments"], **quality}, indent=1))
    for x in ids:
        print(x, sum(prim == x), [c["name"] + ("+" + "+".join(c["packages"][1:]) if c["packages"][1:] else "")
                                  for c in cards if c["packages"][0] == x])


if __name__ == "__main__":
    main()
