"""Which cards help each other, and which get in each other's way, read off their rules text. For the Synergy and Works against lines.

    python3 viz/build_rules.py [folder with Scryfall's oracle_cards.gz]     # half a minute, plus the download the first time

Writes dist/cloud/data/rules.json.gz: {names, rules: [{good, by, say, a: [name numbers], b: [name numbers]}]}. A line joins a card of `a` with one of `b`.
say: one sentence, {a} and {b} stand for the two cards. by: how much it matters, from 0 to 1, a judgment. Each rule is a test on Scryfall's rules text,
so a new card with the same words is caught. `--show` prints the most played cards on both sides of each rule.
"""
import gzip
import json
import re
import sys
import tempfile
from collections import namedtuple
from pathlib import Path

from build_cards import OUT, bulk, dump, front, pick_cards
from build_scores import value

PLAYED = 7000  # the most played cards of each format; rarer ones get no lines
Card = namedtuple("Card", "name kind text mv cost jobs tough")
has = lambda p, s=re.I: (lambda c, r=re.compile(p, s): bool(r.search(c.text)))
land = lambda c: "Land" in c.kind
spell = lambda c: "Instant" in c.kind or "Sorcery" in c.kind
body = lambda c: "Creature" in c.kind
artifact = lambda c: "Artifact" in c.kind
perm = lambda c: not spell(c) and not land(c)
both = lambda *f: lambda c: all(g(c) for g in f)
either = lambda *f: lambda c: any(g(c) for g in f)
no = lambda f: lambda c: not f(c)
upto = lambda n: lambda c: c.mv <= n
least = lambda n: lambda c: c.mv >= n
named = lambda *n: lambda c: c.name in n
taps_for_mana = has(r"\{T\}[^.\n]*: Add|\{T\}[^.\n]*: [^.\n]*\badd\b")
fetch = both(land, has(r"Sacrifice [^:]*: Search your library for an? [^.]*, put (it|that card) onto the battlefield"))
draws = has(r"\bdraws? (a|two|three|four|seven|that many|X|cards|an additional)")
wheel = has(r"each player [^.]*(discards|shuffles)[^.]*draws|each player (discards|shuffles)|target player [^.]*discards their hand, then draws")
fills = has(r"\bmills? |surveil|discard your hand|each player discards their hand|put[^.]* into your graveyard")
from_grave = has(r"(cast|play) [^.]*from your graveyard|from your graveyard (to|onto) the battlefield|escape—|\bescape\b|flashback|\bdelve\b|threshold|delirium")
ritual = lambda c: spell(c) and "fast" in c.jobs
useful_enter = has(r"[Ww]hen(ever)? [^.\n]*\benters\b[^.\n]*, [^\n]*(draw|search|destroy|exile|return|create|counter target|look at|deals|add )")
hits_all = has(r"(destroy|exile) (all|each) (other )?creatures|all creatures get -X|deals? X damage to each creature|return all (creatures|nonland permanents) to")
yours = no(has(r"you don't control|your opponents control|each opponent"))

