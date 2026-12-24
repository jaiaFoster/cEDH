"""Snapshot the cEDH metagame from cedhstats.org into viz/data/meta.json. Standard library only.

    python3 viz/fetch_meta.py [how_many]     # default 16 commanders, about 45 seconds

cedhstats.org's robots.txt allows /commanders and /decklists and asks for 2 seconds between requests.
This makes one request for the ranking and one per commander. Its rows link TopDeck.gg event and
player ids, which match data/tournament_snapshots/topdeck, so no decklists are downloaded.
"""
import html
import json
import re
import sys
import time
import urllib.request
from datetime import date
from pathlib import Path

VIZ = Path(__file__).resolve().parent
BASE = "https://cedhstats.org"
PERIOD, MIN_PLAYERS = "6m", 16


def get(path):
    time.sleep(2.1)
    req = urllib.request.Request(BASE + path, headers={"User-Agent": "deck-shape/1.0"})
    return urllib.request.urlopen(req, timeout=60).read().decode()


def text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def rows(page):
    return [re.findall(r"<td.*?</td>", r, re.S) for r in re.findall(r"<tr class=\"hover.*?</tr>", page, re.S)]


def main():
    want = int(sys.argv[1]) if len(sys.argv) > 1 else 16
    # Ranked by entries: the decks you are most likely to sit across from.
    page = get(f"/commanders?sort=entries&min_entries=100&min_players={MIN_PLAYERS}&period={PERIOD}")
    out = []
    for td in rows(page):
        m = re.search(r'href="/commanders/([^"]+)"[^>]*title="([^"]+)"', td[1])
        out.append({"slug": m[1], "name": html.unescape(m[2]), "colors": "".join(re.findall(r"mana-pip mana-([WUBRG])", td[1])),
                    "entries": int(text(td[2]).replace(",", "")), "share": text(td[4]), "ppg": float(text(td[5]))})
    out.sort(key=lambda c: -c["entries"])
    out = out[:want]
    assert len(out) == want, "ranking page changed shape"
    for c in out:
        page = get(f"/commanders/{c['slug']}?min_players={MIN_PLAYERS}&period={PERIOD}")
        nick = re.search(r"<title>\s*([^<(]+?) \([^)]*\)[:<]", page)
        c["nick"] = html.unescape(nick[1]) if nick else None
        c["top"] = [list(x) for x in dict.fromkeys(re.findall(r"topdeck\.gg/deck/([^/\"]+)/([^/\"]+)\"", page))]
        assert c["top"], c["slug"]
        print(c["nick"], "|", c["name"], c["entries"], c["share"], c["ppg"], "lists", len(c["top"]))
    (VIZ / "data/meta.json").write_text(json.dumps({
        "source": BASE, "retrieved": str(date.today()), "period": PERIOD, "min_players": MIN_PLAYERS,
        "note": "top: [TopDeck event id, TopDeck player id] of the top finishes cedhstats shows for that commander", "commanders": out}, indent=1) + "\n")


if __name__ == "__main__":
    main()
