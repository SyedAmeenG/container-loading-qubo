# Day 3 - 2026-12-12

## Goal for today

Implement the Day 3 hybrid QUBO pipeline and ground-truth bound: OR-Tools CP-SAT exact relaxation (`src/exact.py`), EP candidate generator + NumPy conflict graph (`src/candidates.py`), MWIS QUBO builder (`src/qubo.py`), unified SA/Tabu/Exact solver interface (`src/solvers.py`), 6-stage repair pipeline (`src/repair.py`), cold/warm/iterative hybrid variants (`src/hybrid.py`), Matplotlib PNG/GIF plotting (`src/plots.py`), and Day 3 tests.

## What I built (files created/changed, one line each)

- `.gitignore`, `requirements.txt` — Updated `.gitignore` to track `*.png`, `*.gif`, `*.csv` (keeping `*.html` ignored) and pinned `dimod`, `dwave-samplers`, `ortools`, `matplotlib`, `pillow`, `scipy`, `minorminer`, `dwave-networkx`, `qiskit`.
- `src/plots.py` — Colour-blind-safe 3-panel Matplotlib `plot_packing_png` (dpi 200) and 36-frame `make_rotating_gif`; re-exported Day 2 baseline PNGs via `scripts/run_baseline.py`.
- `src/baseline.py` — Added `compute_extreme_points_from_layout` and `fill_remaining` (reusing shared `_find_best_ep_placement`) for repair step 6.
- `src/exact.py` — OR-Tools CP-SAT relaxation (no support constraint; 6 separation booleans, warm-started from `baseline_meta`, `60 s` limit, `8` workers).
- `src/candidates.py` — 4 baseline rules + 30 seeded random EP runs (`min_support=0.75`), capped at `K=40` per box with warm-start retention, orientation diversity, and NumPy conflict edges.
- `src/qubo.py` — MWIS `BinaryQuadraticModel` builder supporting `per_edge` ($\lambda_{ij} = \min(w_i, w_j) + \varepsilon$) and `global` ($\lambda = \text{factor} \cdot \max w$) penalty modes.
- `src/solvers.py` — Unified `solve()` interface for `sa`, `tabu`, and `exact` (`<= 20` vars), with cooler `WARM_SA_BETA_RANGE = (15.0, 150.0)` for warm starts.
- `src/repair.py` — 6-stage logged repair (dedup -> overlap drop -> weight drop -> iterative support `< 0.75` drop -> gravity compaction -> `fill_remaining`).
- `src/hybrid.py` — `hybrid_cold`, `hybrid_warm`, and `hybrid_iter` (up to 3 refresh rounds), repairing top-10 distinct lowest-energy samples from `num_reads=100` and tracking raw feasibility, violations, and split timings.
- `tests/test_day3.py`, `tests/test_plots.py` — Added Day 3 property, brute-force QUBO ground-state, repair feasibility/support, backend interchangeability, warm-start, and PNG/GIF tests.
- `docs/decisions.md`, `docs/references.md` — Added CP-SAT relaxation note, MWIS penalty bound proof sketch, SA warm-start beta range, repair order, and Day 3 references.

## Commands I ran

- `.\.venv\Scripts\python.exe -m scripts.run_baseline --repeats 5`
- `.\.venv\Scripts\python.exe -m pytest -v --ignore=tests/test_day4.py`
- `.\.venv\Scripts\python.exe -m src.exact --time-limit 60 --workers 8`

## Results (numbers, test outcomes, tables)

- **Pytest (Days 1–3 + Plots):** `69 passed in 13.93s`.
- **CP-SAT Ground Truth (`experiments/results/exact_results.csv`, unsupported relaxation):**

| Instance | Status | Best Obj (cm³) | Best Bound (cm³) | Util (%) | Bound (%) | Packed | Runtime (s) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `small` | `OPTIMAL` | 23,917,140 | 23,917,140.0 | 72.18 | 72.18 | 5/10 | 0.854 |
| `medium` | `FEASIBLE` | 28,101,020 | 32,753,849.0 | 84.80 | 98.84 | 12/15 | 60.147 |
| `large` | `FEASIBLE` | 28,940,314 | 35,066,412.0 | 87.33 | 100.00 | 17/20 | 60.173 |
| `large_weight_stress` | `OPTIMAL` | 23,999,856 | 23,999,856.0 | 72.43 | 72.43 | 8/20 | 2.085 |

## Decisions made and why

- Kept `src/exact.py` strictly without support constraints so its optimum/dual bound remains a mathematically valid upper bound on the `min_support = 0.75` problem.
- Used `WARM_SA_BETA_RANGE = (15.0, 150.0)` in `src/solvers.py` so warm-started SA reads explore local moves around `baseline_meta` instead of immediately randomising at high temperature.
- Handled global payload limits inside `repair.py` rather than dense quadratic slack variables in the MWIS QUBO to keep `n_vars` and `n_edges` compact.

## Problems hit and how I fixed them

- Initial `pip install` needed `BypassSandbox: true` due to sandboxed DNS blocking PyPI; resolved cleanly and pinned all versions in `requirements.txt`.
- Caught a keyword mismatch (`candidate_volume` -> `container_volume`) in `src/qubo.py` before running Day 3 tests.

## Open questions / risks

- `medium` and `large` hit the 60 s CP-SAT time limit with `FEASIBLE` status (dual bounds `98.84%` and `100.00%`), whereas `small` (`72.18%`) and `large_weight_stress` (`72.43%`) proved `OPTIMAL`.
- Full multi-seed hybrid experiments (`hybrid_cold`, `hybrid_warm`, `hybrid_iter`, `hybrid_tabu`), lambda sweep, and Pegasus(16) embedding remain to be benchmarked on Day 4.

## Plan for tomorrow

- Run Day 4 full experiments (`scripts/run_experiments.py`), lambda penalty sweep (`scripts/run_lambda_sweep.py`), Pegasus(16) embedding (`scripts/run_embedding.py`), generate all Day 4 PNG/GIF figures and markdown tables, and write `docs/analysis_invalid.md` and `docs/daily_log/DAY_04.md`.

## AI assistance used (what the coding assistant generated vs. what I wrote or changed)

- **Generated by assistant:** `src/plots.py`, `src/exact.py`, `src/candidates.py`, `src/qubo.py`, `src/solvers.py`, `src/repair.py`, `src/hybrid.py`, minimal `fill_remaining` addition to `src/baseline.py`, `tests/test_day3.py`, `tests/test_plots.py`, `docs/decisions.md` & `docs/references.md` additions, and this `DAY_03.md` draft.
- **Human-written / reviewed:** Specifications, acceptance tests, and repository review.

## In my own words (to be written by me, not the assistant)

To be written by me
