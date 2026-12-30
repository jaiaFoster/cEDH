# Deck Shape (VIZ-001 mockup)

A phone-first, rotatable 3D map of the Creature Factory deck. Brief: `docs/assignments/VIZ-001.md`.

**Live:** https://cedh-production.up.railway.app/cloud

| File | What it is |
|---|---|
| `packages.json` | Package list and the tag rules that assign cards to packages |
| `fetch_labels.py` | Snapshots Scryfall Tagger tags and Commander Spellbook combos for the deck |
| `data/label_sources.json` | That snapshot |
| `build_layout.py` | Computes the 3D map from tournament lists (numpy, fixed seed) and saves it |
| `data/creature_factory.json` | The saved map. No player names or ids |
| `src/index.html`, `src/plan.js` | The page, and the planner that finds a hand's gameplan and tutor targets |
| `data/card_notes.json` | What each card does here, with sources |
| `data/primers.json` | Opening-hand advice and card notes for 16 commanders, in our words, each line with the primer author it came from |
| `data/discord.json` | What players say on Discord about Thrasios and Tymna: builds, opening hands, cards, how to beat four decks, and swaps to test. Our words, no names |
| `data/discord_results.json` | What tournament lists with those cards did, written by `build_talk.py` |
| `src/talk.js` | Shows both on the build, hand, pod, card, commander and Edit pages |
| `data/primer_hands.json`, `score_hands.js` | Hands that primer authors judged, and how often the planner agrees |
| `fetch_images.py`, `data/card_images.json` | Scryfall image links for the deck's own printings; the page loads them from Scryfall |
| `build_notes.py`, `CARD_NOTES.md` | Checks the notes and writes the readable version |
| `read_text.py` | Works out jobs from rules text alone, as a second opinion on the packages |
| `build_page.py` | Builds the page into `dist/cloud/` |
| `fetch_meta.py`, `data/meta.json` | The most played commanders on cedhstats and their top finishes |
| `build_cards.py`, `data/reps.json` | Card table, combos and tournament lists the page loads; picks one real list per commander |
| `fetch_mtgo.py`, `build_mtgo.py`, `packages_60.json`, `data/modern.json`, `data/legacy.json` | Modern and Legacy: event lists from Magic Online, deck names, shares, one real list per deck, card table and packages |
| `src/shape.js` | Reads a pasted decklist and builds its map, in the browser or in `build_decks.js` |
| `build_pods.py`, `data/pods.json` | Opponents for the mulligan pod: how often each commander sits down, average lists, wins by seat |
| `read_feedback.py`, `FEEDBACK.md`, `data/feedback_log.json` | Reads new card notes and mulligan ratings, how to act on them, and which are done |
| `fetch_stats.py`, `data/card_stats.json` | cedhstats' numbers for each card in the menu decks |
| `data/known_packages.json`, `build_stats.py` | Known cEDH packages, and how often and how well each commander does with them |
| `src/swaps.js`, `src/edit.js` | Grouping by statistic, swap math; the Cards and Edit tabs |
| `src/tryout.js` | Testing cards on the Edit tab: Shape, Avenues, Meta, and their stars on the map |
| `build_decks.js` | Builds the maps of the meta decks and of one more list per build |
| `pick_builds.py`, `data/build_lists.json` | One real tournament list for each build in `known_packages.json`, no players |
| `data/moxfield_lists.json` | Public Moxfield decks with a primer, sorted into builds, with their authors. The page opens them live through the site's server |
| `build_scores.py`, `data/ability_cards.json` | How much each card adds to a deck's ability scores and how it pulls toward turbo, midrange or slop, from its rules text and job. Our weights, for the owner to correct |
| `data/commanders.json` | The same for the most played commanders, set by hand, for the owner to correct |
| `build_rules.py`, `dist/cloud/data/rules.json.gz` | Which cards help or hurt each other, and what a card stops in other players' decks (`HITS`), from their rules text. One line per rule; `--show` prints what each one catches |
| `src/stars.js`, `closeTo` in `src/swaps.js` | Stars: cards outside the deck, just out from their package |
| `src/open.js` | Synergy, Works against and Opening pairs lines |
| `abilities.py`, `src/scores.js` | The scores: shape, size, and how results went with them. `build_stats.py` and `build_mtgo.py` write `scores.json.gz` for each format |
| `build_said.py`, `dist/cloud/data/said.json.gz` | Pairs of cards that several primer authors explain together, and cards that several of them write about and play |
| `pairs.py`, `dist/cloud/data/pairs.json.gz` | Cards that travel together and how lists holding both did. Written by `build_stats.py`; needs numpy. `hold_up` checks early pair results against later lists |
| `data/creature_factory_links.json` | The deck's lines, written by `build_decks.js` |
| `test_plan.js`, `test_decks.js`, `test_swaps.js` | Checks for the planner, every deck, the list reader, grouping, swaps and packages |

