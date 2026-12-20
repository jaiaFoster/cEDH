# TNT-SLOP-001 reproduction

This is a tournament-list acquisition and observational inclusion study. It does not simulate gameplay or estimate card-caused win rates. The primary personal comparison is the frozen GitHub **Glacial Factory** snapshot, not the historical Creature Factory branch.

## Install

Python 3.12+; from the repository root:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r sim/analysis/tnt_slop_requirements.txt
```

Use that interpreter in the commands below, or an environment already providing the two dependencies. No API credentials are needed for the archived run. Never put credentials in configuration or cache files.

## Run from preserved inputs

```sh
python3 -m sim.ingestion.tnt_slop_acquire --config data/archetypes/tnt_slop_2026-12-20/config.json --offline
python3 -m sim.ingestion.deck_identity --config data/archetypes/tnt_slop_2026-12-20/config.json --offline
python3 -m sim.ingestion.tnt_slop_alternatives --config data/archetypes/tnt_slop_2026-12-20/config.json --offline
python3 -m sim.analysis.tnt_slop --config data/archetypes/tnt_slop_2026-12-20/config.json
python3 -m sim.analysis.report_tnt_slop --config data/archetypes/tnt_slop_2026-12-20/config.json
python3 -m sim.analysis.validate_tnt_slop --config data/archetypes/tnt_slop_2026-12-20/config.json
python3 -m unittest discover -s rules_tests/regression -p test_tnt_slop_dataset.py
```

The acquisition module checks the existing immutable TopDeck archive's hashes and uses cached public cEDHstats pages. The normalization module uses cached Scryfall responses and a frozen personal history file. Analysis/reporting require no network. All 23 focused regression tests use isolated synthetic fixtures; those fixtures never enter datasets.

To repeat with new dates or parameters, copy the config to a **new run path** and change its dates, dataset/results directories, reference ID if appropriate, personal frozen source/checksum, thresholds, staple threshold, and bootstrap controls. Run acquisition and normalization without `--offline` to populate the new caches. The annual public discovery window is clipped locally to the exact configured dates; do not use it to claim coverage for dates outside the site's retained annual history. Freeze a new reference once per new run. Never silently refresh an old run or overwrite a canonical deck source. The report's study-specific interpretations must be reviewed when dates, sources, or parameters change; numeric tables are rebuilt from stored measurements.

## Data layout

- `data/tournament_snapshots/tnt_slop_2026-12-20/`: annual and eligible discovery rows, complete raw registration contents, per-registration errors, exclusions, supplementary source probes, public Moxfield captures, and content-addressed HTTP gzip bodies.
- `data/decklists/tnt_slop_2026-12-20/`: Scryfall identity vocabulary, fixed CHUDS reference, frozen canonical Glacial comparison plus separately labeled live supplement, unique complete decks, enriched classified decks, and independently materialized cohort datasets. Each composition retains all appearances and original-name variants.
- This directory: full card statistics, complete canonical Glacial audit, omissions, temporal/pilot diagnostics, pairwise similarities, provenance, and the Markdown report.

The original TopDeck raw snapshot path and checksum are retained for every appearance. Existing snapshots are reused without modifying them. The new raw registration file also preserves displayed card names and provider IDs so future reclassification does not require acquisition again.

## Method details

- Primary overlap is multiset intersection / 98; strict requires 76, broad 69; broad includes strict and broad-only is 69–75. Commanders and non-mainboard cards never enter overlap or inclusion calculations.
- Printing-independent hashes use canonical Oracle-ID/quantity multisets. A source printing ID is retained for traceability. Scryfall names, front/back face names, flavor names, and verified provider Oracle IDs resolve aliases. Rules-text-equivalent functional reprints are **not** merged. Unknown identities fail closed.
- Nonland similarity excludes any card with a land face, including land MDFCs, and divides by the nonland reference count. Jaccard uses multiset union. Staple-adjusted similarity removes cards present in at least the configured overall T&T fraction, then uses the remaining reference count. Signature scores are descriptive and do not gate membership.
- Primary statistics weight each unique composition once. Registration statistics count every appearance. Equal-pilot statistics average a pilot's distinct observed versions, then average pilots. Current display-name changes are not treated as new identities.
- Recent windows are inclusive of the configured cutoff day and count each composition once if it appeared in that interval. A composition can appear in several overlapping intervals. Top-cut rates are inclusion among compositions with an observed top-cut appearance, not the probability of top-cutting with a card.
- Wilson 95% intervals are provided for card counts. All-time equal-pilot intervals are percentile bootstrap intervals (2,000 draws, seed 20261220). Pilot-window intervals are explicitly unavailable. These uncertainties do not correct nonrandom acquisition or historical missingness.
- CSV `_pct` fields use 0–100. JSON `fraction` and `ci95` arrays use 0–1, including CI arrays embedded in wide CSVs. Blank CSV values / JSON null mean unavailable; they are not 0%. Long CSV includes count/denominator/interval details for every cohort, window, and weighting.
- Lift is Slop / overall observed T&T, with the Slop cohort included in the overall comparator. Fisher/BH scans instead compare broad versus outside; they remain exploratory and pilot dependence is not removed by those tests.
- Explicit casual/budget/precon/test labels are excluded through the visible configurable event regex. Valid excluded lists remain stored. Structural Monolith, Turbo, Reanimation, Tree Farm, and Creature Toolbox flags invite review; they do not change the requested similarity-based cohorts.

## Limits and source access

The target of 100 unique broad lists is exceeded. The full six-month source population is **not** exhausted/retrieved: 174 registrations have unresolved historical contents, predominantly June/July. All are logged. Do not assign them an archetype, infer their cards, or count them in cohort denominators.

Public cEDHstats HTML is allowed and throttled at 2.1 seconds; blocked API/autocomplete routes are not used. HTTP 401/403 is never retried; 429/5xx uses bounded backoff and Retry-After. Long Retry-After responses defer acquisition rather than retrying early. Cache failures are retained and need deliberate operator review before a new run. Spellbinder's API/plain-text crawl restrictions are respected; only public HTML was probed. MTGContent's documented latest-player result was not substituted for an unmatched older event. No paywall, authentication, or access control is bypassed.

The fixed November-modified anchor creates retrospective/reference bias. The broad threshold admits related architectures. Inclusion is not a causal measure of card quality. No source percentages or candidate registrations are substituted for missing validated decks.

Canonical v53 Glacial contains 99 maindeck cards; the live v59 supplement contains 98. The former is used for the requested main comparison. Canonical considering-board status is unknown; live maybeboard status is separately labeled. No canonical snapshot or live deck is changed.

Tournament data attribution: [cEDHstats](https://cedhstats.org), [TopDeck.gg](https://topdeck.gg). Card identity: [Scryfall](https://scryfall.com). Public reference and supplemental personal captures: [Moxfield](https://moxfield.com).
