# T&T CHUDS / Slop acquisition and Glacial Factory audit

**Target met: 402 unique broad-cohort lists, including 231 strict lists.** These are complete, validated 98-card maindecks with two verified commanders, deduplicated by Oracle composition. Cohort membership follows the requested overlap thresholds; it is not a manual certification that every admitted deck plays identically.

The population is 627 eligible unique T&T lists from 717 registrations and 403 pilots. The source window is **2026-06-20 through 2026-12-20**, inclusive, tournaments with at least 32 participants, with no placement minimum. **June and July compositions remain missing.** This is a substantial source bias, not an exhausted complete six-month census.

Glacial Factory's **canonical v53**, modified 2026-12-18T17:26:08.403Z, has **99 + 2 = 101 cards**. The separately fetched live **v59** has **98 + 2 = 100**. Its changes are: added **Commandeer**; removed **Flare of Denial; Tataru Taru**. The live list is already at 100. No additional cut follows from the earlier 102-card report. All primary personal comparisons below use the GitHub canonical snapshot, as requested; no decklist was modified.

## Acquisition and validation

| Stage | Count |
| --- | --- |
| All paginated annual discovery rows (before date filter) | 1602 |
| Registrations in requested window, event size ≥32 | 892 |
| Complete registered deck contents retrieved | 718 |
| Unresolved full-list extraction | 174 |
| Invalid retrieved decklists | 0 |
| Explicit budget-event registration excluded | 1 |
| Personal Glacial registrations excluded | 0 |
| Eligible validated registrations | 717 |
| Repeated-composition registrations deduplicated | 90 |
| Unique eligible T&T compositions | 627 |
| Unique eligible pilots | 403 |

| Cohort | Shared cards required | Unique decks | Registrations | Pilots |
| --- | --- | --- | --- | --- |
| Strict CHUDS Slop | 76–98 | 231 | 271 | 156 |
| Broad Slop (includes strict) | 69–98 | 402 | 467 | 270 |
| Broad-only Slop | 69–75 | 171 | 196 | 126 |
| Outside cohort | ≤68 | 225 | 250 | 155 |

Broad includes strict; broad-only is disjoint. Pilot counts overlap across cohorts. Repeated appearances are retained but do not inflate the primary unique-composition percentages.

