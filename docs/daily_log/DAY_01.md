# Day 1 - 2026-12-09

## Goal for today

Set up the Day 1 foundation: data models (`src/model.py`), OR-Library parser, sampling/scaling pipeline and JSON serialisation (`src/dataset.py`), build script (`scripts/build_datasets.py`), geometric/weight feasibility checker (`src/feasibility.py`), and comprehensive `pytest` verification (`tests/`), with no packing algorithm, QUBO, solver, or visualisation code yet.

## What I built (files created/changed, one line each)

- `src/model.py` — Dataclasses (`Container`, `Package`, `Placement`, `PackingSolution`) with integer-cm geometry, orientation enumeration, and illustrative brief defaults.
- `src/dataset.py` — OR-Library `wtpack` parser, weight-rule verifier, type expansion, reproducible sampling, constrained uniform scaling, and JSON load/save with provenance.
- `src/feasibility.py` — `FeasibilityReport`, strict-inequality `boxes_overlap`, pure-Python reference overlap finder, vectorised NumPy pairwise overlap finder, and `check_solution`.
- `scripts/build_datasets.py` — Script verifying the raw weight rule and generating `data/processed/{small,medium,large}.json` with a summary table.
- `tests/test_model.py`, `tests/test_dataset.py`, `tests/test_feasibility.py` — Unit tests covering orientations, parsing, weight rule, sampling/scaling, JSON round trip, overlap/boundary/duplicate/orientation/payload checks, and 200-box NumPy-vs-Python parity.
- `data/processed/small.json`, `data/processed/medium.json`, `data/processed/large.json` — Generated Day 1 benchmark instances (`seed=42`, `problem_index=0`, `target_fill=1.2`).
- `docs/decisions.md`, `README.md`, `docs/daily_log/DAY_01.md` — Recorded conventions, decisions, setup/run commands, and Day 1 log.

## Commands I ran

- `.\.venv\Scripts\python.exe scripts/build_datasets.py`
- `.\.venv\Scripts\python.exe -m pytest -v`

## Results (numbers, test outcomes, tables)

- **Raw data inspection (`wtpack1.txt`..`wtpack7.txt`):** All 7 files contain 100 problems concatenated directly (no file-level count line, no per-problem seed/ID line), totaling 700 problems and 7,300 box-type rows.
- **Weight rule check:** Across all 7,300 raw box-type rows, `max |weight_kg - volume_cm3 / 1000| = 0.005000 kg` (passes `0.01 kg` tolerance; exact to 2 decimal places).
- **Generated datasets (`590 x 235 x 239 cm = 33.1373 m^3`, max payload `21,700 kg`):**

| Dataset | Source | n boxes | n types | Scale `s` | Min/Max dim (cm) | Total vol (m³) | Fill % | Total weight (kg) | Max payload util % | Weight binds first? |
| --- | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | --- |
| `small.json` | `wtpack1.txt` | 10 | 3 | 2.4044 | 60–264 | 39.720 | 119.87 | 39720.24 | 65.49 | YES |
| `medium.json` | `wtpack3.txt` | 15 | 8 | 2.0973 | 52–252 | 39.799 | 120.10 | 39798.91 | 65.49 | YES |
| `large.json` | `wtpack6.txt` | 20 | 15 | 2.0064 | 46–241 | 39.655 | 119.67 | 39655.31 | 65.49 | YES |

- **Pytest outcome:** 17/17 tests passed in `tests/test_model.py`, `tests/test_dataset.py`, and `tests/test_feasibility.py` (including the 200-placement NumPy vs pure-Python overlap parity test and the scale-clamping test).

## Decisions made and why

- Kept `Container` defaults (`590 x 235 x 239 cm`, `21700 kg`) configurable and labelled as illustrative brief values so experiments can test custom containers without code changes.
- Recomputed scaled box weights using exact `volume_cm3 / 1000` (consistent with the verified raw `1000 kg/m^3` density rule).
- Checked and clamped scale factor `s` against each box's allowed orientations so every generated instance guarantees every box can individually fit inside the container.
- Stored `load_bearing` in `Package` and JSON provenance for reporting only; left unenforced per project brief.
- Set primary evaluation metric to volume utilisation % with `n_packed` as tie-breaker, and permitted face-touching placements.

## Problems hit and how I fixed them

- None in Day 1 code execution; verified raw OR-Library file headers before writing `parse_wtpack` so no hidden file-level or problem-level header lines were misparsed.

## Open questions / risks

- Because raw boxes have `1,000 kg/m³` density (`weight_kg = volume_cm3 / 1000`), the `21,700 kg` payload cap limits feasible container utilisation to **65.49%** (`21.7 m³`), meaning weight binds well before geometric capacity on all three datasets.
- Notice the raw OR-Library container in `wtpack` is `587 x 233 x 220 cm` (`30.09 m³`), slightly smaller than the brief's `590 x 235 x 239 cm` (`33.14 m³`) illustrative container.

## Plan for tomorrow

- Implement Day 2 baseline constructive heuristic (`src/baseline.py`) and 3D packing visualisation (`src/viz.py`), then benchmark baseline utilisation and feasibility on `small`, `medium`, and `large`.

## Fix-up

- **What Part A verification found:**
  - **Wrong processed density (A4):** `scale_instance` originally used the raw OR-Library `1,000 kg/m³` density (`volume_cm3 / 1000`), causing total weights around `39,700 kg` and making payload bind at `65.49%` before geometric volume.
  - **Missing weight stress case (A5):** `data/processed/large_weight_stress.json` (`12,000 kg` payload limit) did not exist.
  - **Raw file overwrite risk (A7):** `scripts/download_data.py` had a `--force` flag capable of overwriting `data/raw/wtpack*.txt` and lacked SHA-256 checksums.
  - **Documentation gaps (A8):** `docs/decisions.md` did not state the `500 kg/m³` / cube-out rationale (`~655 kg/m³` break-even), and `docs/references.md` was missing.
- **What was changed:**
  - Added `density_kg_m3: float = 500.0` to `scale_instance` in `src/dataset.py` and recorded `density_kg_m3` and `max_payload_kg` in processed JSON provenance; verified box IDs and integer dimensions in `small.json`, `medium.json`, and `large.json` remained identical.
  - Updated `scripts/build_datasets.py` to regenerate `small`, `medium`, `large` at `500 kg/m³` and generate `data/processed/large_weight_stress.json` (`max_payload_kg=12000.0`).
  - Removed `--force` from `scripts/download_data.py`, added an existence guard + exclusive file creation (`"x"`), wrote `data/raw/CHECKSUMS.txt`, and linked it in `data/raw/SOURCE.md`.
  - Updated `docs/decisions.md`, created `docs/references.md`, and added tests in `tests/test_dataset.py` for the `500 kg/m³` rule, `large_weight_stress.json`, and `CHECKSUMS.txt`.