RULES = [
    # What helps what
    (1, .9, "{a} adds mana each time {b} taps for mana.", has(r"whenever you tap a creature for mana, add"), both(body, taps_for_mana)),
    (1, .9, "{a} adds mana each time {b} taps for mana.", has(r"whenever you tap a nonland permanent for mana, add"), both(perm, taps_for_mana)),
    (1, .8, "{a} makes the abilities of {b} cheaper.", has(r"activated abilities of creatures you control cost"), both(body, has(r"(^|\n)(?![^:\n]*[Dd]iscard this)[^:\n\"]*(\{[2-9]\}|\{\d\}\{|\{X\})[^:\n]*: (?!Add)"))),
    (1, .9, "{a} punishes or stops the cards {b} makes other players draw.", has(r"whenever an opponent draws|(each opponent|opponents) can't draw|if an opponent would draw a card|opponent draws a card except"), wheel),
    (1, .6, "{b} is cheap to give up to {a}.", has(r"additional cost to cast this spell, sacrifice a creature|, sacrifice a creature: (add|search)"), both(body, upto(1), no(has(r"defender\b|can't be sacrificed")))),
    (1, .6, "{a} can trade {b} for the next card up, and {b} has already done its work by entering.", has(r"sacrifice a(nother)? creature[^\n]*search your library for a creature card"), both(body, least(2), useful_enter)),
    (1, .7, "{a} lets {b} enter again.", has(r"exile (another |up to one |up to one other |one or two )?target [^.]*(creature|permanent)[^.]*(you control|you own)[^.]*(,|\.) (then )?return|return [^.]*(another|target) (creature|permanent) you control to (its|their) owner's hand"), both(body, useful_enter)),
    (1, .6, "{b} is a cheap legend that turns on {a}.", has(r"among legendary creatures and planeswalkers you control"), lambda c: c.kind.startswith("Legendary") and (body(c) or "Planeswalker" in c.kind) and c.mv <= 2),
    (1, .5, "{b} is a cheap artifact, and {a} counts artifacts.", has(r"metalcraft|affinity for artifacts|\bimprovise\b|for each artifact you control|number of artifacts you control|tap an untapped artifact you control"), both(artifact, no(land), upto(1))),
    (1, .6, "{b} is a cheap artifact to feed {a}.", both(no(ritual), has(r"[Ss]acrifice (an|another) artifact\b")), both(artifact, no(land), upto(1))),
    (1, .5, "{b} puts creatures on the table early, and {a} counts them.", has(r"add [^.]*for each creature you control|add [^.]*equal to the number of creatures you control"), either(both(body, upto(1)), has(r"create (two|three|four|X|that many)[^.]*creature tokens"))),
    (1, .5, "{a} untaps {b}, which taps for more than one mana.", both(perm, has(r"untap (another )?target (permanent|artifact|creature|land)|untap all (permanents|artifacts|creatures|nonland permanents) you control|untap up to (one|two|three|X)[^.]* (lands|permanents|artifacts)")), has(r"\{T\}[^.\n]*: Add (\{[^}]+\}){2}|\{T\}[^.\n]*: Add [^.\n]*for each|adds? an amount of")),
    (1, .8, "{b} can put a creature in the graveyard, and {a} brings it back.", has(r"(put|return) target creature card from (a|your) graveyard (to|onto) the battlefield|enchant creature card in a graveyard"), either(has(r"search your library for a card, put (that card|it) into your graveyard"), both(wheel, has(r"discards?")), has(r"draw (two|three) cards, then discard|discard (two|a) cards?: draw|, discard a card: "))),
    (1, .7, "{a} can bring {b} back early.", both(spell, has(r"(put|return) target creature card from (a|your) graveyard (to|onto) the battlefield")), both(body, least(6))),
    (1, .5, "{b} fills the graveyard that {a} uses.", both(no(land), from_grave), both(no(land), fills)),
    (1, .5, "{b} shuffles away the cards {a} left on top.", either(named("Sensei's Divining Top", "Sylvan Library", "Brainstorm", "Scroll Rack", "Jace, the Mind Sculptor")), fetch),
    (1, .7, "{b} sets up the top card, and {a} plays it from there.", has(r"(play|cast) [^.]*from the top of your library"), either(named("Sensei's Divining Top", "Sylvan Library", "Scroll Rack", "Brainstorm"), has(r"put (that card|it|them) on top( of your library)?|shuffle and put (that|the) card on top"))),
    (1, .5, "{b} draws the card {a} put on top.", both(spell, upto(1), has(r"search your library for [^.]*(,|\.) [^.]*put (that card|it) on top|shuffle and put (that|the) card on top")), both(no(land), upto(1), no(has(r"search your library")), either(both(spell, has(r"(^|\n)draw a card")), has(r":[^.\n]* draws? a card")))),
    (1, .5, "Casting {b} costs little and sets off {a}.", both(perm, has(r"\bprowess\b|whenever you cast (an instant or sorcery|a noncreature|your second|a spell)|magecraft")), both(spell, upto(1), either(ritual, has(r"\n?draw (a|two|three) cards?")))),
    (1, .5, "{b} is an enchantment, and {a} draws from those.", has(r"whenever (you cast an enchantment spell|an enchantment (you control )?enters)[^.]*draw|constellation[^.]*draw"), lambda c: "Enchantment" in c.kind),
    (1, .5, "{a} makes {b} cheaper.", both(has(r"(instant and sorcery|noncreature|artifact) spells you cast cost \{1\} less"), no(has(r"as long as|if you|\bprecombat\b"))), None),
    (1, .9, "{b} enters tapped, and {a} fixes that.", has(r"whenever a permanent you control enters tapped, untap it|lands you control enter untapped"), both(land, has(r"enters tapped"))),
    (1, .6, "{a} allows more land drops, and {b} hands a land back to play again.", has(r"play (an|two|three) additional lands?"), both(land, has(r"return a land you control to its owner's hand"))),
    (1, .5, "{a} cares about lands entering, and {b} is worth two.", has(r"landfall|whenever a land you control enters"), fetch),
    (1, .6, "{b} makes energy, and {a} spends it.", has(r"pay (one or more|X|\w+|any amount of)? ?(\{E\})+|pay [^.]*\{E\}"), has(r"you get [^.]*\{E\}")),
    (1, .6, "Every ritual counts for {a}, and so does the mana from {b}.", both(has(r"\bstorm\b(?! count)"), no(has("counter target"))), ritual),
    (1, .7, "{a} keeps the other players from answering {b}.", has(r"instant and sorcery spells you control have split second"), both(spell, least(2), no(has("counter target")), either(lambda c: "tutor" in c.jobs, has(r"draw (three|seven)|you win the game|each player [^.]*draws"), named("Ad Nauseam", "Peer into the Abyss", "Demonic Consultation", "Tainted Pact")))),
    # What gets in the way
    (0, .7, "{a} destroys {b} too.", has(r"destroy each nonland permanent with mana value 2 or less"), both(perm, upto(2))),
    (0, .6, "{a} also hits {b}.", both(hits_all, yours), body),
    (0, .6, "{a} also hits {b}.", both(has(r"(destroy|exile|return) (all|each) (artifacts?|artifacts and enchantments|nonland permanents?)\b(?! (you don't|your opponents|an opponent|with mana value 2))"), no(has(r"you don't control|your opponents control"))), both(perm, either(artifact, lambda c: "Enchantment" in c.kind))),
    (0, .9, "{a} turns off {b}.", has(r"activated abilities of artifacts can't be activated"), both(artifact, no(land), has(r"\{T\}[^.\n]*:|\{\d\}[^.\n]*:|[Ss]acrifice [^.\n]*:"))),
    (0, .9, "{a} turns off {b}.", has(r"activated abilities of creatures can't be activated"), both(body, has(r"(\{T\}|\{\w\}|[Ss]acrifice|[Tt]ap an)[^.\n]*:"))),
    (0, .8, "{b} wants several spells in one turn, and {a} allows one.", has(r"each player can't cast more than one|players can't cast more than one|each player who has cast a (noncreature|nonartifact) spell this turn can't"), either(ritual, both(has(r"\bstorm\b(?! count)"), no(has("counter target"))), has(r"instant and sorcery cards? in your graveyard|nonland card in your graveyard has escape"), named("Ad Nauseam", "Necropotence", "Birgi, God of Storytelling", "Storm-Kiln Artist"))),
    (0, .9, "{a} stops {b}.", has(r"creature cards in graveyards and libraries can't enter|players can't cast spells from graveyards or libraries"), either(has(r"search your library for [^.]*creature[^.]*(,|\.) [^.]*(put it|put that card|put them|put onto|put one)[^.]*onto the battlefield"), both(no(land), has(r"cast [^.]*from your graveyard|creature card from (a|your) graveyard (to|onto) the battlefield|has escape|flashback|from the top of your library")))),
    (0, .9, "{a} exiles the cards {b} needs in the graveyard.", has(r"if a card(?: or token)? would be put into (a|your) graveyard from anywhere, exile"), both(no(land), from_grave)),
    (0, .9, "{a} stops {b} from doing anything when it enters.", has(r"creatures entering (the battlefield )?don't cause abilities to trigger"), both(body, useful_enter)),
    (0, .6, "{a} turns {b} into a plain Mountain.", has(r"nonbasic lands are mountains"), both(land, lambda c: "Basic" not in c.kind, no(has(r"\{R\}")))),
    (0, .5, "{a} makes {b} cost more.", has(r"(^|\n)noncreature spells cost \{1\} more|(^|\n)spells cost \{1\} more"), both(no(land), no(body), upto(1))),
    (0, .7, "Turning over {b} costs a lot of life with {a}.", has(r"(you )?loses? life equal to (its|that card's) mana value"), least(5)),
    (0, .8, "{a} allows one card a turn, and {b} wants to draw more.", has(r"(^|\n)(each player|players) can't draw more than one"), both(no(land), either(wheel, lambda c: "cardeng" in c.jobs))),
    (0, .8, "{a} keeps {b} off the other players' turns.", has(r"players can cast spells only during their own turns|(^|\n)players can't cast spells during"), has(r"counter target")),
    (0, .7, "{a} weakens {b}.", has(r"if a land is tapped for two or more mana, it produces"), either(both(land, has(r"Add \{C\}\{C\}|Add [^.]*for each")), both(has(r"\bstorm\b(?! count)"), no(has("counter target"))))),
]


