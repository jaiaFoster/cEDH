"""Build the shared card data every deck uses. Standard library only; about a minute, needs network once.

    python3 viz/build_cards.py [folder for the bulk downloads]

Reads  data/tournament_snapshots/topdeck, Scryfall bulk files (cards, oracle tags) and the Commander
       Spellbook bulk file.
Writes viz/dist/cloud/data/cards.json.gz   cards seen in at least two tournament lists, most played first
       viz/dist/cloud/data/combos.json.gz  combos made only of those cards
       viz/dist/cloud/data/lists/*.bin   recent lists per commander, as card numbers, no players or events
       viz/data/reps.json                one real list for each deck in meta.json
"""
import gzip
import json
import re
import struct
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

VIZ = Path(__file__).resolve().parent
SNAP = VIZ.parent / "data/tournament_snapshots/topdeck"
OUT = VIZ / "dist/cloud/data"
CUTOFF = "2026-12-21"   # the feed has misdated future events
PER_COMMANDER, MIN_LISTS, SHARED = 400, 40, 1200
EVENTS = json.loads((SNAP / "manifest.json").read_text())["events"]


def front(n):
    return n.split(" // ")[0]


def read_event(tid):
    e = EVENTS[tid]
    norm = json.loads((SNAP / e["normalized_event"]).read_text())
    if norm["start_date_utc"][:10] > CUTOFF or norm["field_size"] < 16:
        return []
    raw = {r.get("id"): r for r in json.loads(gzip.decompress((SNAP / e["raw_snapshot"]).read_bytes()))["standings"]}
    out = []
    for s in norm["entries"]:
        r = raw.get(s["player_id"])
        if not r or not isinstance(r.get("deckObj"), dict) or not s["commanders"]:
            continue
        main = {front(k): v.get("count", 1) for k, v in (r["deckObj"].get("Mainboard") or {}).items()}
        if 95 <= sum(main.values()) <= 99:
            out.append({"tid": tid, "pid": s["player_id"], "event": norm["name"], "date": norm["start_date_utc"][:10],
                        "field": norm["field_size"], "place": s["standing"],
                        "cmd": tuple(sorted(front(c) for c in s["commanders"])), "main": main})
    return out


def bulk(folder):
    head = ["curl", "-sSf", "-A", "deck-shape/1.0", "-H", "Accept: application/json"]
    index = {b["type"]: b for b in json.loads(subprocess.run(head + ["https://api.scryfall.com/bulk-data"], capture_output=True, check=True).stdout)["data"]}
    want = {"oracle_cards.gz": index["oracle_cards"]["jsonl_download_uri"], "oracle_tags.gz": index["oracle_tags"]["jsonl_download_uri"],
            "variants.json.gz": "https://json.commanderspellbook.com/variants.json.gz"}
    for f in [subprocess.Popen(head + ["-o", str(folder / n), u]) for n, u in want.items() if not (folder / n).exists()]:
        assert f.wait() == 0
    return index["oracle_tags"]["updated_at"][:10]


# "Search your library", said to the player who casts it. Path to Exile and Opposition Agent only name another player's search.
MINE = re.compile(r"(^|[\n.,:—•] ?|you may |then |and |you )search (?!their|his or her)", re.I | re.M)


def packages(c, have, cfg):
    """Same rules as build_layout.label_cards, less the parts that depend on one deck's combos."""
    first = c["type_line"].split(" // ")[0]
    why = {pk for pk, rules in cfg["tags"].items() if any(all(t in have for t in r.split("+")) for r in rules)}
    if "Land" in first:
        why -= {"tutor", "fast"}
    if "Land" in c["type_line"]:
        why.add("land")
    rules = re.sub(r"\([^)]*\)", "", "\n".join(f.get("oracle_text", "") for f in c.get("card_faces") or [c]))
    if {"tutor", "answer"} <= why and not MINE.search(rules):
        why.discard("tutor")  # it stops other players, it finds nothing for its own
    if "manaeng" in why:
        why.discard("fast")
    if not why:
        why = {pk for pk, slugs in cfg["fallback"].items() if have & set(slugs)}
    out = [x for x in cfg["order"] if x in why]
    if "land" in out and "Land" not in first:
        out = [x for x in out if x != "land"] + ["land"]
    return out


NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}


def finds(name, kind, mv, text):
    """What a tutor can get, read off its rules text: [the card's own words, test]. None if it is not a tutor for this map.
    test: 1 = any card, else a list of alternatives, each {t: type words that must all fit, lo/hi: mana value, cost, col, pow, tou, mana}."""
    out = []
    for m in re.finditer(r"(?:^|[^.\n]*?)\bsearch your library(?: and/or graveyard| and graveyard)? for ([^.\n]*?card[^.\n]*)", text, re.I):
        want = re.split(r",? (?:and )?(?:reveal|put|exile|then shuffle|shuffle)\b|, where |\bthat each have mana value X", m[1])[0].strip(" ,")
        if "basic land" in want or ("Land" in kind.split(" // ")[0] and re.search(r"\bland\b|Plains|Island|Swamp|Mountain|Forest", want)):
            continue
        body = re.sub(r"^(?:up to \w+|any number of|an?|two|three|four|five) ", "", want)
        body = re.sub(r"^that many ", "", re.sub(r"\bcards? (and/or|or) an? ", r"\1 ", body))
        head = re.split(r" cards?\b", body)[0] if not re.match(r"cards?\b", body) else ""
        rule = {}
        if x := re.search(r"mana value (\d+)( or less)?", want):
            rule["hi"] = int(x[1])
            if not x[2]:
                rule["lo"] = int(x[1])
        if "same mana value as this card" in want:
            rule["hi"] = rule["lo"] = mv
        if "mana cost {0} or {1}" in want:
            rule["cost"] = 1  # exactly {0} or {1}, so not {W}
        if x := re.search(r"power (\d+) or less", want):
            rule["pow"] = int(x[1])
        if x := re.search(r"toughness (\d+) or less", want):
            rule["tou"] = int(x[1])
        if "with a mana ability" in want:
            rule["mana"] = 1
        for w, k in (("white", "W"), ("blue", "U"), ("black", "B"), ("red", "R"), ("green", "G")):
            if re.search(rf"\b{w}\b", head):
                rule["col"], head = k, re.sub(rf"\b{w}\b", "", head)
        shared, alts = [], []
        for w in re.findall(r"non-?[\w]+|legendary", head, re.I):
            head = head.replace(w, "")
            shared.append(w.lower().replace("non-", "!").replace("non", "!"))
        for part in re.split(r",? and/or |,? or |, | and ", head):
            words = part.split()
            alts.append({**rule, "t": shared + [w.lower() for w in words if w.lower() not in ("a", "an", "any")]})
        alts = [{k: v for k, v in a.items() if v or k in ("hi", "lo", "pow", "tou")} for a in alts]
        out.append([want, 1 if any(not a for a in alts) else alts])
    if not out:
        return None
    best = next((o for o in out if o[1] == 1), None)
    return best or [out[0][0], [a for o in out for a in o[1]]]


def pick_cards(folder, wanted, fmt):
    """One printing per wanted name: {front name: Scryfall card}, a printing legal in the format first."""
    cards = {}
    for line in gzip.open(folder / "oracle_cards.gz"):
        c = json.loads(line)
        if c["layout"] in ("token", "double_faced_token", "art_series", "emblem") or c["set_type"] == "memorabilia":
            continue
        n = front(c["name"])
        if wanted(n) and (n not in cards or c["legalities"][fmt] == "legal"):
            cards[n] = c
    return cards


