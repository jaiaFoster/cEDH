"""How much each card adds to a deck's ability scores, and how it pulls the deck toward turbo, midrange or slop, read off its rules text, its job and every function Scryfall's taggers give it. The scores themselves are in build_stats.py.

    python3 viz/build_scores.py [folder with Scryfall's oracle_cards.gz]     # a few seconds, plus the download the first time

Writes data/ability_cards.json: {card: [speed, lasting mana, protection, interaction, recovery, finding, cards, turbo, midrange, slop]}, cards worth nothing left out.
Commanders in decks with 40 lists or more have their own numbers in data/commanders.json, set by hand. build_mtgo.py uses `worth60` for Modern and Legacy, with other scores.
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


# Cards that spend themselves for one big turn
BURST = set("""Ad Nauseam;Necropotence;Necrodominance;Peer into the Abyss;Wheel of Fortune;Windfall;Timetwister;Bolas's Citadel;Wheel of Misfortune;Echo of Eons;Time Spiral;Reforge the Soul;
Final Fortune;Last Chance;Warrior's Oath;Underworld Breach;Demonic Consultation;Tainted Pact;Beseech the Mirror;Song of Creation;Tinker""".replace("\n", "").split(";"))
SHUT = re.compile(r"(opponents|players?|each opponent) can't cast [^.]*(during your turn|this turn)|during your turn, (your )?opponents can't|only any time they could cast a sorcery|except during its controller's turn|(spells|spells you control|spells you cast|creature spells)[^.]* can't be countered|spells you control have split second", re.I)
LIMIT = re.compile(r"can't cast (more than (one|two)|additional)|opponents can't cast spells from anywhere other|can't cast (noncreature )?spells with", re.I)
HATE = re.compile(r"activated abilities of [^.]*can't be activated|spells (your opponents cast )?cost \{\d\} more|(opponents|players?) can't (search|draw|cast|activate)|can't enter the battlefield|opponents control enter tapped|you control your opponents while they're searching|sources with the chosen name can't|can't untap more than|no mana was spent to cast it, counter|costs? \{1\} more to cast for each other|as though they had the chosen|nonbasic lands are|a card would be put into (a|an opponent's) graveyard", re.I)
WARD = re.compile(r"(gains?|have|has) [^.]*\b(hexproof|shroud|indestructible|protection from|ward)\b|phases? out", re.I)
ENTERS_TAPPED = re.compile(r"opponents[^.]*enters? tapped|opponents play[^.]*tapped", re.I)
OPPOSE = re.compile(r"whenever (an opponent|a player|another player|one or more [^.]*opponent)|each opponent[^.]*(can't|draw)|opponents? (draws?|casts?)|unless (that player|they) pays?", re.I)
AGAIN = re.compile(r"from (your|a) graveyard (to|onto)|return [^.]{0,50}from your graveyard|(cast|play) [^.]{0,60}from your graveyard", re.I)


def guard(jobs, text, kind, mv, quick, zero, land):
    """How much a card protects its player's plan, and which way. A card that shuts opponents off on your turn, or slows the whole table, works all game.
    A counterspell is traded for one spell, so it protects early wins and little else; `stops` counts it in full."""
    spell = "Instant" in kind or "Sorcery" in kind
    text = re.sub(r"This spell can't be countered[^.]*\.", "", text)
    if SHUT.search(text):
        return (1, "shut") if land else (1.25, "once") if spell else (2, "shut")
    if land:
        return 0, ""
    if not spell and LIMIT.search(text):
        return 1.5, "slow"
    if not spell and (HATE.search(text) or ENTERS_TAPPED.search(text)):
        return 1, "slow"
    if "answer" not in jobs and WARD.search(text) or WARD.search(text) and not re.search("counter target|destroy target|exile target", text, re.I):
        return (.5, "once") if spell else (1, "ward")
    if re.search(r"counter (up to one )?target|choose new targets for target|change the target|gain control of target [^.]*spell|exile any number of target spells", text, re.I):
        return .4 if zero else .25 if mv <= 1 or quick and mv <= 2 else .1, "counter"
    return 0, "answer" if "answer" in jobs else ""


def stops(jobs, text, kind, mv, zero, way, land):
    """How much a card gets in the way of the other players. A piece that stays and hinders them works every turn. An answer is worth more the cheaper it is.
    What only covers your own turn, such as Grand Abolisher, is protection and nothing here."""
    spell, lasting = "Instant" in kind or "Sorcery" in kind, way == "slow"
    if land:
        return .5 if "answer" in jobs else 0
    if lasting:
        return 1.25
    if re.search(r"(opponents|players?|each opponent) can't cast [^.]*this turn", text, re.I):
        return 1  # Silence stops a win as well as it covers one
    if way == "counter" and re.search(r"counter (up to one )?target|gain control of target [^.]*spell|exile any number of target spells", text, re.I):
        return 1.25 if zero else 1 if mv <= 2 else .5
    if way in ("shut", "ward", "once") or "answer" not in jobs:
        return .5 if "answer" in jobs and re.search(r"(destroy|exile|return)[^.]* target", text, re.I) else 0
    if not spell and OPPOSE.search(text):
        return 1.25  # Orcish Bowmasters: an answer that keeps going
    return (1 if zero or mv <= 1 else .75 if mv <= 3 else .5) + .25 * bool(mv <= 4 and re.search(r"(destroy|exile|return) (all|each)|each (creature|nonland permanent)|all creatures get", text, re.I))