# What a card does to the other players' decks. The last item is a test on their cards, or a kind of card that the page can test for itself: see REACH in src/tryout.js.
# zone: it stops the commanders too. `standing` cards work for as long as they stay, the others hit one card.
HITS = [
    (1, "turns off the abilities of", has(r"activated abilities of creatures (your opponents control )?can't be activated"), both(body, has(r"(\{T\}|\{\w\}|[Ss]acrifice|[Tt]ap an|[Rr]emove|[Pp]ay|[Dd]iscard)[^.\n]*:"))),
    (1, "turns off", has(r"activated abilities of artifacts (your opponents control )?can't be activated"), both(artifact, no(land), has(r"\{T\}[^.\n]*:|\{\d\}[^.\n]*:|[Ss]acrifice [^.\n]*:"))),
    (1, "stops cards played from outside the hand, such as", has(r"opponents can't cast spells from anywhere other than their hands"), both(no(land), has(r"(cast|play) [^.]*(from (your|a) graveyard|from the top of your library|from exile|that card|exiled|those cards)|escape"))),
    (1, "stops or takes over the search of", has(r"you control your opponents while they're searching|(opponents|players) can't search|if an opponent would search"), has(r"search your library")),
    (1, "stops", has(r"creature cards in graveyards and libraries can't enter|players can't cast spells from graveyards or libraries"), either(has(r"search your library for [^.]*creature[^.]*(,|\.) [^.]*(put it|put that card|put them|put onto|put one)[^.]*onto the battlefield"), both(no(land), has(r"cast [^.]*from your graveyard|creature card from (a|your) graveyard (to|onto) the battlefield|has escape|flashback")))),
    (1, "exiles the graveyard needed by", has(r"if a card(?: or token)? would be put into (a|an opponent's) graveyard from anywhere, exile"), both(no(land), from_grave)),
    (1, "stops the entering ability of", has(r"creatures entering (the battlefield )?don't cause abilities (of permanents your opponents control )?to trigger|permanents entering (the battlefield )?don't cause abilities of permanents your opponents control to trigger"), both(body, useful_enter)),
    (1, "limits or punishes the draws of", has(r"(each opponent|opponents|each player|players) can't draw more than one|if an opponent would draw a card|whenever an opponent draws|opponent draws a card except"), both(no(land), draws)),
    (1, "protects your turn or your spells from", either(has(r"opponents can't cast spells (or activate [^.]*)?(during your turn|this turn)|during your turn, your opponents can't cast|each opponent can cast spells only any time they could cast a sorcery"), has(r"instant and sorcery spells you control have split second")), has(r"counter target|counter up to")),
    (1, "allows one spell a turn, which hurts", has(r"(each player|players|each opponent|opponents) can't cast more than one|each player who has cast a (noncreature|nonartifact) spell this turn can't"), either(ritual, both(has(r"\bstorm\b(?! count)"), no(has("counter target"))), has(r"instant and sorcery cards? in your graveyard|nonland card in your graveyard has escape"), named("Ad Nauseam", "Peer into the Abyss"))),
    (1, "taxes", has(r"(^|\n)(noncreature )?spells (your opponents cast )?cost \{1\} more"), both(no(land), no(body))),
    (1, "makes a Mountain of", has(r"nonbasic lands are mountains"), both(land, lambda c: "Basic" not in c.kind)),
    (0, "can destroy", has(r"destroy each nonland permanent with mana value 2 or less"), both(perm, upto(2))),
    (0, "can counter", has(r"counter (up to one )?target spell(?! (if|unless|with|that))|gain control of target spell"), "spell"),
    (0, "can counter", has(r"counter target noncreature spell"), "noncreature"),
    (0, "can counter", has(r"counter target instant or sorcery"), "instant sorcery"),
    (0, "can counter", has(r"counter target (blue|red) "), None),
    (0, "can remove", has(r"(destroy|exile|gain control of) (up to one )?(other )?target (nonland permanent|permanent)(?! if it's)|return (up to one )?target (nonland permanent|permanent|spell or nonland)[^.]*to (its|their) owner"), "permanent"),
    (0, "can remove", both(no(has(r"target (nonland )?permanent|target creature (card|you)")), has(r"(destroy|exile|gain control of|exchange control of) [^.]*target [^.]*\bcreature|return (up to one )?target (attacking |tapped )?creature[^.]*to (its|their) owner")), "creature"),
    (0, "can remove", both(no(hits_all), either(has(r"(destroy|exile|return|shuffle) [^.]*target (noncreature )?artifact"), has(r"(destroy|exile) target [^.]*\bartifact"))), "artifact"),
    (0, "can remove", has(r"(destroy|exile|return) [^.]*target [^.]*\benchantment"), "enchantment"),
    (0, "sweeps", both(hits_all, no(has(r"creatures you control"))), "creature"),
]


