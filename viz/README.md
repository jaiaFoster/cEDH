# Deck Shape (VIZ-001 mockup)

A phone-first, rotatable 3D map of the Creature Factory deck. Brief: `docs/assignments/VIZ-001.md`.

**Live:** https://cedh-production.up.railway.app/cloud

**Offline:** `viz/dist/deck-shape.html` is one self-contained file. Open it in any browser.

| File | What it is |
|---|---|
| `packages.json` | Package list and the tag rules that assign cards to packages |
| `fetch_labels.py` | Snapshots Scryfall Tagger tags and Commander Spellbook combos for the deck |
| `data/label_sources.json` | That snapshot |
| `build_layout.py` | Computes the 3D map from tournament lists (numpy, fixed seed) and saves it |
| `data/creature_factory.json` | The saved map. No player names or ids |
| `src/index.html`, `src/keep_rule.js` | The page and the rough keep rule |
| `data/card_notes.json` | What each card does here, with sources |
| `fetch_images.py`, `data/card_images.json` | Scryfall image links for the deck's own printings; the page loads them from Scryfall |
| `build_notes.py`, `CARD_NOTES.md` | Checks the notes and writes the readable version |
| `read_text.py` | Works out jobs from rules text alone, as a second opinion on the packages |
| `build_page.py` | Builds `dist/deck-shape.html` and `dist/cloud/` (the live-site version) |
| `test_keep_rule.js` | Hand checks for the keep rule |

```
python3 viz/fetch_labels.py    # only when the deck or its labels should refresh
python3 viz/build_layout.py    # only when the map itself should change
python3 viz/build_page.py      # after any page edit
node viz/test_keep_rule.js
```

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
- **Keep rule** reads only the seven cards. Mox Amber is not counted; the payoff must be a nonland.
- Emiel the Blessed is missing from `data/cards_cache/`; its cost and type (from Scryfall) sit in
  `packages.json`.

## Next: hands with a plan (owner's request, 2026-12-23)

The keep rule only counts mana and payoffs. The owner wants every kept hand to have a gameplan, with
tutors aimed at the card that makes the hand work.

- Owner's example: two lands, Vampiric Tutor and Smothering Tithe is a turn-two Tithe. Vampiric on
  turn 1 finds Mana Vault. Turn 2: land, Vault with one land, then Tithe off Vault and the other land.
- The owner also named Dark Ritual as the target. It works the same way but is not in deck version 23.
- Needs colors in the mana search, each tutor's legal targets and timing, and a ranked list of payoffs.
- Start from the repo's own planner behind `results/solo_baseline/primer_mulligan_packet_v4.md`, which
  already names a best line and destination per hand.

Not built yet: other decks, paste-text import, winning-list overlay.

Tournament data provided by [TopDeck.gg](https://topdeck.gg).
