# Day 2 - 2026-12-09

## Goal for today

1. Re-verify Day 1 after applying the Day 1 fix-up (500 kg/m³ density, `large_weight_stress.json`, raw file safety + SHA-256 checksums, and docs).
2. Implement Day 2: Extreme-Point first-fit baseline and meta-baseline (`src/baseline.py`), upper-bound and support metrics (`src/metrics.py`), interactive 3D Plotly visualisation (`src/viz.py`), experiment runner (`scripts/run_baseline.py`), and Day 2 tests.

## What I built (files created/changed, one line each)

- `src/dataset.py`, `scripts/build_datasets.py`, `scripts/download_data.py`, `data/raw/CHECKSUMS.txt`, `data/raw/SOURCE.md` — Day 1 fix-up: added `density_kg_m3=500.0`, generated `large_weight_stress.json` (`12,000 kg` payload), removed `--force` overwrite path, and added SHA-256 checksums.
- `src/baseline.py` — Deterministic Extreme-Point first-fit heuristic (`pack_extreme_point`, `pack_meta_baseline`) with `volume`, `linf`, `l1`, `l2` sort rules, EP projection, and optional `min_support`.
- `src/metrics.py` — `volume_upper_bound_pct`, `weight_upper_bound_pct`, `upper_bound_pct`, `support_ratio`, and `summarise`.
- `src/viz.py` — Plotly 3D `plot_packing` rendering container wireframe, semi-transparent coloured boxes, dark outlines, centred IDs, hover specs, and annotation subtitle.
- `scripts/run_baseline.py` — Multi-repeat experiment runner verifying determinism and feasibility, writing `experiments/results/baseline_results.csv` and `experiments/figures/baseline_<instance>.html`.
- `tests/test_baseline.py`, `tests/test_metrics.py`, `tests/test_viz.py`, `tests/test_dataset.py` — Added Day 1 fix-up checks and Day 2 baseline/metrics/viz tests (45 tests total).
- `requirements.txt`, `docs/decisions.md`, `docs/references.md`, `docs/daily_log/DAY_01.md`, `README.md` — Added `plotly==7.2.0` (`narwhals==2.31.0`), recorded Day 2 design decisions and references, and updated run commands.

## Commands I ran

- `.\.venv\Scripts\python.exe scripts/download_data.py`
- `.\.venv\Scripts\python.exe scripts/build_datasets.py`
- `.\.venv\Scripts\python.exe -m pytest -v`
- `.\.venv\Scripts\python.exe -m scripts.run_baseline --instances data/processed/*.json --rules volume linf l1 l2 --repeats 5`

## Results (numbers, test outcomes, tables)

### Part A Re-verification Summary (Day 1 Fix-up)
- **A1 (`pytest`):** PASS — `19 passed in 0.94s` before Part B; `45 passed in 1.99s` after Part B.
- **A4 (Density rule):** PASS — `max |weight_kg - volume_m3 * 500| = 0.000000000` across all 4 processed JSONs; `density_kg_m3: 500.0` and `max_payload_kg` recorded in provenance; box IDs and dims identical before vs after (`small`: `19,860.12 kg`, `medium`: `19,899.46 kg`, `large`: `19,827.65 kg`).
- **A5 (Datasets + stress case):** PASS — `large_weight_stress.json` created with identical boxes to `large.json` and `max_payload_kg = 12,000.0 kg` (weight upper bound `12,000 / 500 = 24.0 m³ = 72.43%` of `33.1373 m³`).
- **A7 (Raw data safety):** PASS — `--force` removed; exclusive file creation `'x'` + existence guard; `data/raw/CHECKSUMS.txt` matches all 7 `wtpack*.txt` files.
- **A8 (Docs):** PASS — `docs/decisions.md` updated with `500 kg/m³` cube-out rationale (`~655 kg/m³` break-even), `docs/references.md` created, and `## Fix-up` appended to `docs/daily_log/DAY_01.md`.

### Day 2 Baseline Results (`repeats = 5`, deterministic, 0 feasibility violations)

