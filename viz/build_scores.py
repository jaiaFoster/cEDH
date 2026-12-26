"""How much each card adds to a deck's ability scores, read off its rules text and its job. The scores themselves are in build_stats.py.

    python3 viz/build_scores.py [folder with Scryfall's oracle_cards.gz]     # a few seconds, plus the download the first time

Writes data/ability_cards.json: {card: [speed, mana, resilience, consistency, card flow, finishers]}, cards worth nothing left out.
Finishers in cEDH are cards in whole combos, from Commander Spellbook, counted deck by deck. build_mtgo.py uses `worth60` for Modern and Legacy.
These weights are ours, a first version for the owner to correct.
"""
import gzip
import json
import re
import sys
import tempfile
from pathlib import Path

from build_cards import OUT, VIZ, bulk, front, pick_cards, tags_of


def value(cost):
    return sum(int(m) if m.isdigit() else 0 if m == "X" else 1 for m in re.findall(r"{([^}]+)}", cost.split(" // ")[0]))


def mana(card, tags, text, land):
    """Mana a card makes over a game, against one for a plain mana rock or elf. A normal land counts nothing: every deck has those."""
    lines = " ".join(l for l in re.sub(r"\([^)]*\)", "", text).split("\n") if re.search(r"(?i)\badds?\b|mana|treasure", l))
    if not land and not tags & {"ramp", "mana-producer", "cost-reducer", "mana-increaser"} or land and "mana-producer" not in tags and "add" not in lines.lower():
        return 0
    scales = bool(re.search(r"[Aa]dds? [^.]*(for each|equal to|an amount of|X mana|\{X\})|[Ff]or each [^.]*, add", lines)) or "scales-with-mana-value" in tags
    many = bool(re.search(r"[Aa]dds? (\{[^}]+\}){2}|[Aa]dds? (two|three|four)", lines))
    if land:
        return 3 if scales else 1 if many and not re.search(r"\{\d\}, \{T\}: Add", lines) else 0
    if "ritual" in tags or "Instant" in card["type_line"] or "Sorcery" in card["type_line"]:
        return .5 if tags & {"ritual", "mana-producer"} or "Treasure" in lines else 0
    if "mana-increaser" in tags:
        return 2
    if re.search(r"[Ss]acrifice (this|it)|Sacrifice " + re.escape(front(card["name"])) + r"[^.]*: Add|Exile this card from your hand: Add", lines) and "mana-dork" not in tags:
        return .5  # once only
    if "repeatable-treasures" in tags:
        return 2
    if "mana-producer" in tags or tags & {"mana-dork", "mana-rock"}:
        if "doesn't untap" in text:
            return 1
        return 3 if scales else 2 if many and not re.search(r"\{\d\}, \{T\}: Add", lines) else 1
    return .5 if tags & {"cost-reducer", "extra-land", "untapper-land"} else 0


def free(card, cost, text, mv):
    rules = re.sub(r"\([^)]*\)", "", text)  # not reminder text
    instead = re.search(r"rather than pay this spell's mana cost|cast this spell without paying its mana cost", rules) and not re.search(r"you may pay \{[^0]", rules)
    quick = "Instant" in card["type_line"] or "Flash" in card.get("keywords", [])
    return "Evoke—Exile" in text or mv == 1 and "/P" in cost or quick and (cost == "{0}" or instead)


def parts(row, card):
    cost, kind = row[1], row[2].split(" // ")[0]
    text = (card.get("card_faces") or [card])[0].get("oracle_text", "")
    return cost, kind, row[3].split(" "), row[5] if len(row) > 5 else {}, text, value(cost), "Instant" in kind or "Sorcery" in kind, "Land" in kind


def burst(jobs, e, text, mv, spell, land):
    """Mana that is there on turn one or two."""
    if land:
        return .5 if "Add {C}{C}" in text and not re.search(r"enters tapped|\{\d\}, \{T\}: Add", text) else 0
    if "fast" in jobs:
        return 1 if "Exile this card from your hand: Add" in text or mv <= 1 or spell and mv <= 2 else .5 if mv <= 2 or spell and mv == 3 else .25
    return .5 if e.get("d") and mv <= 1 else 0


def worth(row, card, tags):
    cost, kind, jobs, e, text, mv, spell, land = parts(row, card)
    quick = "Instant" in kind or "Flash" in card.get("keywords", [])
    out = [burst(jobs, e, text, mv, spell, land), mana(card, tags, text, land), 0, 0, 0, 0]
    # Resilience: answers and protection. Free ones count double, slow ones half.
    if "answer" in jobs and not land:
        out[2] = 2 if free(card, cost, text, mv) else 1 if mv <= 1 or quick and mv <= 2 else .5
    # Consistency: tutors. One that gets only some cards counts for less, and so does a slow one.
    if e.get("f") and not land:
        out[3] = (1 if e["f"][1] == 1 else .6) * (1 if mv <= 3 else .5)
    # Card flow: cards that draw. A spell that only replaces itself hardly counts.
    if "cardeng" in jobs and not land:
        out[4] = .25 if spell and re.search(r"(^|\n)Draw a card\.", text) and len(re.findall("draw", text, re.I)) == 1 else 1
    return [round(x, 2) for x in out]


def worth60(row, card, tags):
    """The same six in a 60-card deck, per copy. Games start faster, so cheap cards are speed, and cards that dig count toward consistency."""
    cost, kind, jobs, e, text, mv, spell, land = parts(row, card)
    zero = free(card, cost, text, mv)
    out = [burst(jobs, e, text, mv, spell, land), mana(card, tags, text, land), 0, 0, 0, 0]
    if not land and "fast" not in jobs:
        out[0] = max(out[0], .5 if mv <= 1 or zero else .2 if mv == 2 else 0)
    if not land and ("answer" in jobs or "disrupt" in jobs):
        out[2] = 1.5 if zero else 1 if mv <= 1 or mv == 2 and "Instant" in kind else .5
    if e.get("f"):
        out[3] = (1 if e["f"][1] == 1 else .6) * (1 if mv <= 3 else .5) * (.5 if land else 1)
    elif not land and re.search(r"[Ss]cry [2-9]|[Ss]urveil [2-9]|[Ll]ook at the top|reveal the top|[Rr]eveal the top|then put two cards from your hand", text):
        out[3] = .5
    if "cardeng" in jobs and not land:
        out[4] = .25 if spell and re.search(r"(^|\n)Draw a card\.", text) and len(re.findall("draw", text, re.I)) == 1 else 1
    if not land and {"threat", "combo"} & set(jobs[:1]):
        out[5] = 1
    return [round(x, 2) for x in out]


def main():
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp())
    if not (folder / "oracle_cards.gz").exists():
        bulk(folder)
    rows = json.loads(gzip.decompress((OUT / "cards.json.gz").read_bytes()))["cards"]
    names = {front(r[0]) for r in rows}
    cards = pick_cards(folder, names.__contains__, "commander")
    have = tags_of(folder, cards)
    out = {front(r[0]): w for r in rows if any(w := worth(r, cards[front(r[0])], have[front(r[0])]))}
    (VIZ / "data/ability_cards.json").write_text("{\n" + ",\n".join(f"{json.dumps(n, ensure_ascii=False)}: {json.dumps(w)}" for n, w in sorted(out.items())) + "\n}\n")
    print(len(out), "cards; free answers:", ", ".join(n for n, w in out.items() if w[2] == 2))
    for v in (3, 2, 1, .5):
        print("mana", v, "; ".join([n for n, w in out.items() if w[1] == v][:60]))


if __name__ == "__main__":
    main()