def main():
    given = [x for x in sys.argv[1:] if not x.startswith("--")]
    folder = Path(given[0] if given else tempfile.mkdtemp())
    if not (folder / "oracle_cards.gz").exists():
        bulk(folder)
    rows, rank = {}, {}
    for f in ("", "modern/", "legacy/"):
        for k, r in enumerate(json.loads(gzip.decompress((OUT / f / "cards.json.gz").read_bytes()))["cards"]):
            rows.setdefault(front(r[0]), r)
            rank[front(r[0])] = min(k, rank.get(front(r[0]), k))
    rows = {n: r for n, r in rows.items() if rank[n] < PLAYED}
    found, table = pick_cards(folder, rows.__contains__, "commander"), []
    for n, r in rows.items():
        c = found[n]
        faces = c.get("card_faces") or [c]
        text = re.sub(r"\([^)]*\)", "", faces[0].get("oracle_text", ""))
        table.append(Card(n, r[2].split(" // ")[0], text, value(r[1]), r[1], r[3].split(" "), faces[0].get("toughness", "")))
    subtypes = {t for c in table if body(c) and "—" in c.kind for t in c.kind.split("—")[1].split()}
    names, number, out = [], {}, []
    num = lambda c: number[c.name] if c.name in number else number.setdefault(c.name, names.append(c.name) or len(names) - 1)

    def add(good, by, say, a, b):
        a, b = sorted(a, key=lambda c: rank[c.name]), sorted(b, key=lambda c: rank[c.name])
        if a and b:
            out.append({"good": good, "by": by, "say": say, "a": [num(c) for c in a], "b": [num(c) for c in b]})
            if "--show" in sys.argv:
                print(f"\n{'+' if good else '-'} {say} {len(a)} x {len(b)}\n   a:", "; ".join(c.name for c in a[:16]), "\n   b:", "; ".join(c.name for c in b[:26]))
        else:
            print("nothing for", say, len(a), len(b))
    for good, by, say, fa, fb in RULES:
        a = [c for c in table if fa(c)]
        if fb:
            add(good, by, say, a, [c for c in table if fb(c)])
            continue
        for what, test in (("instant and sorcery", spell), ("noncreature", both(no(body), no(land))), ("artifact", both(artifact, no(land)))):
            add(good, by, say, [c for c in a if re.search(what + r" spells you cast cost \{1\} less", c.text, re.I)], [c for c in table if test(c) and re.match(r"\{[1-9]", c.cost)])
    # Small sweepers, against creatures that small
    for n in range(1, 7):
        word = "|".join([str(n), ["one", "two", "three", "four", "five", "six"][n - 1]])
        add(0, .6, "{a} also kills {b}.", [c for c in table if yours(c) and re.search(rf"all creatures get -\d/-{n}\b|deals? ({word}) damage to each creature", c.text, re.I)], [c for c in table if body(c) and c.tough.isdigit() and int(c.tough) <= n])
    # Creature types: a card that names a type, and the cards of it
    for t in sorted(subtypes - {"Human", "Spirit", "Phyrexian"}):
        a = [c for c in table if re.search(rf"\b(other )?{t}s? (creatures )?you control|whenever (a|another) {t}\b|\b{t} (spells|creature spells|cards?)\b", c.text, re.I) and not spell(c) and not land(c)]
        if a:
            add(1, .6, f"{{a}} works with the {t} type, and {{b}} has it.", a, [c for c in table if body(c) and (re.search(rf"\b{t}\b", c.kind) or "Changeling" in c.text)])
    hits = []
    for standing, say, fa, fb in HITS:
        a = [c for c in table if fa(c)]
        if fb is None:  # Red Elemental Blast and Pyroblast, or the other way around
            for color, sign in (("blue", "U"), ("red", "R")):
                hits.append({"standing": 0, "say": say, "a": [num(c) for c in a if re.search(f"target {color} ", c.text)], "color": sign})
            continue
        b = {"kind": fb} if isinstance(fb, str) else {"b": [num(c) for c in sorted((c for c in table if fb(c)), key=lambda c: rank[c.name])]}
        zone = {"zone": 1} if "outside the hand" in say else {}
        hits.append({"standing": standing, "say": say, "a": [num(c) for c in sorted(a, key=lambda c: rank[c.name])], **b, **zone})
        assert a and (isinstance(fb, str) or b["b"]), say
        if "--show" in sys.argv:
            print(f"\nhits: {say} {len(a)}\n   a:", "; ".join(names[i] for i in hits[-1]["a"][:16]), "\n   b:", "; ".join(names[i] for i in b["b"][:20]) if "b" in b else fb)
    dump(OUT / "rules.json.gz", {"names": names, "rules": out, "hits": hits})
    print(len(out), "rules,", len(names), "cards,", (OUT / "rules.json.gz").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