| Instance | Method | Sort rule | Packed | Util % | UB % | Gap % | Weight (kg) | Support mean / min | Min runtime (s) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| `small` | `ep_volume` | `volume` | 5/10 | 61.35 | 100.00 | 38.65 | 10164.3 | 1.000 / 1.000 | 0.00090 |
| `small` | `ep_linf` | `linf` | 4/10 | 30.52 | 100.00 | 69.48 | 5057.3 | 0.664 / 0.328 | 0.00137 |
| `small` | `ep_l1` | `l1` | 5/10 | 61.35 | 100.00 | 38.65 | 10164.3 | 1.000 / 1.000 | 0.00086 |
| `small` | `ep_l2` | `l2` | 6/10 | 51.20 | 100.00 | 48.80 | 8483.0 | 0.995 / 0.970 | 0.00137 |
| `small` | `meta` | `best:volume` | 5/10 | **61.35** | 100.00 | 38.65 | 10164.3 | 1.000 / 1.000 | 0.00448 |
| `medium` | `ep_volume` | `volume` | 7/15 | 60.33 | 100.00 | 39.67 | 9995.6 | 0.948 / 0.635 | 0.00170 |
| `medium` | `ep_linf` | `linf` | 8/15 | 69.82 | 100.00 | 30.18 | 11568.4 | 0.985 / 0.881 | 0.00223 |
| `medium` | `ep_l1` | `l1` | 8/15 | 69.82 | 100.00 | 30.18 | 11568.4 | 0.985 / 0.881 | 0.00220 |
| `medium` | `ep_l2` | `l2` | 8/15 | 69.82 | 100.00 | 30.18 | 11568.4 | 0.985 / 0.881 | 0.00219 |
| `medium` | `meta` | `best:linf` | 8/15 | **69.82** | 100.00 | 30.18 | 11568.4 | 0.985 / 0.881 | 0.00881 |
| `large` | `ep_volume` | `volume` | 13/20 | 71.08 | 100.00 | 28.92 | 11776.2 | 0.997 / 0.962 | 0.00542 |
| `large` | `ep_linf` | `linf` | 13/20 | 72.81 | 100.00 | 27.19 | 12063.5 | 0.860 / 0.000 | 0.00676 |
| `large` | `ep_l1` | `l1` | 13/20 | 70.34 | 100.00 | 29.66 | 11654.7 | 0.978 / 0.853 | 0.00585 |
| `large` | `ep_l2` | `l2` | 13/20 | 74.50 | 100.00 | 25.50 | 12343.0 | 0.872 / 0.000 | 0.00660 |
| `large` | `meta` | `best:l2` | 13/20 | **74.50** | 100.00 | 25.50 | 12343.0 | 0.872 / 0.000 | 0.02697 |
| `large_weight_stress` | `ep_volume` | `volume` | 13/20 | 71.08 | 72.43 | 1.35 | 11776.2 | 0.997 / 0.962 | 0.00625 |
| `large_weight_stress` | `ep_linf` | `linf` | 12/20 | 72.35 | 72.43 | 0.08 | 11987.6 | 0.849 / 0.000 | 0.00457 |
| `large_weight_stress` | `ep_l1` | `l1` | 13/20 | 70.34 | 72.43 | 2.08 | 11654.7 | 0.978 / 0.853 | 0.00653 |
| `large_weight_stress` | `ep_l2` | `l2` | 10/20 | 72.21 | 72.43 | 0.22 | 11964.0 | 0.834 / 0.000 | 0.00362 |
| `large_weight_stress` | `meta` | `best:linf` | 12/20 | **72.35** | 72.43 | 0.08 | 11987.6 | 0.849 / 0.000 | 0.02360 |

## Decisions made and why

- Used fractional 0-1 knapsack relaxation (ordered by `volume / weight` descending) for `weight_upper_bound_pct` so the upper bound is mathematically guaranteed never to sit below any feasible integer packing.
- Kept `min_support = 0.0` default in `pack_extreme_point` per brief, while reporting `support_mean` and `support_min` in `metrics.py` so overhanging placements (`support_min = 0.000` on `large` under `linf`/`l2`) are visible.
- Expanded glob patterns inside `scripts/run_baseline.py` so `--instances data/processed/*.json` works identically in Windows PowerShell and POSIX shells.

## Problems hit and how I fixed them

- **Part A gating caught Day 1 mismatches:** Stopped after Part A to fix processed density (`1000` -> `500 kg/m³`), generate `large_weight_stress.json`, remove `--force` overwrite risk + add `CHECKSUMS.txt`, and complete `decisions.md`/`references.md` before building Day 2.
- **PowerShell literal glob arg:** Handled `glob()` inside `scripts/run_baseline.py` since Windows PowerShell passes `data/processed/*.json` unexpanded.

## Open questions / risks

- Because `min_support=0.0` by default, `ep_l2` and `ep_linf` place at least one elevated box with `support_min = 0.000` (floating/cantilevered) on `large` and `large_weight_stress`. Enabling `min_support` in future experiments or repair will reduce utilisation unless boxes are re-ordered.
- Greedy single-pass ordering cannot backtrack or swap boxes, leaving 25.5%–38.7% gaps on geometric instances (`small`, `medium`, `large`).

## Plan for tomorrow

- Implement Day 3 candidate generation (`src/candidates.py`), QUBO formulation (`src/qubo.py`), solver interfaces (`src/solvers.py`), and repair/post-processing (`src/repair.py`).

## AI assistance used (what the coding assistant generated vs. what I wrote or changed)

- **Generated by assistant:** Day 1 fix-up patches (`src/dataset.py`, `scripts/download_data.py`, `scripts/build_datasets.py`), Day 2 modules (`src/baseline.py`, `src/metrics.py`, `src/viz.py`, `scripts/run_baseline.py`), unit tests (`tests/test_baseline.py`, `tests/test_metrics.py`, `tests/test_viz.py`, and new Day 1 fix-up tests in `tests/test_dataset.py`), documentation updates (`docs/decisions.md`, `docs/references.md`, `README.md`, `DAY_01.md` fix-up section, and this `DAY_02.md` draft).
- **Human-written / reviewed:** Part A/B specifications, acceptance criteria, gating decisions, and manual git commits/pushes.

