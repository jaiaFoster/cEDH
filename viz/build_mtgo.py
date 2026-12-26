"""Modern and Legacy: names every Magic Online list, counts the metagame and picks one real list per deck. Needs numpy.

    git clone --depth 1 https://github.com/Badaro/MTGOFormatData <rules folder>
    python3 viz/fetch_mtgo.py legacy <event cache> 2026-10 2026-11 2026-12
    python3 viz/build_mtgo.py legacy <event cache> <rules folder> <bulk data folder>
    node viz/build_decks.js && python3 viz/build_page.py

Writes dist/cloud/data/<format>/ (card table, combos, lists per deck) and data/<format>.json. No player names.
Deck names follow MTGOFormatData (MIT license), read the way its own parser does.
"""
import json
import math
import re
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from abilities import RULES, abilities, check
from build_cards import VIZ, bulk, combos_of, dump, front, pick_cards, row_of, tags_of
from build_scores import worth60
from pairs import hold_up, pairs

# The last change to each banned list. Older events are a different format. https://magic.wizards.com/en/banned-restricted-list
FORMATS = {"modern": {"since": "2026-11-30", "banned": "Basking Broodscale and Malevolent Rumble"},
           "legacy": {"since": "2026-08-10", "banned": "The Fantasticar"}}
ALIAS = json.loads((VIZ / "data/mtgo_names.json").read_text(encoding="utf-8"))  # cards Magic Online prints under another name (Scryfall set om1)
WINS = 30  # lists with a card before its matches won are shown
DECKS, MIN_LISTS, SHARED, PER_DECK, SIDE, KEEP = 16, 12, 1200, 400, 32768, 26000  # SIDE: added to a card's number when it sits in the sideboard
GUILD = {"": "Colorless", "W": "Mono-White", "U": "Mono-Blue", "B": "Mono-Black", "R": "Mono-Red", "G": "Mono-Green", "WU": "Azorius", "UB": "Dimir", "BR": "Rakdos", "RG": "Gruul",
         "WG": "Selesnya", "WB": "Orzhov", "UR": "Izzet", "BG": "Golgari", "WR": "Boros", "UG": "Simic", "WUB": "Esper", "UBR": "Grixis", "BRG": "Jund", "WRG": "Naya", "WUG": "Bant",
         "WBR": "Mardu", "WUR": "Jeskai", "WBG": "Abzan", "UBG": "Sultai", "URG": "Temur"}


def loose(path):  # the rule files allow trailing commas
    return json.loads(re.sub(r",(\s*[}\]])", r"\1", path.read_text(encoding="utf-8-sig")))