def worth(row, card, tags):
    """cEDH: speed, lasting mana, protection, interaction, recovery, finding, cards."""
    cost, kind, jobs, e, text, mv, spell, land = parts(row, card)
    quick, name = "Instant" in kind or "Flash" in card.get("keywords", []), front(row[0])
    engine = "cardeng" in jobs and not land
    out = [burst(jobs, e, text, mv, spell, land) + (.5 if name in BURST else 0), 0 if spell else mana(card, tags, text, land), 0, 0, 0, 0, 0]
    zero = free(card, cost, text, mv)
    out[2], way = guard(jobs, text, kind, mv, quick, zero, land)
    out[3] = stops(jobs, text, kind, mv, zero, way, land)
    # Recovery: gets things back, or keeps refilling the hand
    if not land:
        out[4] = (.6 if spell else 1) * bool(AGAIN.search(text)) + (.5 if engine and not spell else 0)
    # Finding: tutors. One that gets only some cards counts for less, and so does a slow one.
    if e.get("f") and not land:
        out[5] = (1 if e["f"][1] == 1 else .6) * (1 if mv <= 3 else .5)
    # Cards: a spell that only replaces itself hardly counts
    if engine:
        out[6] = .25 if spell and re.search(r"(^|\n)Draw a card\.", text) and len(re.findall("draw", text, re.I)) == 1 else 1
    if not land:
        for k, once, stays, any_, none in ALSO:
            if tags & set(any_.split()) and not tags & set(none.split()):
                out[k] = max(out[k], once if spell else stays)
    return [round(x, 2) for x in out]


# A card's other jobs. Scryfall's volunteers tag every function of a card, so a second one the rules above miss still counts, for less than a card made for it.
# (score, least it counts as a spell, as a permanent, any of these tags, none of these)
ALSO = [(0, .5, .5, "ritual-untap", ""), (0, .5, .5, "sneak consult-onto-battlefield", "symmetrical"),
        (1, 0, .5, "untapper-land untapper-permanent untapper-creature untapper-artifact", "untaps-self"), (1, 0, 1, "extra-untap", ""),
        (2, 0, .5, "gives-uncounterable flicker flicker-creature protects-creature protects-permanent", ""), (2, .4, .4, "gives-hexproof gives-indestructible", ""),
        (3, .25, .5, "sweeper-graveyard graveyard-seal hate-graveyard-cast", ""),
        (4, .6, 1, "reanimate recursion-to-hand recursion-artifact recursion-enchantment recursion-land recursion-permanent recursion-any", "recursion-self"), (4, .4, .4, "restock-to-top restock-all", "recursion-self tutor-card"),
        (5, .3, .3, "impulse-creature impulse-land impulse-artifact", ""), (5, 0, .5, "repeatable-impulse", ""), (5, .6, .6, "consult-onto-battlefield", "symmetrical"), (5, .8, .8, "tutor-card", "tutor-from-opponent"), (5, .4, .4, "tutor-from-opponent", "hate-tutor hate-search"),
        (6, .25, .25, "draw", "force-draw draw-hate"), (6, .5, .75, "impulsive-draw", ""), (6, .5, .5, "burst-draw", ""), (6, 0, .5, "repeatable-draw curiosity-like", "draw-hate")]


def pull(row, card, tags):
    """cEDH: how hard a card pulls its deck toward turbo, midrange and slop. Turbo wins first. Slop gathers cards and answers and runs the game long.
    Midrange gives up some of both to be hard to stop in the middle turns: cards that protect all game, slow the table, come back, or find pieces again and again."""
    cost, kind, jobs, e, text, mv, spell, land = parts(row, card)
    quick, name = "Instant" in kind or "Flash" in card.get("keywords", []), front(row[0])
    g, way = guard(jobs, text, kind, mv, quick, free(card, cost, text, mv), land)
    if land:
        return [burst(jobs, e, text, mv, spell, land), .6 * g, 0]
    w, body = worth(row, card, tags), "Creature" in kind
    engine, drain, lasting = "cardeng" in jobs, not spell and bool(OPPOSE.search(text)), way in ("shut", "slow", "ward") and not spell
    turbo = burst(jobs, e, text, mv, spell, land) * (.3 if body else 1) + (name in BURST) + .6 * (w[5] >= 1 and spell and mv <= 2) + .5 * (engine and spell and name not in BURST)
    middle = .6 * g * lasting + .8 * bool(AGAIN.search(text)) * (not spell) + .6 * (w[5] > 0 and (not spell or w[5] < 1)) + .3 * (body and "manaeng" in jobs)
    # Slop, as the owner puts it: counterspells, Rhystic Study, Copy Enchantment. Removal is not slop; every kind of deck plays some.
    copies = bool(re.search(r"copy of (any|an|target|another target)[^.]*enchantment|copy of any [^.]*permanent", text, re.I))
    slop = (not spell and (engine or drain or copies) and way not in ("shut", "ward")) * (.5 if way == "slow" else 1) + .5 * (way == "counter")
    return [round(float(x), 2) for x in (turbo, middle, slop)]


def worth60(row, card, tags):
    """Six for a 60-card deck, per copy. Games start faster, so cheap cards are speed, and cards that dig count toward consistency."""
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
    out = {n: w for r in rows if any(w := (f := lambda n: worth(r, cards[n], have[n]) + pull(r, cards[n], have[n]))(n := front(r[0])))}
    (VIZ / "data/ability_cards.json").write_text("{\n" + ",\n".join(f"{json.dumps(n, ensure_ascii=False)}: {json.dumps(w)}" for n, w in sorted(out.items())) + "\n}\n")
    print(len(out), "cards")
    for k, name in enumerate(["speed", "lasting mana", "protection", "interaction", "recovery", "finding", "cards", "turbo", "midrange", "slop"]):
        print(name, "; ".join(f"{n} {w[k]}" for n, w in sorted(out.items(), key=lambda x: -x[1][k])[:30]))


if __name__ == "__main__":
    main()
