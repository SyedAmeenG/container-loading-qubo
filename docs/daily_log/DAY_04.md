# Day 4 - 2026-12-12

## Goal for today

Run the full Day 4 experiments across all 4 instances and seeds `[0..4]` (`baseline_meta`, `exact`, `hybrid_cold`, `hybrid_warm`, `hybrid_iter`, `hybrid_tabu`), run the lambda penalty sweep and `Pegasus(16)` minor-embedding study, export solution JSONs, generate all Matplotlib PNG/GIF figures and CSV-backed markdown tables, and analyse raw QUBO violations.

## What I built (files created/changed, one line each)

- `scripts/run_experiments.py` — Runs 5-seed experiments, writes `hybrid_results.csv`, `summary.csv`, `best_solutions.json`, and `experiments/results/solutions/<instance>_<method>.json`.
- `scripts/run_lambda_sweep.py` — Sweeps global penalty factors `[0.25..5.0]` vs `per_edge` on `medium` and `large` (5 seeds each) -> `lambda_sweep.csv`.
- `scripts/run_embedding.py` — Attempts `minorminer` embedding onto `Pegasus(16)` for full QUBOs (`120 s` timeout) and induced subgraphs `[20,40,60,80,100,150,200]` -> `embedding.csv`.
- `scripts/make_figures.py` — Generates `fig_utilisation.png`, `fig_gap_to_bound.png`, `fig_raw_vs_repaired.png`, `fig_runtime.png`, `fig_lambda_sweep.png`, `fig_embedding.png`, `packing_*_best.png`, `compare_layouts_*.png`, and `rotate_small.gif` / `rotate_large.gif`.
- `scripts/make_tables.py` — Generates Tables 1–4 in `docs/results.md` directly from CSVs.
- `docs/analysis_invalid.md` — Breakdown of raw overlap, duplicate, support, and payload violations before repair.
- `tests/test_outputs.py` — Verifies all CSVs exist, zero final violations, recorded seeds, and `check_solution` + `support >= 0.75` on every saved solution JSON.
- `docs/STATUS.md` — Stage checklist for cross-session resumption.

## Commands I ran

- `.\.venv\Scripts\python.exe -m scripts.run_experiments`
- `.\.venv\Scripts\python.exe -m scripts.run_lambda_sweep`
- `.\.venv\Scripts\python.exe -m scripts.run_embedding`
- `.\.venv\Scripts\python.exe -m scripts.make_tables`
- `.\.venv\Scripts\python.exe -m scripts.make_figures`
- `.\.venv\Scripts\python.exe -m pytest -q`

## Results (numbers, test outcomes, tables)

- Full generated Tables 1–4 are in [docs/results.md](../results.md).
- **Headline comparison (`min_support = 0.75`, 5 seeds `[0..4]`):**
  - `small`: `baseline_meta` = `61.35%`; `hybrid_cold`/`warm`/`iter` = `70.81%` mean (`72.18%` best, matching CP-SAT `OPTIMAL`); `hybrid_tabu` = `72.18%` mean (`0.00%` std).
  - `medium`: `baseline_meta` = `69.82%`; `hybrid_cold` = `70.44%` (`74.09%` best); `hybrid_warm`/`iter` = `71.33%` (`77.99%` best); `hybrid_tabu` = `72.73%` (`77.99%` best).
  - `large`: `baseline_meta` = `71.08%`; `hybrid_cold` = `68.85%` mean (`74.46%` best); `hybrid_warm`/`iter` = `65.59%` mean (`74.46%` best); `hybrid_tabu` = `71.95%` mean (`74.46%` best).
  - `large_weight_stress` (`12,000 kg` payload, exact bound `72.43%`): `baseline_meta` = `71.08%`; `hybrid_cold` = `67.70%` mean (`72.31%` best); `hybrid_tabu` = `70.62%` mean (`72.12%` best).
- **Lambda sweep:** `per_edge` achieved the highest mean repaired utilisation on both `medium` (`71.81%`) and `large` (`66.64%`).
- **Embedding:** Full QUBOs (`240`, `413`, `676` vars) failed to embed onto `Pegasus(16)` within `120 s`; induced subgraphs embedded up to `150` variables (`max_chain_len` `29–61`) and failed at `200`.

## Decisions made and why

- Kept `per_edge` ($\lambda_{ij} = \min(w_i, w_j) + \varepsilon$) as the primary penalty mode after the sweep confirmed it beats global penalties on repaired utilisation.
- Reported honest negative results where mean SA (`hybrid_cold`, `hybrid_warm`, `hybrid_iter`) fell below `baseline_meta` on `large` and `large_weight_stress` due to raw conflict noise under `WARM_SA_BETA_RANGE = (15.0, 150.0)` and small $\varepsilon = 0.001$.

## Problems hit and how I fixed them

- `hybrid_warm` / `hybrid_iter` suffered `53.6–54.6` raw violations on `large` because `beta_start = 15.0` is too hot relative to $\varepsilon = 0.001$ ($\exp(-15 \times 0.001) \approx 98.5\%$). Documented in `docs/analysis_invalid.md` rather than tuning away the finding post-hoc.
- `.git/index.lock` could not be written inside the sandbox; git commit commands will be provided for manual execution.

## Open questions / risks

- Dense conflict graphs (`0.36–0.61` density) fail minor embedding above `~150` logical variables on `Pegasus(16)`, limiting near-term direct QPU execution without decomposition or sparser candidate pruning.

## Plan for tomorrow

- Complete Day 5: `README.md`, `docs/REPORT.md`, `scripts/run_all.py --quick`, Streamlit app (`app/streamlit_app.py`) + `tests/test_app.py`, final checks, and `DAY_05.md`.
