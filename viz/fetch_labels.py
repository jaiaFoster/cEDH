"""VIZ-001: snapshot public card labels for the stored deck into viz/data/label_sources.json.

    python3 viz/fetch_labels.py     # needs network; standard library only

Sources: Scryfall Tagger oracle tags (daily bulk file) and Commander Spellbook (combos the deck
fully contains). Only public card names and ids are sent. Does not contact Moxfield.
"""
import gzip
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DECK = ROOT / "data/deck_sources/moxfield/tymna-thrasios/current.json"
HEAD = {"User-Agent": "deck-shape/1.0", "Accept": "application/json", "Content-Type": "application/json"}


def get(url, body=None):
    req = urllib.request.Request(url, json.dumps(body).encode() if body else None, HEAD)
    return urllib.request.urlopen(req, timeout=60).read()


def main():
    deck = json.loads(DECK.read_text(encoding="utf-8"))
    ids = [c["scryfall_id"] for c in deck["cards"]]
    found = []
    for i in range(0, len(ids), 75):
        found += json.loads(get("https://api.scryfall.com/cards/collection",
                                {"identifiers": [{"id": x} for x in ids[i:i + 75]]}))["data"]
    oracle = {c["id"]: c["oracle_id"] for c in found}
    name = {oracle[c["scryfall_id"]]: c["name"] for c in deck["cards"]}

    bulk = next(b for b in json.loads(get("https://api.scryfall.com/bulk-data"))["data"]
                if b["type"] == "oracle_tags")
    tags = {}
    for line in gzip.decompress(get(bulk["jsonl_download_uri"])).splitlines():
        t = json.loads(line)
        tags[t["id"]] = t

    def with_parents(tid, seen):
        if tid in tags and tid not in seen:
            seen.add(tid)
            for p in tags[tid]["parent_ids"]:
                with_parents(p, seen)
        return seen
    cards = {n: {"tags": set(), "parents": set()} for n in name.values()}
    for tid, t in tags.items():
        for g in t["taggings"]:
            if g["oracle_id"] in name:
                c = cards[name[g["oracle_id"]]]
                c["tags"].add(t["slug"])
                c["parents"] |= {tags[x]["slug"] for x in with_parents(tid, set())}

    side = lambda cs: [{"card": c["name"], "quantity": 1} for c in cs]
    combos, offset = {}, 0
    while True:
        r = json.loads(get(f"https://backend.commanderspellbook.com/find-my-combos?limit=100&offset={offset}",
                           {"commanders": side(deck["commanders"]), "main": side(deck["cards"])}))
        for v in r["results"]["included"]:
            combos[v["id"]] = {"id": v["id"], "cards": [u["card"]["name"] for u in v["uses"]],
                               "result": [p["feature"]["name"] for p in v["produces"]]}
        if not r.get("next"):
            break
        offset += 100
        if offset > 5000:
            raise SystemExit("too many combo pages")
    out = {"deck_content_hash": deck["content_hash"],
           "scryfall_tags_updated": bulk["updated_at"],
           "combos": sorted(combos.values(), key=lambda c: c["id"]),
           "cards": {n: {"tags": sorted(c["tags"]), "parents": sorted(c["parents"] - c["tags"])}
                     for n, c in sorted(cards.items())}}
    (ROOT / "viz/data/label_sources.json").write_text(
        json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(len(cards), "cards,", len(combos), "combos")


if __name__ == "__main__":
    main()
