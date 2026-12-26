"""Collect one format's events from Magic Online's public decklist pages. Standard library only.

    python3 viz/fetch_mtgo.py legacy <cache folder> 2026-10 2026-11 2026-12

One request at a time with a pause, and each event is only fetched until it arrives whole. The cache holds player names and
stays out of the repository; build_mtgo.py keeps none of them.
"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

SITE = "https://www.mtgo.com"
fmt, cache = sys.argv[1], Path(sys.argv[2])
cache.mkdir(parents=True, exist_ok=True)


def get(path):
    time.sleep(3)
    r = subprocess.run(["curl", "-sSf", "-m", "60", "-A", "deck-shape/1.0", SITE + path], capture_output=True)
    return r.stdout.decode("utf-8", "replace")


def whole(text):
    """The event's own data, or None. A busy site answers with a redirect or an event without its lists."""
    m = re.search(r"window\.MTGO\.decklists\.data\s*=\s*(\{.*?\});\s*\n", text, re.S)
    d = json.loads(m.group(1)) if m else {}
    return m.group(1) if d.get("decklists") and d.get("starttime") else None


events, empty = set(), []
for month in sys.argv[3:]:
    for _ in range(12):
        found = set(re.findall(rf"/decklist/({fmt}-(?!league)[\w-]+)", get("/decklists/" + month.replace("-", "/"))))
        if found:
            break
        time.sleep(15)
    print(month, len(found), "events", flush=True)
    events |= found
    if not found:
        empty.append(month)
for turn in range(20):
    todo = sorted((e for e in events if not (cache / (e + ".json")).exists()), key=lambda e: re.search(r"\d{4}-\d\d-\d\d", e)[0], reverse=True)  # newest first
    print("pass", turn + 1, "to fetch", len(todo), flush=True)
    missed = 0
    for e in todo:
        data = whole(get("/decklist/" + e))
        if data:
            (cache / (e + ".json")).write_text(data, encoding="utf-8")
            missed = 0
        else:
            missed += 1
            time.sleep(min(6, 2 * missed))  # give a busy site room
    if not todo:
        break
print("done", len(list(cache.glob("*.json"))), "of", len(events), flush=True)
if empty or any(not (cache / (e + ".json")).exists() for e in events):
    sys.exit(f"NOT COMPLETE. Months with no event list: {empty}. Run it again.")
