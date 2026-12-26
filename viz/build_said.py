"""Pairs of cards that several primer authors explain together. Standard library only.

    python3 viz/build_said.py <folder>     # half a minute, no network

<folder> holds what was read from Moxfield, one request a second: found.json, {commander slug: [[deck id, public id, name], ...]}, and c/, one
file per answer, named by the sha1 of its address, holding [status, body]. Primers belong to their authors, so none of that is in this repo.

Writes viz/dist/cloud/data/said.json.gz: {commander slug: {by: {author: public id}, names: [...], pairs: [[card, card, [authors]]],
cards: [[card, [authors]]]}}. `cards` are the ones an author writes a sentence about and also plays in that deck. A pair counts
once per author, when one sentence of at least eight words names both and at most one more card. Longer runs of names are lists, not reasons.
It holds no text from any primer, only which cards go together and who says so.
"""
import gzip
import hashlib
import json
import re
import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

from build_cards import OUT, dump, front

LEAST = 2  # authors


def clean(t):
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", t)
    t = re.sub(r"\[\[!?([^\]|]+)[^\]]*\]\]", r"[\1]", t)
    return re.sub(r"<[^>]+>|\{\{|\}\}", "", re.sub(r"\[([^\]]+)\]\(https?[^)]*\)", r"[\1]", t))


def finder(name, heads):
    """People drop what follows the comma of a legend. A one-word name that opens a sentence may be a plain word (Sacrifice, Silence), unless it is a card link."""
    short = name.split(",")[0]
    word = short if len(short) > 8 or name in heads else name
    plain = re.compile(r"(?<![\w'])" + re.escape(word) + r"(?![\w'])(?! (?:of|the) [A-Z])")
    return word, lambda s: any(" " in word or m.start() > 3 or s[max(0, m.start() - 1)] == "[" for m in plain.finditer(s))


def main():
    folder = Path(sys.argv[1])

    def read(path):
        f = folder / "c" / hashlib.sha1(path.encode()).hexdigest()
        if not f.exists():
            return None
        status, body = json.loads(f.read_text())
        return json.loads(body) if status == 200 else None

    known = {front(c[0]) for c in json.loads(gzip.decompress((OUT / "cards.json.gz").read_bytes()))["cards"]}
    out = {}
    for slug, found in json.loads((folder / "found.json").read_text()).items():
        texts, pool, heads, page = [], set(), set(), {}
        for one, public, _ in found:
            text, deck = clean((read(f"/v1/decks/{one}/primer") or {}).get("content") or ""), read(f"/v3/decks/all/{public}")
            if len(text) < 1500 or not deck:
                continue
            cards = {b: {front(x["card"]["name"]) for x in deck["boards"].get(b, {}).get("cards", {}).values()} for b in ("commanders", "mainboard")}
            who = deck["createdByUser"]["userName"]
            page.setdefault(who, public)
            texts.append((who, text, cards["mainboard"]))
            heads |= cards["commanders"]
            pool |= (cards["commanders"] | cards["mainboard"]) & known
        find = {n: finder(n, heads) for n in pool if len(n) > 3}
        said = defaultdict(set)
        alone = defaultdict(set)
        for who, text, plays in texts:
            for s in re.split(r"(?<=[.!?])\s+|\n", text):
                if len(s.split()) < 8:
                    continue
                names = [n for n, (word, has) in find.items() if word in s and has(s)]
                if len(names) <= 3:
                    for n in set(names) & plays:
                        alone[n].add(who)
                if 2 <= len(names) <= 3 and len({find[n][0] for n in names}) == len(names):
                    for pair in combinations(sorted(names), 2):
                        if not set(pair) <= heads:
                            said[pair].add(who)
        good = sorted(((p, sorted(w)) for p, w in said.items() if len(w) >= LEAST), key=lambda x: (-len(x[1]), x[0]))
        single = sorted(((n, sorted(w)) for n, w in alone.items() if len(w) >= LEAST), key=lambda x: (-len(x[1]), x[0]))
        names, by = sorted({n for p, _ in good for n in p} | {n for n, _ in single}), sorted({w for _, l in good + single for w in l})
        out[slug] = {"primers": len(texts), "by": {w: page[w] for w in by}, "names": names, "pairs": [[names.index(a), names.index(b), [by.index(w) for w in l]] for (a, b), l in good],
                     "cards": [[names.index(n), [by.index(w) for w in l]] for n, l in single]}
        print(slug[:40], len(texts), "primers,", len(single), "cards,", len(good), "pairs,", sum(len(l) > 2 for _, l in good), "by three or more:", "; ".join(f"{a} + {b} {len(l)}" for (a, b), l in good[:5]))
    dump(OUT / "said.json.gz", out)


if __name__ == "__main__":
    main()
