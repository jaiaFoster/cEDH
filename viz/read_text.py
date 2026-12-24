"""Work out a card's jobs from its rules text alone, and compare with the map's packages.

    python3 viz/read_text.py            # jobs for the deck + disagreements
    python3 viz/read_text.py --others   # cached cards outside the deck (the rules weren't tuned on these)

This is a second opinion. The rules were written against this deck; on 65 other cached cards they
recognise something on 37, so Scryfall's tags stay the main source. It can say what a card does, not why the deck wants it: combos and
matchups are not in the text.
"""
import json
import re
import sys
from pathlib import Path

VIZ = Path(__file__).resolve().parent
CACHE = VIZ.parent / "data/cards_cache"
EXTRA = {  # not in data/cards_cache; from Scryfall
    "Emiel the Blessed": "{3}: Exile another target creature you control, then return it to the battlefield under "
    "its owner's control.\nWhenever another creature you control enters, you may pay {G/W}. If you do, put a +1/+1 "
    "counter on it. If it's a Unicorn, put two +1/+1 counters on it instead.",
}
OPP = r"whenever (?:an opponent|a player|each opponent)"
RULES = [  # job, package it corresponds to, pattern (lower-case text, reminder text removed)
    ("counters spells", "answer", r"counter target|exile any number of target spells"),
    ("stops opponents casting", "answer", r"opponents can't cast"),
    ("protects your spells", "answer", r"spells you control can't be countered"),
    ("bounces or phases", "answer", r"return target (?:spell|nonland|artifact|creature)|target creature[^.]*phases out"),
    ("destroys, exiles or steals", "answer",
     r"(?:destroy|exile) target (?:artifact|creature|land|nonland|enchantment|permanent)|exchange control|damage to any target"),
    ("searches your library", "tutor", r"search your library"),
    ("draws off opponents", "cardeng", OPP + r"[^.]*(?:casts?|draws?|draw step)\b[^.]*,[^.]*\.?[^.]*\b(?:draw a card|recruit)"),
    ("makes mana off opponents", "manaeng", OPP + r"[^.]*(?:cast|draw|taps?)[^.]*[^\n]*(?:treasure|food)"),
    ("boosts other mana", "manaeng", r"whenever you tap [^.]*for mana|creatures you control have \"\{t\}: add"),
    ("untaps permanents", "manaeng", r"untap (?:another )?target (?:permanent|land)|tap or untap target"),
    ("makes abilities cheaper", "manaeng", r"activated abilities[^.]*cost \{\d\} less"),
    ("gives pseudo-haste", "manaeng", r"as though those creatures had haste"),
    ("taps for mana", "fast", r"(?:^|\n)(?:\{t\}(?:, sacrifice this artifact)?|exile this card from your hand): add"),
    ("copies permanents", "toolbox", r"enter as a copy"),
    ("gives flash", "toolbox", r"cast (?:spells|this turn)[^.]*as though they had flash|spells this turn as though they had flash"),
    ("doubles triggers", "toolbox", r"triggers an additional time"),
    ("makes bodies", "toolbox", r"manifest|(?<!whenever )create [^.]*creature token"),
    ("blinks", "combo", r"exile another target creature you control, then return"),
    ("uses graveyard creatures", "combo", r"have all activated abilities of all creature cards exiled"),
    ("exiles your library", "oracle", r"exile the top six cards of your library|exile the top card of your library\.[^\n]*repeat"),
    ("wins the game", "oracle", r"you win the game"),
]


def load_text():
    texts = dict(EXTRA)
    for folder in sorted(CACHE.glob("oracle-*")):  # later snapshots win
        for f in folder.glob("*.json"):
            c = json.loads(f.read_text())
            if "name" in c:
                faces = c.get("card_faces") or [c]
                texts[c["name"].split(" // ")[0]] = "\n".join(x.get("oracle_text") or "" for x in faces)
    return texts


def jobs(text):
    t = re.sub(r"\([^)]*\)", "", text).lower()
    return [(job, pkg) for job, pkg, pat in RULES if re.search(pat, t)]


def main():
    texts = load_text()
    cards = json.loads((VIZ / "data/creature_factory.json").read_text())["cards"]
    deck = {c["name"].split(" // ")[0]: c["packages"] for c in cards}
    if "--others" in sys.argv:
        rest = {n: jobs(texts[n]) for n in sorted(set(texts) - set(deck))}
        for n, js in rest.items():
            print(f"{n}: {', '.join(j for j, _ in js) or '-'}")
        print(f"\nRecognised something on {sum(map(bool, rest.values()))} of {len(rest)} cards")
        return
    nonland = {n: p for n, p in deck.items() if p[0] != "land"}
    agree = 0
    for n, pk in sorted(nonland.items()):
        js = jobs(texts[n])
        ok = pk[0] in {p for _, p in js}
        agree += ok
        print(f"{'  ' if ok else '? '}{n}: {', '.join(j for j, _ in js) or 'nothing recognised'}"
              + ("" if ok else f"   [map says {pk[0]}]"))
    print(f"\nText agrees with the map's main package for {agree} of {len(nonland)} nonland cards")


if __name__ == "__main__":
    main()
