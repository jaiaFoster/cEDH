# Deck Shape (VIZ-001 mockup)

A phone-first, rotatable 3D map of the Creature Factory deck. Brief: `docs/assignments/VIZ-001.md`.

**Open it:** `viz/dist/deck-shape.html` is one self-contained file. Open it in any browser.

| File | What it is |
|---|---|
| `packages.json` | Package list, plus the 15 **proposed** labels awaiting owner approval |
| `build_layout.py` | Computes the 3D map from tournament lists (numpy, fixed seed) and saves it |
| `data/creature_factory.json` | The saved map. No player names or ids |
| `src/index.html`, `src/keep_rule.js` | The page and the rough keep rule |
| `build_page.py` | Inlines both into `dist/deck-shape.html` |
| `test_keep_rule.js` | Hand checks for the keep rule |

```
python3 viz/build_layout.py    # only when the map itself should change
python3 viz/build_page.py      # after any page edit
node viz/test_keep_rule.js
```

## Choices to review

- **Lands are their own package.** The role file files them under mana acceleration.
- **Protection is folded into Interaction.** Only Voice of Victory (proposed) would be left in it.
- **Distance** is 75% played-together, 25% shared package. Pairs that only a few lists can speak to are
  discounted, so staples are placed mostly by package. Three dimensions cannot hold every distance
  (stress 0.25), so near and far are a guide.
- **Lists:** Thrasios/Tymna lists from TopDeck.gg, filtered by the DECKBUILD-008 census rules, without
  the owner's own lists, repeats of the same list by one player counted once.
- **Keep rule** reads only the seven cards. Mox Amber is not counted; the payoff must be a nonland.
- Emiel the Blessed is missing from `data/cards_cache/`; its cost and type (from Scryfall) sit in
  `packages.json`.

Not built yet: other decks, paste-text import, winning-list overlay.

Tournament data provided by [TopDeck.gg](https://topdeck.gg).