def read_events(cache, since):
    rows, events = {}, 0
    for f in sorted(cache.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if d["starttime"][:10] <= since:
            continue
        rec = {w["loginid"]: (int(w["wins"]), int(w["losses"])) for w in d.get("winloss") or []}
        rank = {r["loginid"]: int(r["rank"]) for r in d.get("final_rank") or d.get("standings") or []}
        events += 1
        for x in d["decklists"]:
            main, side = ({}, {})
            for to, k in ((main, "main_deck"), (side, "sideboard_deck")):
                for c in x[k]:
                    n = front(c["card_attributes"]["card_name"].replace("/", " // ").replace(" //  //  ", " // ")).strip()
                    n = ALIAS.get(n, n)
                    to[n] = to.get(n, 0) + int(c["qty"])
            main, side = Counter(main), Counter(side)
            if sum(main.values()) >= 60:
                rows[d["event_id"], x["loginid"]] = {"event": d["description"], "url": "https://www.mtgo.com/decklist/" + f.stem, "date": d["starttime"][:10], "field": int((d.get("player_count") or {}).get("players") or len(d.get("standings") or [])),
                                                     "place": rank.get(x["loginid"], 99), "record": rec.get(x["loginid"], (0, 0)), "who": x["loginid"], "main": main, "side": side}
    return list(rows.values()), events


class Names:
    """MTGOFormatData's rules: every condition of an archetype must hold; the one with fewer conditions wins a tie."""
    def __init__(self, folder, fmt):
        f = folder / "Formats"
        own = f / fmt.capitalize()
        self.rules = [loose(p) for p in sorted((own / "Archetypes").glob("*.json"))]
        self.backup = [loose(p) for p in sorted((own / "Fallbacks").glob("*.json"))]
        self.land, self.spell = ({c["Name"]: c["Color"] for d in (loose(f / "card_colors.json"), loose(own / "color_overrides.json")) for c in d.get(k) or []} for k in ("Lands", "NonLands"))

    def holds(self, cond, m, s):
        kind, cards = cond["Type"], cond["Cards"]
        pool = m if kind.endswith("InMainboard") or kind.endswith("ContainMainboard") else s if kind.endswith("InSideboard") or kind.endswith("ContainSideboard") else {**m, **s}
        n = sum(c in pool for c in cards)
        return n == 0 if kind.startswith("DoesNot") else n >= 1 if kind.startswith("OneOr") else n >= 2 if kind.startswith("TwoOr") else cards[0] in pool

    def colors(self, r):
        lands = set("".join(self.land.get(c, "") for c in r["main"]))
        spells = set("".join(self.spell.get(c, "") for c in [*r["main"], *r["side"]]))
        return "".join(k for k in "WUBRG" if k in lands and k in spells)

    def name(self, r):
        hits = []
        for a in self.rules:
            if all(self.holds(c, r["main"], r["side"]) for c in a["Conditions"]):
                inner = [v for v in a.get("Variants") or [] if all(self.holds(c, r["main"], r["side"]) for c in v["Conditions"])]
                hits += [(len(a["Conditions"]) + len(v["Conditions"]), v) for v in inner] or [(len(a["Conditions"]), a)]
        if hits:
            best = min(hits, key=lambda h: h[0])[1]
        else:
            score = lambda b: sum(r["main"].get(c, 0) + r["side"].get(c, 0) for c in b["CommonCards"])
            best = max(self.backup, key=score)
            if score(best) < .1 * sum(r["main"].values()):
                return None
        words = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", best["Name"]).replace("Generic ", "")
        col = self.colors(r)
        return f"{GUILD.get(col, 'Five-Color' if len(col) == 5 else 'Four-Color')} {words}" if best["IncludeColorInName"] else words


def packages(c, have, cfg):
    """Jobs in a 60-card deck, main one first. A creature or planeswalker is a threat unless a rule in packages_60.json says otherwise."""
    kind = c["type_line"].split(" // ")[0]
    has = have | {"keyword:" + k.lower() for k in c.get("keywords", [])}
    fits = lambda r: all((t[1:] not in has) if t[0] == "!" else t in has for t in r.split("+"))
    why = [p for p, rules in cfg["tags"].items() if any(map(fits, rules))]
    if "Land" in kind:
        return ["land"] + [p for p in why if p == "answer"]
    body = "Creature" in kind or "Planeswalker" in kind
    if body:
        first = next((p for p, rules in cfg["creatures"].items() if any(map(fits, rules))), None)
        out = [first, "threat"] if first else ["threat"]
        return out + [p for p in why if p not in out]
    if not why:
        why = [p for p, rules in cfg["fallback"].items() if have & set(rules)]
    return why + (["land"] if "Land" in c["type_line"] else [])


def card_results(rows):
    """{card: [lists, matches won, low, high]} over the whole format, 90% range worked out per player. Only [lists] for cards in fewer than WINS lists."""
    rows = sorted(rows, key=lambda r: r["who"])
    won, games = (np.array(v, float) for v in zip(*[(r["record"][0], sum(r["record"])) for r in rows]))
    starts = [i for i in range(len(rows)) if not i or rows[i]["who"] != rows[i - 1]["who"]]
    out = {}
    for n, k in Counter(n for r in rows for n in r["pool"]).items():
        has = np.array([n in r["pool"] for r in rows], float)
        total, out[n] = has @ games, [k]
        if k >= WINS and total:
            rate = has @ won / total
            off = 1.645 * math.sqrt((np.add.reduceat(has * (won - games * rate), starts) ** 2).sum()) / total
            out[n] += [round(float(v), 3) for v in (rate, rate - off, rate + off)]
    return out


def pairs_hold(rows, basics):
    """Would Better and Worse lines be true here? Pairs of cards in one deck, by the same rules as cEDH and by looser ones, then the same pairs in later lists."""
    decks = defaultdict(list)
    for r in rows:
        decks[r["deck"]].append((r["deck"], r["pool"], r["record"][0], sum(r["record"]), r["date"], r["who"]))
    decks = [l for d, l in decks.items() if d != "Other" and len(l) >= 40]
    for rule in ((40, 20, 4.5), (20, 10, 4.5), (10, 5, 2)):
        found = [p for l in decks for p in pairs(l, basics, *rule)]
        later, new = (hold_up(decks, lambda r: r[4], basics, *rule, new) for new in (False, True))
        print(f"pairs with {rule[0]} lists of both and {rule[1]} of each alone: {len(found)}, clear {sum(p[5] for p in found)}. Later lists (pairs, slope, error): {later}, new players: {new}")


def main():
    fmt, (cache, rules, folder) = sys.argv[1], map(Path, sys.argv[2:5])
    since, out_ = FORMATS[fmt]["since"], VIZ / "dist/cloud/data" / fmt
    bulk(folder)
    rows, events = read_events(cache, since)
    who = Names(rules, fmt)
    for r in rows:
        r["deck"] = who.name(r) or "Other"
    seen = Counter(n for r in rows for n in {**r["main"], **r["side"]})
    # The card table also covers cards an imported list may hold: everything legal in the format
    legal = set()
    cards = pick_cards(folder, lambda n: True, fmt)
    legal = {n for n, c in cards.items() if c["legalities"][fmt] == "legal"}
    lost = {n: k for n, k in seen.items() if n not in cards}
    print("not in the card data:", dict(Counter(lost).most_common(20)))
    print("no longer legal:", [(n, k) for n, k in seen.most_common() if n in cards and n not in legal][:20])
    # Numbers from 32768 on mean the sideboard, so the least played cards nobody registered are left out
    spare = sorted(legal - set(seen), key=lambda n: (cards[n].get("edhrec_rank") or 1e9, n))[:KEEP - len(seen)]
    keep = set(seen) | set(spare)
    cards = {n: c for n, c in cards.items() if n in keep}
    cfg = json.loads((VIZ / "packages_60.json").read_text())
    have = tags_of(folder, cards)
    names = sorted(cards, key=lambda n: (-seen[n], n))
    assert len(names) < SIDE
    number = {n: i for i, n in enumerate(names)}
    table = [row_of(n, cards[n], have[n], packages(cards[n], have[n], cfg)) for n in names]
    (out_ / "lists").mkdir(parents=True, exist_ok=True)
    dump(out_ / "combos.json.gz", combos_of(folder, number, sum(1 for n in names if seen[n])))

    slug = lambda n: re.sub(r"[^a-z0-9]+", "-", n.lower().replace("'", "")).strip("-")
    groups = defaultdict(list)
    for r in sorted(rows, key=lambda r: (r["date"], -r["place"]), reverse=True):
        groups[r["deck"]].append(r)
    ids = lambda r: sorted({number[n] for n in r["main"] if n in number}) + sorted({number[n] + SIDE for n in r["side"] if n in number})
    pack = lambda rs: b"".join(struct.pack(f"<H{len(i)}H", len(i), *i) for i in map(ids, rs))
    index, decks = {}, []
    for f in (out_ / "lists").glob("*.bin"):
        f.unlink()
    for name, rs in sorted(groups.items(), key=lambda g: (-len(g[1]), g[0])):
        if len(rs) < MIN_LISTS or name == "Other":
            continue
        use = rs[:PER_DECK]
        q = Counter(n for r in rs for n in r["main"])
        core = [number[n] for n, k in q.most_common(40) if n in number and "Basic" not in cards[n]["type_line"]]
        index[slug(name)] = [[name], len(use), use[-1]["date"], use[0]["date"], [[i, round(q[names[i]] / len(rs), 2)] for i in core]]
        (out_ / "lists" / (slug(name) + ".bin")).write_bytes(pack(use))
        w, l = (sum(r["record"][k] for r in rs) for k in (0, 1))
        entry = {"slug": f"{fmt}-{slug(name)}", "lists": slug(name), "name": name, "colors": Counter(map(who.colors, rs)).most_common(1)[0][0] or "C", "entries": len(rs), "share": round(len(rs) / len(rows), 4), "wins": w, "losses": l}
        if len(decks) < DECKS:
            # a real list: of the best finishes, the one closest to the rest
            top = [r for r in rs if r["place"] <= 8]
            cand = [r for r in sorted(top if len(top) >= 6 else rs, key=lambda r: (r["place"], -r["field"])) if all(n in number for n in {**r["main"], **r["side"]}) and sum(r["side"].values()) <= 15][:30]
            same = lambda a, b: sum((a["main"] & b["main"]).values())
            best = max(cand, key=lambda r: sum(same(r, o) for o in cand if o is not r))
            entry.update({"event": best["event"], "url": best["url"], "date": best["date"], "place": best["place"], "field": best["field"], "from": len(cand),
                          "shared": round(sum(same(best, o) for o in cand if o is not best) / (len(cand) - 1)), "main": dict(sorted(best["main"].items())), "side": dict(sorted(best["side"].items()))})
            decks.append(entry)
            print(f"{name:28} {len(rs):5} {entry['share']:.1%} {w / max(1, w + l):.1%} {entry['place']} of {entry['field']} {entry['date']}, shares {entry['shared']}")
    step = max(1, len(rows) / SHARED)
    every = [rows[int(i * step)] for i in range(int(len(rows) / step))]
    (out_ / "lists/_all.bin").write_bytes(pack(every))
    index["_all"] = [[], len(every), min(r["date"] for r in rows), max(r["date"] for r in rows)]
    dump(out_ / "cards.json.gz", {"format": fmt, "lists": dict(sorted(index.items())), "alias": {k: number[v] for k, v in ALIAS.items() if v in number}, "cards": table})
    out = {**FORMATS[fmt], "from": index["_all"][2], "to": index["_all"][3], "events": events, "lists": len(rows), "average": round(sum(r["record"][0] for r in rows) / max(1, sum(sum(r["record"]) for r in rows)), 4), "unnamed": len(groups["Other"]), "decks": decks}
    (VIZ / f"data/{fmt}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(events, "events,", len(rows), "lists,", len(table), "cards,", len(groups["Other"]), "unnamed,", len(index) - 1, "list files")
    # Ability scores: a point is a match won
    lists = [{"deck": "" if r["deck"] == "Other" else slug(r["deck"]), "main": r["main"], "heads": [], "points": r["record"][0], "games": sum(r["record"]), "date": r["date"], "who": r["who"]} for r in rows]
    check(lists, RULES["sixty"]["enough"])
    dump(out_ / "scores.json.gz", abilities(lists, {n: w for n, t in zip(names, table) if any(w := worth60(t, cards[n], have[n]))}, RULES["sixty"]))
    # Each card in the whole format, main deck and sideboard ("SB ") apart
    for r in rows:
        r["pool"] = set(r["main"]) | {"SB " + n for n in r["side"]}
    dump(out_ / "stats.json.gz", {"lists": len(rows), "average": out["average"], "cards": dict(sorted(card_results(rows).items()))})
    pairs_hold(rows, {n for n in seen if "Basic" in cards.get(n, {}).get("type_line", "")})
    if "--show" in sys.argv:
        pk = defaultdict(list)
        for n, t in zip(names[:220], table):
            pk[(t[3] or "-").split(" ")[0]].append(n)
        for p, l in pk.items():
            print(p, len(l), "; ".join(l))


if __name__ == "__main__":
    main()