```
python3 viz/fetch_labels.py    # only when the deck or its labels should refresh
python3 viz/build_layout.py    # only when the map itself should change
python3 viz/build_page.py      # after any page edit
node viz/test_plan.js & node viz/test_decks.js

# refresh the meta decks, about once a month
python3 viz/fetch_meta.py 16                   # no pipe, takes about a minute
python3 viz/build_cards.py <bulk data folder>  # the three files named at its top
python3 viz/fetch_stats.py && python3 viz/build_stats.py  # about a minute, then a few seconds
python3 viz/pick_builds.py                     # one list per build, a few seconds
node viz/build_decks.js && python3 viz/build_page.py && node viz/test_swaps.js
```

## Formats

The tabs come from `FORMATS` in `src/index.html`. Each entry has its packages, decks, mulligan sizes, data folder and credits. A deck without `format` is cEDH.

Modern and Legacy data, about once a month and after every ban or big set:

```
git clone --depth 1 https://github.com/Badaro/MTGOFormatData <rules folder>
python3 viz/fetch_mtgo.py legacy <event cache> 2026-12        # months to read; repeat until it says all are in
python3 viz/build_mtgo.py legacy <event cache> <rules folder> <bulk data folder>
node viz/build_decks.js && python3 viz/build_page.py && node viz/test_decks.js
```

- `FORMATS` in `build_mtgo.py` holds the last change to each banned list. Use one event cache per format. Older events are dropped, because they describe a different format. Check https://magic.wizards.com/en/banned-restricted-list first.
- Magic Online publishes up to 32 lists per event, so a share is a share of those lists, not of everyone who entered.
- Its site is slow and sometimes answers with an empty page. The fetcher waits between requests and tries again. The cache holds player names, so it stays out of the repository.
- Deck names follow MTGOFormatData (MIT license). New decks can be unnamed until its maintainers add them.
- Sideboard cards are their own entries and package, and have no lines. In list files their number has 32768 added.
- Magic Online prints some licensed cards under other names. `data/mtgo_names.json` maps them, from Scryfall's `set:om1`.
- `stats.json.gz` holds, for each card in the whole format, how many lists play it and how many matches those won, with a 90% range worked out per player (`card_results`). Cards in fewer than 30 lists get no win rate. A range that reaches the average is shown as too close to call.
- No keep or ship call for Modern or Legacy yet: that needs a gameplan for each deck.

## Amulet Titan hands

`src/amulet.js` finds the earliest turn a hand casts its payoff (Primeval Titan, Cultivator Colossus, or a Scapeshift effect with Amulet or Spelunking and four lands, three with two Amulets). It tries every sequence of land drops and ramp through turn 4 using only the visible cards, then tries each library card as the next draw, then plays the hand out with random draws. The page runs it as a worker (`dist/cloud/amulet.js`), for any Modern list with Amulet of Vigor and Primeval Titan.

It leaves out opponents, cards drawn by Spelunking or Explore, and Lotus Field's extra mana. The random games choose a line knowing the draws, so they run high.

`data/amulet_guide.json` holds a few short quotes from Dom Harvey's *All About Amulet Titan*, each linked to its section. `node viz/test_amulet.js [guide.txt]` checks the calculator against the guide's worked hands, and the quotes word for word if you pass a saved copy of the text. The guide itself stays out of the repository.

