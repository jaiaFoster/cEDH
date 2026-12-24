"""VIZ-001: what sits across the table. Standard library only.

    python3 viz/build_pods.py     # needs dist/cloud/data/cards.json.gz, then run build_page.py

Writes data/pods.json from the stored TopDeck.gg events with 16 or more players: how often each commander
turns up, what an average list of theirs holds, and how each seat does in four-player games. Totals only,
no players. TopDeck lists a table's players in seat order (checked against rounds with written-down seats).
"""
import gzip
import json
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

from build_cards import CUTOFF, EVENTS, SNAP, VIZ, front, read_event

TOP, MIN_LISTS, OFTEN = 40, 60, .2
# Cards that make some opening hands worse, and what they hit. Read by podText() in src/index.html.
HATE = {"Orcish Bowmasters": "draw", "Notion Thief": "draw", "Narset, Parter of Veils": "draw",
        "Null Rod": "rock", "Collector Ouphe": "rock", "Stony Silence": "rock", "Kataki, War's Wage": "rock",
        "Opposition Agent": "tutor", "Aven Mindcensor": "tutor", "Grafdigger's Cage": "body", "Containment Priest": "body",
        "Cursed Totem": "dork", "Drannith Magistrate": "zone", "Blood Moon": "land", "Magus of the Moon": "land", "Back to Basics": "land"}


def games(tid):
    e = EVENTS[tid]
    norm = json.loads((SNAP / e["normalized_event"]).read_text())
    if norm["start_date_utc"][:10] > CUTOFF or norm["field_size"] < 16:
        return []
    raw = json.loads(gzip.decompress((SNAP / e["raw_snapshot"]).read_bytes()))
    cmd = {s["player_id"]: tuple(sorted(front(c) for c in s["commanders"])) for s in norm["entries"] if s["commanders"]}
    out = []
    for r in raw.get("rounds") or []:
        for t in r["tables"]:
            ids = [p.get("id") for p in t.get("players") or []]
            won = t.get("winner_id")
            if len(ids) == 4 and t.get("status") == "Completed" and (won in ids or t.get("winner") == "Draw"):
                out.append((norm["start_date_utc"][:10], [cmd.get(i) for i in ids], ids.index(won) if won in ids else None))
    return out


def main():
    table = json.loads(gzip.decompress((VIZ / "dist/cloud/data/cards.json.gz").read_bytes()))["cards"]
    job = {c[0].split(" // ")[0]: (c[3].split(" ") + [""])[0] for c in table}
    color = {c[0].split(" // ")[0]: (c[5].get("c") if len(c) > 5 else None) or "".join(k for k in "WUBRG" if k in c[1]) for c in table}
    assert not [h for h in HATE if h not in job]
    with ProcessPoolExecutor() as pool:
        played = [g for ev in pool.map(games, EVENTS, chunksize=40) for g in ev]
        lists = defaultdict(list)
        for ev in pool.map(read_event, EVENTS, chunksize=40):
            for d in ev:
                lists[d["cmd"]].append(d["main"])
    count = Counter(c for _, seats, _ in played for c in seats if c)
    seats = lambda who: [[sum(1 for _, s, _ in played if who(s[k])), sum(1 for _, s, w in played if who(s[k]) and w == k)] for k in range(4)]
    mean = lambda ls, p: round(sum(sum(q for n, q in m.items() if job.get(n) == p) for m in ls) / len(ls), 1)
    decks = []
    for cmd, n in count.most_common():
        if len(decks) == TOP:
            break
        ls = lists.get(cmd, [])
        if len(ls) < MIN_LISTS or any(c not in color for c in cmd):
            continue
        hate = {h: round(sum(h in m for m in ls) / len(ls), 2) for h in HATE}
        decks.append({"cmd": list(cmd), "colors": "".join(k for k in "WUBRG" if any(k in color[c] for c in cmd)), "n": n, "seats": seats(lambda c: c == cmd),
                      "lists": len(ls), "fast": mean(ls, "fast"), "answer": mean(ls, "answer"), "hate": {h: v for h, v in hate.items() if v >= OFTEN}})
    every = [m for ls in lists.values() for m in ls]
    out = {"games": len(played), "from": min(g[0] for g in played), "to": max(g[0] for g in played), "draws": sum(g[2] is None for g in played),
           "covers": round(sum(d["n"] for d in decks) / sum(count.values()), 3), "seats": seats(lambda c: True), "fast": mean(every, "fast"), "answer": mean(every, "answer"), "hits": HATE, "decks": decks}
    (VIZ / "data/pods.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print({k: v for k, v in out.items() if k not in ("decks", "hits")})
    for d in decks:
        print(d["cmd"], d["n"], d["lists"], d["fast"], d["answer"], d["hate"])


if __name__ == "__main__":
    main()