def tags_of(folder, cards):
    """Every Scryfall Tagger tag of each card, parents included."""
    tags = {}
    for line in gzip.open(folder / "oracle_tags.gz"):
        t = json.loads(line)
        tags[t["id"]] = t

    def up(tid, acc):
        if tid in tags and tid not in acc:
            acc.add(tid)
            for p in tags[tid]["parent_ids"]:
                up(p, acc)
        return acc
    by_oracle = {c["oracle_id"]: n for n, c in cards.items()}
    have = defaultdict(set)
    for tid, t in tags.items():
        slugs = None
        for g in t["taggings"]:
            if g["oracle_id"] in by_oracle:
                slugs = slugs or {tags[x]["slug"] for x in up(tid, set())}
                have[by_oracle[g["oracle_id"]]] |= slugs
    return have


def row_of(n, c, have, packs):
    """One line of the card table: name, cost, type, packages, picture, then whatever else is worth knowing."""
    faces = c.get("card_faces", [{}])
    text = c.get("oracle_text") or " // ".join(f.get("oracle_text", "") for f in faces)
    kind = c["type_line"]
    two = "image_uris" not in c
    extra = {}
    made = "".join(x for x in "WUBRGC" if x in c.get("produced_mana", []))
    if made:
        extra["m"] = made
    if "Land" in kind and re.search(r"enters tapped\.", text) and "you may pay" not in text:
        extra["t"] = 1
    if "mana-dork" in have:
        extra["d"] = 1
    if "mana-rock" in have:
        extra["r"] = 1
    cmd = "Legendary" in kind.split(" // ")[0] and re.search(r"Creature|Vehicle|Spacecraft|Background", kind.split(" // ")[0]) or "can be your commander" in text
    if cmd:
        extra["c"] = "".join(c["color_identity"]) or "C"
    if c["color_identity"]:
        extra["i"] = "".join(x for x in "WUBRG" if x in c["color_identity"])
    get = finds(n, kind, int(c.get("cmc") or 0), text)
    if get:
        extra["f"] = get
    if "Creature" in kind.split(" // ")[0]:
        f0 = c if "power" in c else faces[0]
        extra["p"] = f0.get("power", "") + "/" + f0.get("toughness", "")
    # number of lists is implied by order; the image address is built from the id
    return [c["name"], c.get("mana_cost") or faces[0].get("mana_cost", ""), kind, " ".join(packs), c["id"] + ("+" if two else "")] + ([extra] if extra else [])


def combos_of(folder, number, common):
    """Commander Spellbook combos of two or three cards that are all in the table and not too rare."""
    combos = []
    for v in json.load(gzip.open(folder / "variants.json.gz"))["variants"]:
        ids = [number.get(front(u["card"]["name"])) for u in v["uses"]]
        if v["status"] != "OK" or v["requires"] or None in ids or not 2 <= len(ids) <= 3 or max(ids) >= common or any(u["quantity"] > 1 for u in v["uses"]):
            continue
        made = [p["feature"]["name"] for p in v["produces"]]
        # must-be-commander cards are stored as negative numbers less one
        combos.append([v["id"], [-i - 1 if u["mustBeCommander"] else i for i, u in zip(ids, v["uses"])],
                       ["Win the game"] if "Win the game" in made else made[:2], v.get("popularity") or 0])
    results = sorted({r for c in combos for r in c[2]})
    combos.sort(key=lambda c: -c[3])
    return {"results": results, "combos": [[c[0], c[1], [results.index(r) for r in c[2]]] for c in combos]}