## Updating the live page

Railway deploys the `commander-doubles-league` branch. Run `build_page.py`, copy `viz/dist/cloud/` to
`commander-doubles-web/public/cloud/` on a branch from it, and merge a pull request into it.

## Choices to review

- **Labels are derived for all 98 cards** from [Scryfall Tagger](https://scryfall.com/docs/tagger-tags)
  oracle tags, plus [Commander Spellbook](https://commanderspellbook.com) for combo pieces. They replace
  the repo's older role file here. One exception: Spellseeker is also in Oracle, per the deckbuild008 audit.
- **Lands are their own package**, with utility lands also listed under what they do.
- Cards with no matching tag (Abhorrent Oculus) fall to Toolbox.
- **Distance** is 75% played-together, 25% shared package. Pairs that only a few lists can speak to are
  discounted, so staples are placed mostly by package. Three dimensions cannot hold every distance
  (stress 0.25), so near and far are a guide.
- **Lists:** Thrasios/Tymna lists from TopDeck.gg, filtered by the DECKBUILD-008 census rules, without
  the owner's own lists, repeats of the same list by one player counted once.
- **Gameplans** use only the opening hand and tutor targets. See "Gameplans and tutors" for the choices to review.
- Emiel the Blessed is missing from `data/cards_cache/`; its cost and type (from Scryfall) sit in
  `packages.json`.

## Other decks

- **Meta decks** are the 16 commanders with the most entries on [cedhstats](https://cedhstats.org) over six
  months, in events of 16 or more players. Each is shown as one real list: of that commander's top finishes,
  the one sharing the most cards with the others. No player names are stored.
- **Imports** are a Moxfield link or pasted text. The map is built on the visitor's device and kept in its local storage. A linked deck is compared with its Moxfield page when opened, and rebuilt if the list changed (`src/moxfield.js`). The site's server asks Moxfield, using the user agent they issued, at most one request a second for the whole site. That key is a server setting and must never be in this repository or the page.
  A commander with fewer than 40 stored lists uses a sample of the whole field.
- **No keep or ship call** outside Thrasios and Tymna. Other decks have no engine ranking, so they show their
  best line only. The strengths used to choose that line are placeholders.
- **Sphere and explode:** every deck and overlay opens as one sphere. Explode moves the same cards into one cloud per
  package, area by card count. A single deck's sphere is its co-play map; an overlay's is an
  even sphere with one patch per package.
- **Lines** (`interactions` in `src/shape.js`): a package is a card's job, a line joins two cards. Six kinds, any mix, picked with the Lines button on the map (`lineMenu` in `src/edit.js`):
  - *Combos*, solid: some Commander Spellbook combo of two or three cards uses both. Bright if the deck holds the whole combo.
  - *Tutors*, dashed: what each tutor can get, read from its rules text by `finds()` in `build_cards.py` and matched by `gets()`.
    Mana and sacrifice costs are ignored. Fetch lands, Demonic Consultation and Tainted Pact are left out. Drawn as bands between
    packages, because single lines were unreadable. Tapping one tutor shows everything it gets. Tutors that get any card have lines
    only when tapped, to key cards (part of a whole combo in the deck).
  - *Played together*, *Rarely together*: worked out in the page from the stored lists (`together_`).
  - *Primers link these*: pairs that two or more primer authors explain in one sentence, from `said.json.gz`, built by `build_said.py`. Names and links to the authors only, none of their text.
  - *Synergy*, *Works against* (`ruled`): rules in `build_rules.py`, each with a sentence that says why. Among commanders with 300 lists or more, pairs that work against each other share lists less than chance (mean phi -0.07, and -0.31 for one-spell-a-turn cards), synergies a little more (0.04). Their strength is our judgment.
  - *Opening pairs* (`openers`): early mana and something worth casting early, when the two save a turn. Arithmetic with one land a turn that makes any color, not a keep or ship call. The menu says how many first hands hold one.
  - *Outside cards* (`advised`, `closeTo`): stars at 1.24 times the map's radius, over the package the card would be in under the current sorting, in its color, with a green ring for primers. Exploded they stand off the rim of its cloud. They turn, fade, filter and take taps like cards (`arrange`, `drawSky`). Up to eight cards that at least 30% of the closest lists play (30 lists, or a quarter of them, at least eight), and up to five that two or more primer authors play and write about. Lists are compared by shared cards, rare ones counting more. Five cards hidden from each of 1,631 later lists by players not seen before: twelve picks held 57% of them, the twelve most played held 46%. With *Swaps* on, a pink line joins a card to a star that lists pick instead of it. One deck at a time.
  - *Swaps*: rarely together and the same job. `standIns` finds the ones outside the deck (rings, and a block on the card's page); `across` joins two overlaid decks of one commander.
- **Testing a card** (`src/tryout.js`, Edit tab). The test is the list of swaps kept on the device. `spare` picks the first cut: same job, not locked core, not a combo piece if it can be helped.
  - *Shape*: scores and triangle before and after. A score counts as moved when its rank moves by .25 and its value by .15, because all scores shift a hair to keep the area.
  - *Avenues*: combos, synergies, clashes, the tutors that find it, and combos one card short.
  - *Meta*: `likeness` to each build and deck, a weighted cosine without lands. Below it, how many cards of each deck's average list the change holds back for good, and apart from that, what it can answer once. Counts, not win rates.
  - A deck laid over the map is what the test is compared with.
  - *Stands out*: not a line. The dozen cards whose share in this deck's lists is furthest above their share of all lists (`field` in `scores.json.gz`), by at least 25 points.
  - *Ways to win* (`wins`, `showWin`): every whole combo, the ones that end the game first. Tapping one lights its cards and the tutors that find them.
  - *Results with other cards*, on a card's page and no longer lines: from `pairs.json.gz`, built by `pairs.py` (`results_`). Both cards together against what each does alone; cards over 75% of lists play are left out. The page calls them weak clues: on the 16 biggest commanders the slope on later lists was 0.41 ± 0.07, but 0.15 ± 0.10 with new players only.
    Modern and Legacy do not offer them. `pairs_hold` in `build_mtgo.py` runs the test on every build. By the cEDH rules no pair has enough lists in either format,
    because lists of one deck are nearly alike. With much looser rules, what a pair did in the first 60% of lists says little about later ones: slope 0.58 ± 0.22 on 19 pairs
    in Modern, 0.01 ± 0.21 on 20 in Legacy, where 1 means it comes back in full. Only one pair, in Legacy, could be checked on new players.
    The same test on the 16 biggest cEDH decks gives 0.41 ± 0.07 on later lists and 0.15 ± 0.10 with new players, so those lines are clues at best.
  Modern and Legacy start on *Played together*, cEDH on *Combos* (`KINDS`).
  Exploded, lines run as a band between clouds and fan out inside them to each card. With an overlay, color is the deck and the pattern is the kind;
  choosing one deck's lines, or only the shared ones, makes color the kind again (`whose`).
  Commander lines (cards a commander's lists favor) were tried and removed at the owner's request; commanders stay as crowns.
- **Ability scores** (Scores tab, every format): in cEDH speed, lasting mana, protection, interaction, recovery, finding, cards. In 60-card formats speed, mana, answers, finding, cards, threats. They say what a deck does, never how well it finishes.
  - *A score* is a sum over the list (copies count, a commander counts as three cards), given as its place from 1 to 20 among the format's stored lists. Nothing is stretched. *Well-rounded* is their average; the chart's area is no measure, because it changes with the order of the corners.
  - *What a card does* comes from its rules text and from every function Scryfall's taggers give it. `ALSO` in `build_scores.py` counts second jobs, such as the cards Ragavan draws.
  - *Commanders* in decks with 40 lists or more have numbers and a sentence in `data/commanders.json`, set from their rules text, their Scryfall tags and primers, not from results. Cards put into play without paying count as mana. Others go by the rules for cards.
  - *Strength* (`strength` in `abilities.py`) is a number of its own: points per game next to the average deck, once the pilot and the field at each event are taken out. A list's result is deck + pilot + field + luck, and players who brought several decks tell deck and pilot apart. Few lists mean a pull toward average and a wide margin. Decks need 10 lists.
  - *What the scores suggest* (`pays`) adds up the scores by what stronger decks have more of. In December 2026: lasting mana, speed and finding more, cards less. On decks left out of the sum it matches strength at 0.44. It is left out where it does not hold (Modern, Legacy), and so is strength there, because the decks finish too alike.
    Fifteen more numbers, among them combos, mana value, staples, colors and lands, explained nothing that was left, so there are still seven scores. Cards goes with weaker results mostly through commanders whose job is drawing cards.
  Protection (`guard`) counts most what shuts opponents off on your turn, then stax, then hexproof and the like; a counterspell counts for little, as the owner asked. Interaction (`stops`) counts what gets in the way of the other players: counterspells and removal by how cheap they are, stax and pieces such as Opposition Agent most, and Silence. What only covers your own turn is not in it. The two scores correlate at 0.47 over all lists. Combo pieces were a score once and are not now: a count of them did not tell decks apart. The stored data has no game lengths, so speed is not a measured turn.
- **Turbo, midrange, slop** (Scores tab, cEDH only): every card pulls toward the corners it fits (`pull`), and `archOf` turns the sums into shares, with an average list in the middle. The owner's definitions: slop is close to control and turbo to aggro; midrange trades speed and the long game for resilience, protection and being hard to stop in the middle turns.
  Against primers whose authors name a type, a deck called turbo has the larger turbo share than one that is not 91% of the time, midrange 83%, slop against "control" 73%. Slop counts counterspells, engines and copies of them, not removal, as the owner put it.
  "Went with results" compares lists of one deck, all scores at once, pilots taken out, one standard deviation apart, with a 90% range. After changing a weight run `build_scores.py`, then `build_stats.py` and `build_mtgo.py`.
- **Looking inside** (`inspect`): exploded, tapping a cloud puts it large in the middle with the others in a ring.
- **Tapping** (`touch`, `back`): a card shows only its lines and their other ends. A line shows its two cards and what joins them (`showPair`). A band shows its
  whole fan (`showFan`), and one branch narrows it. Empty space steps back one level. Lines take taps within 18 px, and a card wins when both are close.
- **Less clutter**: cards, lines and names fade with depth in every view (`front`). Inside a package only the five nearest cards are named, and the packages around it lose their names. Zooming in names more cards one at a time, on the whole map those in this deck's combos first (`nearest`).
- **Line strength** (`force`): thickness and brightness say how strong the evidence is. Played together goes by phi, from .2 (weak) to .6. In the 16 menu decks, links of .5 and up almost always held in later events, .2 to .35 between 53% and 94% of the time. Primer links go by the number of authors, strong from five. Synergy, Works against and Opening pairs carry their own strength.
- **Slim rows** (phones): the format sits beside the deck name and opens into the row of formats. The package row shows marks and counts when its names do not fit, and the names while one is open (`slimRow`). While a finger turns the map, everything but the deck name and the tabs fades (`moving`).
- **Score shapes** in the deck menu come from `build_shapes.js`, run by `build_page.py`. It uses the page's own score code, so they match the Scores tab. The owner's and imported decks are scored in the browser.
- **Size on screen** (`measure`, `unit`): the sphere fits the stage from any side, so no card leaves the screen as it turns. Exploded, the clouds stay inside the width as they turn about the upright axis.
- **Double tap** explodes and goes back, like the icon in the corner. The first tap acts at once and the second undoes it, so single taps never wait.
- **Sheets** (`grab`, `slide`): the page opens on the map, with the panel down to its tabs. The panel and every dialog go down by pulling the handle or the content,
  by tapping outside, with Escape, or with the handle as a button. From 860 px the panel is a column beside the map and dialogs have a Close button.
- Credits close every panel (`credits`). The short how-to shows on the first visit only (`seen` in local storage). Reset view shows once the map was moved or zoomed.
- **Moving**: two fingers move, zoom and twist. One finger spins, in every view. The exploded view starts flat on; `depths()` gives the clouds depth, and it is drawn without perspective so cloud sizes stay honest. Mouse: shift or right drag moves.
- **Feedback and notes** (`record`): card notes and ratings of the hand guess wait in the browser's `outbox` until
  `POST /api/cloud/feedback` on the site confirms them. The table is `cloud_feedback`; the admin reads it at `/api/admin/cloud-feedback`.
- **Overlay** (`overlayDeck` in `src/shape.js`) compares two decks package by package. Each package has one cloud per
  deck, in the deck's color, sharing a center. Area is the number of cards; each card counts once, in its main package.
  Packages keep about the same spot in every overlay. Address: `/cloud#home+kraum-tymna`. Draw 7 always draws from the
  deck underneath.
- `fallback` tags in `packages.json` label staples like Dark Ritual. They never change Creature Factory.

## Gameplans and tutors

`src/plan.js` plays out turns 1 to 3 with colored mana, using only the cards in hand and what tutors
fetch, and keeps the best-graded engine or win. Strengths, expected turns, the grade table and the keep
cutoffs are the owner's, copied from `results/solo_baseline/` (file names are at the top of `plan.js`).
Owner's example: two lands, Vampiric Tutor and Smothering Tithe finds Mana Vault for a turn-two Tithe.
Dark Ritual works too, but is not in deck version 23.

My own choices, for the owner to review:

- Gleaming Splendor, The Queen of Dale, Lotho and The Cabbage Merchant are rated B. They are not in the owner's table.
- Abhorrent Oculus is rated A, expected turn 2. Oracle and Devoted Druid wins are rated S, expected turn 3.
- A plan drops one step with no backup, and four to six if it needs a land off the top.

Not modeled: opponents, seat, Gemstone Caverns starting in play, Chord of Calling, Sowing Mycospawn,
what Birthing Pod and Survival of the Fittest find once in play.

Not built yet: engine rankings for other decks, winning-list overlay.

Tournament data provided by [TopDeck.gg](https://topdeck.gg).

## Packages and swaps

- To add a package, add a line to `data/known_packages.json` and run `build_stats.py`. `needs` are the cards that define it, `extra` the ones that usually come along. The build stops if a name is not in the card table.
- A commander shows up under a package if at least 1% of its lists, and at least 3, hold every card in `needs`. Points per game with and without it needs 40 lists on each side.
- These are comparisons between players who chose differently, not experiments. The page says so wherever it shows them.
- Edits live in the browser's storage under the deck's id. They are trials only: nothing here saves or changes a deck. Real edits are made on Moxfield, and swaps already made there are cleared.
- `builds` in the same file are the ways to play each commander, with the rules explained in `builds_note`. They were found by clustering each commander's lists by the cards they share, then writing down the cards that separate the groups. Three commanders have none because their lists did not form steady groups. Check them again after a new set.
- `by` on a build is who named it: the owner, or a source and its address. Without it the name is ours, and the page says so.

## Primers

`data/primers.json` was written by hand on 2026-12-25 after reading about 175 public Moxfield primers. Write new lines in our own words and name the author. Never paste primer text.

`node viz/score_hands.js` compares the planner with 49 hands that primer authors judged. It agrees on 34. Of the 49, the authors keep 27, so the planner is better than a coin flip but not good enough to give verdicts. That is why decks other than the owner's show a line and the authors' advice, not keep or ship. Two rules taken from primers, "a plan on time needs a backup" and "a commander alone is not a plan", changed no verdict and were left out.

## What players say on Discord

- `data/discord.json` was written by hand on 2026-12-30 from a private export. Never add a name, a quote or a private list. A second value of 1 on a card means players disagree.
- These are opinions, so they do not feed the scores.
- `python3 viz/build_talk.py` measures each card there: lists with it against lists of the same build without it, with each pilot's other results taken out. Run it after changing the cards, the builds or the tournament data. The page build stops if the two files do not match.
- With about 50 cards tested, a few will look clear by luck.