Primary discovery is [cEDHstats public decklist search](https://cedhstats.org/decklists?commander_id=16&min_players=32&period=1y&sort=date). The frontend is server-rendered HTML with HTMX forms, ordinary GET pagination, and external individual-deck links. Thirty-three annual pages were captured, then clipped locally to the exact requested calendar window. This avoids assuming that the site's `6m` means six calendar months. No card filter, pilot filter, signature requirement, or placement cutoff was used.

The site's robots file allows these pages, specifies a two-second crawl delay, and disallows API routes. The acquisition code uses a 2.1-second delay, content-addressed gzip caching, bounded transient retries, and no retries of access denials. It never accesses the disallowed API or autocomplete routes. Cache metadata records URLs, timestamps, HTTP status, and SHA-256 values.

Complete registered contents come from the repository's immutable [TopDeck.gg](https://topdeck.gg) raw tournament snapshots, joined by event and stable player ID. Each raw snapshot checksum is verified. Date and participant count are confirmed against the registration source; source disagreements remain visible. One explicitly budget-labeled event is excluded from cEDH statistics, but its valid deck remains preserved. Neither a profile's current deck nor an aggregate commander percentage is accepted as an event decklist.

| Month | Discovered registrations | Complete contents retrieved |
| --- | --- | --- |
| 2026-06 | 42 | 0 |
| 2026-07 | 130 | 0 |
| 2026-08 | 198 | 198 |
| 2026-09 | 119 | 119 |
| 2026-10 | 171 | 171 |
| 2026-11 | 140 | 138 |
| 2026-12 | 92 | 92 |

The 174 unresolved registrations are principally absent June/July archive events, plus two November registrations. They have **no inferred card lists or inclusion percentages**. They are listed individually in the acquisition error log. Complementary methods were investigated:

| Alternative | Observed outcome |
| --- | --- |
| topdeck_public | {'url': 'https://topdeck.gg/deck/summer-classic-3/mf8RjdotXVTyUOXG5IenUp8DPFs1', 'status': 403, 'retrieved_at': '2026-12-20T19:21:26.200648Z', 'reason': 'HTTP Error 403: Forbidden'} |
| spellbinder_event | {'url': 'https://www.spellbinder.gg/events/summer-classic-3', 'status': 429, 'retrieved_at': '2026-12-20T19:21:34.724397Z', 'reason': 'HTTP Error 429: Too Many Requests'} |
| mtgcontent_documented_api | 200 |

The public TopDeck route returned 403; no API credential was available locally. Spellbinder returned 429 after bounded, delayed attempts. MTGContent's documented public latest-player API returned a November Nick Fury deck for the sampled missing July T&T pilot, so it was not substituted. These are access/coverage limits, not proof that the source population is exhausted. Moxfield was accessible for the exact CHUDS reference and personal supplemental snapshot, but a mutable current list cannot establish an older registered composition.

## Identity and classification

The anchor is the exact requested [CHUDS reference](https://moxfield.com/decks/nbsm-nQqKUKZ3OSD8RdL2Q), retrieved as a complete 98-card mainboard, version 1, modified 2026-11-26T05:59:32.883Z. Its mainboard alone is used; its sideboard and maybeboard are excluded. Anchor hash: `d56a0cc5b9d2235b3f372ed35433999b4c6b8527631e18eb67b547ce8bb55bce`. Glacial Factory is never used as the classification anchor.

Primary similarity is `sum(min(candidate quantity, reference quantity)) / 98`, commanders excluded. Strict is at least **76 shared cards**; broad is at least **69**; broad-only is **69–75**. No secondary metric changes membership.

The preserved secondary metrics are reference-normalized nonland overlap, multiset Jaccard overlap, overlap after removing ubiquitous staples, signature package scores, and pairwise broad-cohort overlap. For the nonland metric, cards with any land face are excluded, including land MDFCs. Ubiquitous means at least 90% of the observed overall T&T population (49 cards); the remaining anchor count is the denominator. Signature scores cover all 19 requested cards in their five packages, with counts and denominators visible. They are diagnostic, never entry requirements.

Scryfall's current Oracle IDs normalize printing choices, full/front-face MDFC names, flavor reskins, and verified provider Oracle IDs. Displayed names and original provider IDs remain in the raw registration dataset and per-deck name variants. Ordinary functional reprints remain distinct; identical rules text alone is never enough to merge cards. Deck hashes are SHA-256 over sorted Oracle-ID/quantity multisets for mainboard and commanders. Validation requires exactly 98 mainboard cards, the exact commander pair, positive integral quantities, no commanders duplicated in mainboard, singleton compliance (with explicit basic/name-rule exceptions), and WUBG color identity. Every observed tournament card was also checked to have Commander-legal status in the captured Scryfall data. Current legality is not silently projected backward as a historical ban-list study.

The canonical oversized Glacial list is explicitly tagged **comparison only** and is never admitted to the tournament population. Canonical and live Glacial composition hashes and traceable source URLs are excluded if encountered; no qualifying registration matched them in this run. Glacial Factory and the historical Creature Factory branch remain separate.

![Distribution of reference overlap](similarity_distribution.svg)

The broad cohort is heterogeneous. **93** broad decks carry at least one structural review flag:

| Structural review flag | Strict decks | Broad decks |
| --- | --- | --- |
| Creature toolbox package | 1 | 13 |
| Monolith package | 13 | 29 |
| Reanimation package | 1 | 6 |
| Tree Farm markers | 1 | 26 |
| Turbo markers | 4 | 22 |

Flags may overlap and indicate packages rather than proven archetype labels. They do not expel a deck that meets the primary rule. This directly shows that the thresholds admit Monolith, Turbo, Reanimation, Tree Farm, and Creature Toolbox variants. Manual review candidates, exact compositions, and secondary scores are supplied. The current November anchor applied retrospectively also creates look-ahead/reference-selection bias.

All **80,601** broad-cohort pairs are preserved. Pairwise shared-card similarity ranges from 56.1% to 99.0%, median 75.5%. Two decks both qualifying against the anchor can therefore differ substantially from each other.

## Statistical definitions

The default is **one normalized composition, one vote**, even if several pilots used it. Registration weighting counts every validated appearance. Equal-pilot weighting gives each stable pilot ID one vote and averages their distinct observed versions within the cohort/window before averaging pilots. Display-name changes do not create new pilots; different provider accounts are not guessed to be the same person.

Every cohort is calculated separately, including strict, broad, broad-only, outside, and overall. Recent 30/60/90-day windows include the cutoff day and count a composition once if it appeared in that window. Top-cut inclusion counts unique compositions with at least one explicitly recorded top-cut appearance; it is not a card's probability of making top cut. Unknown/no-cut metadata is not invented. All denominators are stored.

Wilson 95% intervals accompany deck and registration proportions. Equal-pilot all-time intervals use a 2,000-resample pilot bootstrap, seed 20261220. Other pilot-window estimates are point estimates and are labeled without fabricated intervals. Lift is Slop inclusion divided by **overall observed T&T** inclusion, and differences are percentage points. Overall includes Slop, so the lift comparator is nested. Exploratory Fisher tests compare broad against outside instead, with Benjamini–Hochberg adjustment across the card scan. Neither test removes selection bias or pilot dependence. Counts with zero denominators are unavailable, never zero percent.

These are observational card-selection statistics. Source missingness, repeated pilots, anchor selection, temporal confounding, and strategically mixed cohorts limit generalization. No win-rate, causal card-strength, or automatic cut claim is made.

## Distinctive broad-cohort cards

Cards below have at least 20% broad inclusion and are sorted by percentage-point enrichment over observed T&T. The minimum support filter is for this display only.

| Card | Broad Slop | Overall T&T | Difference | Lift |
| --- | --- | --- | --- | --- |
| Clever Impersonator | 281/402 (69.9%) | 301/627 (48.0%) | +21.9 pp | 1.46× |
| Commandeer | 241/402 (60.0%) | 257/627 (41.0%) | +19.0 pp | 1.46× |
| Flash Photography | 294/402 (73.1%) | 346/627 (55.2%) | +18.0 pp | 1.33× |
| Copy Enchantment | 219/402 (54.5%) | 231/627 (36.8%) | +17.6 pp | 1.48× |
| Misdirection | 239/402 (59.5%) | 263/627 (41.9%) | +17.5 pp | 1.42× |
| Tataru Taru | 282/402 (70.1%) | 332/627 (53.0%) | +17.2 pp | 1.32× |
| High Fae Trickster | 302/402 (75.1%) | 368/627 (58.7%) | +16.4 pp | 1.28× |
| Mirrormade | 200/402 (49.8%) | 216/627 (34.4%) | +15.3 pp | 1.44× |
| Orim's Chant | 292/402 (72.6%) | 365/627 (58.2%) | +14.4 pp | 1.25× |
| Teferi, Mage of Zhalfir | 169/402 (42.0%) | 177/627 (28.2%) | +13.8 pp | 1.49× |
| Volatile Stormdrake | 229/402 (57.0%) | 271/627 (43.2%) | +13.7 pp | 1.32× |
| Gilded Drake | 204/402 (50.7%) | 235/627 (37.5%) | +13.3 pp | 1.35× |
| Subtlety | 157/402 (39.1%) | 163/627 (26.0%) | +13.1 pp | 1.50× |
| Emergence Zone | 367/402 (91.3%) | 492/627 (78.5%) | +12.8 pp | 1.16× |
| Endurance | 247/402 (61.4%) | 306/627 (48.8%) | +12.6 pp | 1.26× |

## Focus-card findings

| Card | Strict | Strict 95% Wilson CI | Broad | Overall T&T | Recent 30d strict | Strict class |
| --- | --- | --- | --- | --- | --- | --- |
| Survival of the Fittest | 143/231 (61.9%) | 55.5–67.9% | 223/402 (55.5%) | 313/627 (49.9%) | 22/60 (36.7%) | Preferred inclusion |
| Notion Thief | 1/231 (0.4%) | 0.1–2.4% | 2/402 (0.5%) | 3/627 (0.5%) | 0/60 (0.0%) | Experimental |
| Commandeer | 204/231 (88.3%) | 83.5–91.8% | 241/402 (60.0%) | 257/627 (41.0%) | 53/60 (88.3%) | Archetype standard |
| Heartwood Storyteller | 3/231 (1.3%) | 0.4–3.7% | 7/402 (1.7%) | 11/627 (1.8%) | 1/60 (1.7%) | Experimental |
| Flare of Denial | 11/231 (4.8%) | 2.7–8.3% | 48/402 (11.9%) | 98/627 (15.6%) | 2/60 (3.3%) | Experimental |
| Delighted Halfling | 50/231 (21.6%) | 16.8–27.4% | 152/402 (37.8%) | 304/627 (48.5%) | 16/60 (26.7%) | Flex choice |
| Into the Flood Maw | 32/231 (13.9%) | 10.0–18.9% | 79/402 (19.7%) | 138/627 (22.0%) | 11/60 (18.3%) | Spice |
| Deathrite Shaman | 223/231 (96.5%) | 93.3–98.2% | 348/402 (86.6%) | 520/627 (82.9%) | 59/60 (98.3%) | Locked core |
| Force of Vigor | 105/231 (45.5%) | 39.2–51.9% | 117/402 (29.1%) | 141/627 (22.5%) | 22/60 (36.7%) | Contested slot |
| King T'Challa // Black Panther, Hope Enduring | 107/231 (46.3%) | 40.0–52.8% | 142/402 (35.3%) | 165/627 (26.3%) | 32/60 (53.3%) | Contested slot |
| Faerie Mastermind | 228/231 (98.7%) | 96.3–99.6% | 388/402 (96.5%) | 541/627 (86.3%) | 60/60 (100.0%) | Locked core |
| Endurance | 202/231 (87.4%) | 82.6–91.1% | 247/402 (61.4%) | 306/627 (48.8%) | 51/60 (85.0%) | Archetype standard |
| Daze | 50/231 (21.6%) | 16.8–27.4% | 50/402 (12.4%) | 53/627 (8.5%) | 11/60 (18.3%) | Flex choice |

**Survival of the Fittest:** observed strict inclusion declines from 143/231 (61.9%) over the captured population to 22/60 (36.7%) in the last 30 days. Recent equal-pilot inclusion is 36.1% across 54 pilots, so the current cross-sectional omission is not just one pilot's many registrations. However, matched-pilot changes are small and uncertain:

| Card / cohort | Matched pilots | Added | Dropped | Kept | Absent both | Exact paired p |
| --- | --- | --- | --- | --- | --- | --- |
| Survival of the Fittest / strict | 16 | 0 | 2 | 7 | 7 | 0.5 |
| Notion Thief / strict | 16 | 0 | 0 | 0 | 16 | 1 |
| Survival of the Fittest / broad | 25 | 1 | 2 | 11 | 11 | 1 |
| Notion Thief / broad | 25 | 0 | 0 | 0 | 25 | 1 |

The strict paired comparison has two drops and no adds among 16 matched pilots (exact p=0.5); broad has two drops and one add among 25. This supports a descriptive recent decline in this retrieved sample, but does not establish a population-wide within-pilot abandonment trend. Missing June/July data prevents a sound full-six-month historical conclusion. Current omission is compatible with both individual preference and a changed mix of pilots/builds.

**Notion Thief:** 2/402 (0.5%) broad inclusion and 1/254 (0.4%) in the last 90 days. There is no observed recent adoption signal here. It remains an experimental reactive-midrange hypothesis; this dataset cannot establish its viability or causal performance.

**Commandeer, Faerie Mastermind, and Endurance:** all have strong strict-cohort representation. Commandeer is absent only from canonical v53; the captured live v59 has already added it. Faerie Mastermind is nearly universal in strict and broad cohorts. Endurance is an archetype standard in strict lists. These observations explain peer norms rather than proving card quality.

**Deathrite Shaman / Delighted Halfling:** the peer-preference gap is large, but mana-color needs, restrictions, graveyard access, and the rest of the engine determine whether the modal choice suits Glacial Factory. Inclusion frequency does not establish an interchangeable replacement or quantify its mana reliability.

**Heartwood Storyteller, Flare of Denial, Into the Flood Maw, and Daze:** these are relatively unusual choices under the strict reference rule. Heartwood is particularly rare. Flare has already left the live list. They merit role-specific testing, not automatic deletion. Force of Vigor and King T'Challa occupy contested strict slots; neither is an obligatory peer staple.

## Canonical Glacial Factory comparison

Every one of the 99 canonical maindeck cards has strict, broad, broad-only, overall, pilot-weighted, recent, and top-cut statistics. The complete CSV/JSON and the fully sorted Markdown audit are linked below. This excerpt is sorted by lowest strict inclusion:

| Canonical card | Strict inclusion | Broad inclusion | Still in live v59? |
| --- | --- | --- | --- |
| Heartwood Storyteller | 3/231 (1.3%) | 1.7% | True |
| Flare of Denial | 11/231 (4.8%) | 11.9% | False |
| Into the Flood Maw | 32/231 (13.9%) | 19.7% | True |
| Daze | 50/231 (21.6%) | 12.4% | True |
| Delighted Halfling | 50/231 (21.6%) | 37.8% | True |
| Culling Ritual | 53/231 (22.9%) | 34.1% | True |
| Snapback | 61/231 (26.4%) | 18.9% | True |
| Opposition Agent | 92/231 (39.8%) | 31.1% | True |
| Dispel | 104/231 (45.0%) | 27.6% | True |
| King T'Challa // Black Panther, Hope Enduring | 107/231 (46.3%) | 35.3% | True |
| Beseech the Mirror | 129/231 (55.8%) | 36.3% | True |
| Sink into Stupor // Soporific Springs | 137/231 (59.3%) | 36.6% | True |
| City of Traitors | 145/231 (62.8%) | 40.0% | True |
| Subtlety | 148/231 (64.1%) | 39.1% | True |
| Green Sun's Zenith | 161/231 (69.7%) | 60.2% | True |

Highest strict-inclusion omissions from canonical v53:

| Absent from canonical v53 | Strict | Broad | Already in live v59? |
| --- | --- | --- | --- |
| Deathrite Shaman | 96.5% | 86.6% | False |
| Commandeer | 88.3% | 60.0% | True |
| Wan Shi Tong, Librarian | 64.5% | 49.5% | False |
| Survival of the Fittest | 61.9% | 55.5% | False |
| Swift Reconfiguration | 45.9% | 64.9% | False |
| Force of Vigor | 45.5% | 29.1% | False |
| Thassa's Oracle | 45.0% | 55.0% | False |
| Tainted Pact | 40.7% | 52.0% | False |
| Noxious Revival | 38.5% | 27.4% | False |
| Demonic Consultation | 36.4% | 42.5% | False |
| Training Grounds | 33.3% | 49.5% | False |
| Biomancer's Familiar | 30.7% | 45.3% | False |
| Enduring Vitality | 28.6% | 47.5% | False |
| Wooded Foothills | 25.5% | 26.4% | False |
| Talon Gates of Madara | 23.8% | 45.3% | False |

At the 80% high-inclusion threshold, the canonical omissions are Deathrite Shaman and Commandeer. Commandeer is already present in live v59. The full omission CSV retains lower-frequency alternatives as well.

Canonical considering-board status is **unknown**, because that repository snapshot did not capture it. A separately labeled live v59 maybeboard (70 cards) is available as supplemental status. Its cards do not enter any mainboard count, similarity, or inclusion numerator.

Further investigation priorities: test Heartwood's asymmetric practical value in this build; compare Survival's access/floor against its actual replacement; audit Deathrite versus the retained mana creature in real color/graveyard states; and treat Notion Thief as a small experimental trial rather than an emerging standard. The live deck already contains 98 maindeck cards. No deck changes are applied or required by this frequency study.

## Reproduction and artifacts

Base repository commit: `e8cc4f763c9daf63d4225d254623fed0644f98a2`. Inputs, code hashes, runtime versions, bootstrap seed, and source checksums are in [provenance.json](provenance.json). The delivery commit is identified by Git history for this research branch.

```sh
python3 -m sim.ingestion.tnt_slop_acquire --config data/archetypes/tnt_slop_2026-12-20/config.json --offline
python3 -m sim.ingestion.deck_identity --config data/archetypes/tnt_slop_2026-12-20/config.json --offline
python3 -m sim.analysis.tnt_slop --config data/archetypes/tnt_slop_2026-12-20/config.json
python3 -m sim.analysis.report_tnt_slop --config data/archetypes/tnt_slop_2026-12-20/config.json
python3 -m unittest discover -s rules_tests/regression -p test_tnt_slop_dataset.py
```

- [Full normalized unique decks](../../../data/decklists/tnt_slop_2026-12-20/unique_decks.json), [classified decks](../../../data/decklists/tnt_slop_2026-12-20/classified_decks.json), [strict cohort](../../../data/decklists/tnt_slop_2026-12-20/strict_cohort.json), [broad cohort](../../../data/decklists/tnt_slop_2026-12-20/broad_cohort.json), [outside comparison](../../../data/decklists/tnt_slop_2026-12-20/outside_cohort.json).
- [Raw registered contents](../../../data/tournament_snapshots/tnt_slop_2026-12-20/registered_contents_raw.json), [discovered registrations](../../../data/tournament_snapshots/tnt_slop_2026-12-20/discovery_eligible.json), [HTTP/raw cache](../../../data/tournament_snapshots/tnt_slop_2026-12-20/http/http_index.json).
- [All-card inclusion CSV](card_inclusion.csv), [JSON](card_inclusion.json), [long table of all weighting/window estimates](card_inclusion_long.csv).
- [Complete Glacial comparison](glacial_factory_comparison.csv), [all 99 sorted choices](glacial_factory_unusual.md), [high-inclusion omissions](high_inclusion_omissions.md), [all omissions](glacial_factory_omissions.csv).
- [Focus trends](focus_trends.json), [ambiguous archetype reviews](archetype_review.csv), [all pairwise broad similarities](pairwise_broad_similarity.csv.gz).
- [Acquisition errors](../../../data/tournament_snapshots/tnt_slop_2026-12-20/acquisition_errors.json), [validation errors](../../../data/tournament_snapshots/tnt_slop_2026-12-20/validation_errors.json), [complementary source audit](../../../data/tournament_snapshots/tnt_slop_2026-12-20/alternative_source_audit.json), [README](README.md).