## In my own words (to be written by me, not the assistant)

To be written by me

## Follow-up

- **Changes:** Added `min_support = 0.75` as the primary baseline setting in `scripts/run_baseline.py` (retaining `0.0` rows in `baseline_results.csv` with a `min_support` column and saving `0.0` figures with `_nosupport` suffix), added `test_min_support_075_enforced_for_every_box`, updated `docs/decisions.md`, and enhanced `src/viz.py` with per-box support ratio in hover text, thick red outlines + `(!)` labels + `unsupported (<75%)` legend entry for boxes below 75% support, and luminance-matched dark/white box labels.

| Instance | `min_support` | Method | Sort rule | Packed | Util % | UB % | Gap % | Weight (kg) | Support mean / min | Min runtime (s) |
| --- | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| `small` | 0.75 | `ep_volume` | `volume` | 5/10 | 61.35 | 100.00 | 38.65 | 10164.3 | 1.000 / 1.000 | 0.00091 |
| `small` | 0.75 | `ep_linf` | `linf` | 5/10 | 61.35 | 100.00 | 38.65 | 10164.3 | 1.000 / 1.000 | 0.00118 |
| `small` | 0.75 | `ep_l1` | `l1` | 5/10 | 61.35 | 100.00 | 38.65 | 10164.3 | 1.000 / 1.000 | 0.00123 |
| `small` | 0.75 | `ep_l2` | `l2` | 6/10 | 51.20 | 100.00 | 48.80 | 8483.0 | 0.995 / 0.970 | 0.00146 |
| `small` | 0.75 | `meta` | `best:volume` | 5/10 | **61.35** | 100.00 | 38.65 | 10164.3 | 1.000 / 1.000 | 0.00440 |
| `medium` | 0.75 | `ep_volume` | `volume` | 6/15 | 53.47 | 100.00 | 46.53 | 8858.7 | 1.000 / 1.000 | 0.00158 |
| `medium` | 0.75 | `ep_linf` | `linf` | 8/15 | 69.82 | 100.00 | 30.18 | 11568.4 | 0.985 / 0.881 | 0.00228 |
| `medium` | 0.75 | `ep_l1` | `l1` | 8/15 | 69.82 | 100.00 | 30.18 | 11568.4 | 0.985 / 0.881 | 0.00222 |
| `medium` | 0.75 | `ep_l2` | `l2` | 8/15 | 69.82 | 100.00 | 30.18 | 11568.4 | 0.985 / 0.881 | 0.00261 |
| `medium` | 0.75 | `meta` | `best:linf` | 8/15 | **69.82** | 100.00 | 30.18 | 11568.4 | 0.985 / 0.881 | 0.01454 |
| `large` | 0.75 | `ep_volume` | `volume` | 13/20 | 71.08 | 100.00 | 28.92 | 11776.2 | 0.997 / 0.962 | 0.00628 |
| `large` | 0.75 | `ep_linf` | `linf` | 12/20 | 58.12 | 100.00 | 41.88 | 9630.5 | 0.994 / 0.929 | 0.00584 |
| `large` | 0.75 | `ep_l1` | `l1` | 13/20 | 70.34 | 100.00 | 29.66 | 11654.7 | 0.978 / 0.853 | 0.00600 |
| `large` | 0.75 | `ep_l2` | `l2` | 13/20 | 70.34 | 100.00 | 29.66 | 11654.7 | 0.978 / 0.853 | 0.00591 |
| `large` | 0.75 | `meta` | `best:volume` | 13/20 | **71.08** | 100.00 | 28.92 | 11776.2 | 0.997 / 0.962 | 0.02330 |
| `large_weight_stress` | 0.75 | `ep_volume` | `volume` | 13/20 | 71.08 | 72.43 | 1.35 | 11776.2 | 0.997 / 0.962 | 0.00610 |
| `large_weight_stress` | 0.75 | `ep_linf` | `linf` | 12/20 | 58.12 | 72.43 | 14.30 | 9630.5 | 0.994 / 0.929 | 0.00643 |
| `large_weight_stress` | 0.75 | `ep_l1` | `l1` | 13/20 | 70.34 | 72.43 | 2.08 | 11654.7 | 0.978 / 0.853 | 0.00686 |
| `large_weight_stress` | 0.75 | `ep_l2` | `l2` | 13/20 | 70.34 | 72.43 | 2.08 | 11654.7 | 0.978 / 0.853 | 0.00645 |
| `large_weight_stress` | 0.75 | `meta` | `best:volume` | 13/20 | **71.08** | 72.43 | 1.35 | 11776.2 | 0.997 / 0.962 | 0.02570 |