def dump(p, x):
    p.write_bytes(gzip.compress(json.dumps(x, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))


def main():
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp())
    tags_date = bulk(folder)
    cfg = json.loads((VIZ / "packages.json").read_text())
    with ProcessPoolExecutor() as pool:
        rows = [r for chunk in pool.map(read_event, sorted(EVENTS), chunksize=40) for r in chunk]
    seen = Counter(n for r in rows for n in r["main"]) + Counter(n for r in rows for n in r["cmd"])
    cards = pick_cards(folder, lambda n: seen[n] >= 2, "commander")
    have = tags_of(folder, cards)
    names = sorted(cards, key=lambda n: (-seen[n], n))
    number = {n: i for i, n in enumerate(names)}
    table = [row_of(n, cards[n], have[n], packages(cards[n], have[n], cfg)) for n in names]
    (OUT / "lists").mkdir(parents=True, exist_ok=True)
    combos = combos_of(folder, number, sum(1 for n in names if seen[n] >= 5))
    dump(OUT / "combos.json.gz", combos)

    groups = defaultdict(list)
    for r in sorted(rows, key=lambda r: (r["date"], r["tid"], r["place"]), reverse=True):
        groups[r["cmd"]].append(r)
    pack = lambda rs: b"".join(struct.pack(f"<H{len(ids)}H", len(ids), *ids) for ids in (sorted(number[n] for n in r["main"] if n in number) for r in rs))
    slug = lambda cmd: re.sub(r"[^a-z0-9]+", "-", " ".join(cmd).lower().replace("'", "")).strip("-")
    index = {}
    for f in (OUT / "lists").glob("*.bin"):
        f.unlink()
    for cmd, rs in groups.items():
        uniq = list({(r["pid"], frozenset(r["main"])): r for r in reversed(rs)}.values())[::-1]  # newest first, repeats of one list count once
        if len(uniq) >= MIN_LISTS:
            use = uniq[:PER_COMMANDER]
            index[slug(cmd)] = [list(cmd), len(use), use[-1]["date"], use[0]["date"]]
            (OUT / "lists" / (slug(cmd) + ".bin")).write_bytes(pack(use))
        groups[cmd] = uniq
    # For commanders with too few lists of their own: an even slice of the whole field
    every = [r for rs in groups.values() for r in rs]
    every.sort(key=lambda r: (r["tid"], r["pid"]))
    step = len(every) / SHARED
    (OUT / "lists/_all.bin").write_bytes(pack([every[int(i * step)] for i in range(SHARED)]))
    index["_all"] = [[], SHARED, min(r["date"] for r in every), max(r["date"] for r in every)]
    dump(OUT / "cards.json.gz", {"tags": tags_date, "lists": dict(sorted(index.items())), "cards": table})

    meta = json.loads((VIZ / "data/meta.json").read_text())
    find = {(r["tid"], r["pid"]): r for r in rows}
    reps = []
    for m in meta["commanders"]:
        cand = [find[tuple(t)] for t in m["top"] if tuple(t) in find]
        cand = [r for r in cand if sum(r["main"].values()) >= 98 and all(n in number for n in r["main"])]
        assert len(cand) >= 3, (m["name"], len(m["top"]), len(cand))
        # the real list that shares the most cards with the other top finishers
        best = max(cand, key=lambda r: sum(len(r["main"].keys() & o["main"].keys()) for o in cand if o is not r))
        shared = sum(len(best["main"].keys() & o["main"].keys()) for o in cand if o is not best) / (len(cand) - 1)
        reps.append({"slug": m["slug"], "nick": m["nick"], "name": m["name"], "colors": m["colors"], "entries": m["entries"], "share": m["share"],
                     "ppg": m["ppg"], "commanders": list(best["cmd"]), "lists": slug(best["cmd"]), "tid": best["tid"], "event": best["event"],
                     "date": best["date"], "place": best["place"], "field": best["field"], "from": len(cand), "shared": round(shared), "main": dict(sorted(best["main"].items()))})
        print(m["nick"], "|", m["name"], "| candidates", len(cand), "of", len(m["top"]), "| shares", round(shared), "|", best["event"][:40], best["place"], "/", best["field"])
    (VIZ / "data/reps.json").write_text(json.dumps({"retrieved": meta["retrieved"], "decks": reps}, indent=1, ensure_ascii=False) + "\n")
    print(len(rows), "lists,", len(table), "cards,", len(combos["combos"]), "combos,", len(index), "list files")


if __name__ == "__main__":
    main()
