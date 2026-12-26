"""How much each card adds to a deck's ability scores, read off its rules text and its job. The scores themselves are in build_stats.py.

    python3 viz/build_scores.py [folder with Scryfall's oracle_cards.gz]     # a few seconds, plus the download the first time

Writes data/ability_cards.json: {card: [speed, resilience, consistency, card flow]}, cards worth nothing left out.
Combos, the fifth score, comes from Commander Spellbook and is counted deck by deck.
These weights are ours, a first version for the owner to correct.
"""
import gzip
import json
import re
import sys
import tempfile
from pathlib import Path

from build_cards import OUT, VIZ, bulk, front, pick_cards


def value(cost):
    return sum(int(m) if m.isdigit() else 0 if m == "X" else 1 for m in re.findall(r"{([^}]+)}", cost.split(" // ")[0]))


def worth(row, card):
    cost, kind, jobs, e = row[1], row[2].split(" // ")[0], row[3].split(" "), row[5] if len(row) > 5 else {}
    face = (card.get("card_faces") or [card])[0]
    text, mv = face.get("oracle_text", ""), value(cost)
    spell, land = "Instant" in kind or "Sorcery" in kind, "Land" in kind
    out = [0, 0, 0, 0]
    # Speed: mana that is there on turn one or two
    if land:
        if "Add {C}{C}" in text and not re.search(r"enters tapped|\{\d\}, \{T\}: Add", text):
            out[0] = .5
    elif "fast" in jobs:
        hand = "Exile this card from your hand: Add" in text
        out[0] = 1 if hand or mv <= 1 or spell and mv <= 2 else .5 if mv <= 2 or spell and mv == 3 else .25
    elif "manaeng" in jobs and e.get("d") and mv <= 1:
        out[0] = .5
    # Resilience: answers and protection. Free ones count double, slow ones half.
    if "answer" in jobs and not land:
        quick = "Instant" in kind or "Flash" in card.get("keywords", [])
        rules = re.sub(r"\([^)]*\)", "", text)  # not reminder text
        instead = re.search(r"rather than pay this spell's mana cost|cast this spell without paying its mana cost", rules) and not re.search(r"you may pay \{[^0]", rules)
        free = "Evoke—Exile" in text or mv == 1 and "/P" in cost or quick and (cost == "{0}" or instead)
        out[1] = 2 if free else 1 if mv <= 1 or quick and mv <= 2 else .5
    # Consistency: tutors. One that gets only some cards counts for less, and so does a slow one.
    if e.get("f") and not land:
        out[2] = (1 if e["f"][1] == 1 else .6) * (1 if mv <= 3 else .5)
    # Card flow: cards that draw. A spell that only replaces itself hardly counts.
    if "cardeng" in jobs and not land:
        out[3] = .25 if spell and re.search(r"(^|\n)Draw a card\.", text) and len(re.findall("draw", text, re.I)) == 1 else 1
    return [round(x, 2) for x in out]


def main():
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp())
    if not (folder / "oracle_cards.gz").exists():
        bulk(folder)
    rows = json.loads(gzip.decompress((OUT / "cards.json.gz").read_bytes()))["cards"]
    names = {front(r[0]) for r in rows}
    cards = pick_cards(folder, names.__contains__, "commander")
    out = {front(r[0]): w for r in rows if any(w := worth(r, cards[front(r[0])]))}
    (VIZ / "data/ability_cards.json").write_text("{\n" + ",\n".join(f"{json.dumps(n, ensure_ascii=False)}: {json.dumps(w)}" for n, w in sorted(out.items())) + "\n}\n")
    print(len(out), "cards; free answers:", ", ".join(n for n, w in out.items() if w[1] == 2))


if __name__ == "__main__":
    main()
