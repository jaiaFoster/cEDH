"""Snapshot cedhstats.org's card tables for the decks in data/meta.json into data/card_stats.json. Standard library only.

    python3 viz/fetch_stats.py        # one page per deck, about a minute

robots.txt allows /commanders and asks for 2 seconds between requests. Each page covers six months of lists from events with
16 or more players. It lists cards in at least 10% of a deck's lists, plus its "spice" picks, which can be rarer.
"""
import html
import json
import re
from datetime import date

from fetch_meta import VIZ, get, text

GROUPS = {"Locked core": "locked", "Core shell": "core", "Shell edge": "edge", "Signature": "signature", "Spice": "spice", "Flex": "flex", "Deep cut": "deep"}
EVERY = "&".join(f"group_filter={g}" for g in ("locked_core", "core", "shell_edge", "signature", "spice", "flex", "deep_cut")) + "&show_lands=1"
front = lambda n: html.unescape(n).split(" // ")[0]
num = lambda s: float(s) if s not in ("", None, "-9999", "-9999.0") else None  # -9999 is how the page sorts a missing number


def read(page):
    lists = int(re.search(r"([\d,]+)\s*parsed decklists", text(page))[1].replace(",", ""))
    cards = {}
    # the spice boxes first: the table replaces any card that is in both
    start = page.index("Hot leads") if "Hot leads" in page else len(page)
    for chunk in re.split(r'data-card-name="', page[start:page.index("Searchable Card Table")] if start < len(page) else "")[1:]:
        t = text('"' + chunk).replace("−", "-")
        m = re.search(r"([+-][\d.]+) PPG ([\d.]+)% ([\d.]+)x lift (?:90% ([+-][\d.]+) to ([+-][\d.]+))?", t)
        if m:
            cards[front(chunk.split('"')[0])] = [float(m[2]), float(m[3]), "spice", float(m[1]), num(m[4]), num(m[5])]
    for row in re.findall(r"<tr[^>]*>(?:(?!</tr>).)*?data-card-name=.*?</tr>", page[page.index("Searchable Card Table"):], re.S):
        name = front(re.search(r'data-card-name="([^"]+)"', row)[1])
        td = re.findall(r"<td([^>]*)>(.*?)</td>", row, re.S)
        v = [re.search(r'data-v="([^"]*)"', a) for a, _ in td]
        v = [x[1] if x else None for x in v]
        group = re.sub(r"[^A-Za-z ]", "", text(td[5][1])).strip()
        cards[name] = [float(v[6]), num(v[4]), GROUPS[group], num(v[1]), num(v[2]), num(v[3])]
    return lists, cards


def main():
    decks = {}
    for d in json.loads((VIZ / "data/meta.json").read_text())["commanders"]:
        lists, cards = read(get(f"/commanders/{d['slug']}/cards?{EVERY}"))
        assert len(cards) > 80 and all(c[3] is None or c[4] is None or c[4] <= c[3] <= c[5] for c in cards.values()), d["slug"]
        decks[d["slug"]] = {"lists": lists, "cards": dict(sorted(cards.items()))}
        print(d["slug"], lists, "lists", len(cards), "cards", sum(c[3] is not None for c in cards.values()), "with PPG")
    lines = ",\n".join(f'  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}' for k, v in decks.items())
    (VIZ / "data/card_stats.json").write_text('{"source": "https://cedhstats.org", "retrieved": "%s", "card": ["inclusion %%", "lift", "group", "PPG delta", "90%% low", "90%% high"], "decks": {\n%s\n}}\n' % (date.today(), lines), encoding="utf-8")


if __name__ == "__main__":
    main()
