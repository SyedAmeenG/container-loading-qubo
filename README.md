# 3D Container-Loading Optimisation — Classical EP Baseline vs. Hybrid QUBO PoC

A reproducible 5-day proof of concept benchmarking a deterministic Extreme-Point (EP) heuristic against a candidate-graph Maximum-Weight Independent Set (MWIS) QUBO + repair pipeline for single-container 3D loading under integer-cm geometry, orientation rules, payload limits, and `min_support >= 0.75`.

## Headline Results (`min_support = 0.75`, 5 seeds `[0..4]`)

*(All figures generated directly from `experiments/results/summary.csv` via `scripts/make_tables.py`.)*

| Instance | Method | Util Mean (%) | Util Std (%) | Util Best (%) | Packed (mean / best) | Total Time (s) | Exact Bound (%) | Gap to Bound (%) | Raw Viol. (mean) | Final Viol. |
| --- | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| `small` | `exact` | 72.18 | 0.00 | 72.18 | 5.0 / 5/10 | 0.854 | 72.18 | 0.00 | 0.00 | 0 |
| `small` | `baseline_meta` | 61.35 | 0.00 | 61.35 | 5.0 / 5/10 | 0.007 | 72.18 | 10.83 | 0.00 | 0 |
| `small` | `hybrid_cold` | 70.81 | 3.05 | 72.18 | 5.0 / 5/10 | 3.981 | 72.18 | 1.37 | 2.40 | 0 |
| `small` | `hybrid_warm` | 70.81 | 3.05 | 72.18 | 5.0 / 5/10 | 1.321 | 72.18 | 1.37 | 6.80 | 0 |
| `small` | `hybrid_tabu` | 72.18 | 0.00 | 72.18 | 5.0 / 5/10 | 2.524 | 72.18 | 0.00 | 1.00 | 0 |
| `medium` | `exact` | 84.80 | 0.00 | 84.80 | 12.0 / 12/15 | 60.147 | 98.84 | 14.04 | 0.00 | 0 |
| `medium` | `baseline_meta` | 69.82 | 0.00 | 69.82 | 8.0 / 8/15 | 0.013 | 98.84 | 29.02 | 0.00 | 0 |
| `medium` | `hybrid_cold` | 70.44 | 4.25 | 74.09 | 10.2 / 11/15 | 8.733 | 98.84 | 28.40 | 5.00 | 0 |
| `medium` | `hybrid_warm` | 71.33 | 6.76 | 77.99 | 10.4 / 12/15 | 3.155 | 98.84 | 27.51 | 28.60 | 0 |
| `medium` | `hybrid_tabu` | 72.73 | 3.71 | 77.99 | 10.4 / 11/15 | 3.848 | 98.84 | 26.12 | 2.40 | 0 |
| `large` | `exact` | 87.33 | 0.00 | 87.33 | 17.0 / 17/20 | 60.173 | 100.00 | 12.67 | 0.00 | 0 |
| `large` | `baseline_meta` | 71.08 | 0.00 | 71.08 | 13.0 / 13/20 | 0.043 | 100.00 | 28.92 | 0.00 | 0 |
| `large` | `hybrid_cold` | 68.85 | 7.09 | 74.46 | 13.0 / 15/20 | 23.620 | 100.00 | 31.15 | 7.80 | 0 |
| `large` | `hybrid_warm` | 65.59 | 8.77 | 74.46 | 13.0 / 14/20 | 7.810 | 100.00 | 34.41 | 53.60 | 0 |
| `large` | `hybrid_tabu` | 71.95 | 3.08 | 74.46 | 12.6 / 14/20 | 8.210 | 100.00 | 28.05 | 0.80 | 0 |
| `large_weight_stress` | `exact` | 72.43 | 0.00 | 72.43 | 8.0 / 8/20 | 2.085 | 72.43 | 0.00 | 0.00 | 0 |
| `large_weight_stress` | `baseline_meta` | 71.08 | 0.00 | 71.08 | 13.0 / 13/20 | 0.049 | 72.43 | 1.35 | 0.00 | 0 |
| `large_weight_stress` | `hybrid_cold` | 67.70 | 6.08 | 72.31 | 11.8 / 15/20 | 23.941 | 72.43 | 4.73 | 8.40 | 0 |
| `large_weight_stress` | `hybrid_warm` | 64.86 | 7.90 | 72.30 | 12.4 / 14/20 | 5.998 | 72.43 | 7.56 | 54.60 | 0 |
| `large_weight_stress` | `hybrid_tabu` | 70.62 | 2.04 | 72.12 | 11.6 / 13/20 | 5.182 | 72.43 | 1.80 | 1.40 | 0 |

![Volume Utilisation Comparison](experiments/figures/fig_utilisation.png)
![Raw vs Repaired QUBO Samples](experiments/figures/fig_raw_vs_repaired.png)
![Layout Comparison on Medium](experiments/figures/compare_layouts_medium.png)
![Pegasus(16) Minor Embedding](experiments/figures/fig_embedding.png)
![Rotating Best Packing on Small](experiments/figures/rotate_small.gif)

## What This Is / Is Not

- **What this is:** A self-contained, test-verified engineering prototype comparing classical EP constructive heuristics (`baseline_meta`), an OR-Tools CP-SAT relaxation (`exact`), and a candidate-graph MWIS QUBO solved via simulated annealing / tabu search + 6-stage deterministic repair, plus Pegasus(16) minor-embedding and Qiskit QAOA interface checks.
- **What this is NOT:** It is **single-container** only, does **not** model crush/load-bearing physics (only a `>= 0.75` geometric base-support proxy), runs on **classical SA/Tabu simulators** (not physical quantum hardware), and **makes no claim of quantum advantage**.

## Method Overview

1. **Candidate generation (`src/candidates.py`):** Run 4 deterministic EP sort rules (`volume`, `linf`, `l1`, `l2`) plus 30 random-order EP passes at `min_support = 0.75`, deduplicate evaluated/placed placements, keep `baseline_meta` placements, and cap at `K = 40` per box.
2. **Conflict-graph MWIS QUBO (`src/qubo.py`):** Build a binary variable $x_i$ per candidate with conflict edges $E$ connecting same-box or overlapping placements:
   $$E(x) = -\sum_i w_i x_i + \sum_{(i,j)\in E} \lambda_{ij} x_i x_j, \qquad w_i = \frac{v_i}{V_{\text{container}}} + \alpha\left(1 - \frac{z_i}{H}\right)$$
   with `per_edge` penalty $\lambda_{ij} = \min(w_i, w_j) + \varepsilon$ ($\varepsilon = 10^{-3}$), guaranteeing every ground state is an independent set.
3. **Solve & Repair (`src/solvers.py`, `src/repair.py`):** Sample `num_reads = 100` states (`sa`/`tabu`), then repair the top-10 distinct lowest-energy samples via deduplication, overlap pruning, weight pruning, iterative `< 0.75` support pruning, `-z/-y/-x` gravity compaction, and `fill_remaining`.

## Repository Structure

```text
container-opt/
├── app/streamlit_app.py        # 7-page interactive Streamlit explorer
├── data/
│   ├── raw/                    # Write-once OR-Library wtpack1..7 + CHECKSUMS.txt
│   └── processed/              # small, medium, large, large_weight_stress JSONs
├── docs/                       # decisions.md, references.md, results.md, REPORT.md, DEMO_SCRIPT.md, daily_log/
├── experiments/
│   ├── figures/                # Tracked PNG & GIF plots (HTML ignored)
│   └── results/                # Tracked CSV tables + solutions/*.json
├── scripts/                    # Dataset build, runners, figures, tables, run_all.py
├── src/                        # Core data model, feasibility, baseline, exact, QUBO, hybrid, viz, plots
└── tests/                      # pytest unit, property, output, and Streamlit AppTest suites
```

## Quick Start

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

*(Environment: Python 3.12.5 on Windows; pinned dependencies in `requirements.txt`.)*

## Commands

- **End-to-end reproduction (`--quick` ~1–2 min; full run ~40 min due to 120 s Pegasus embedding & 5-seed SA):**
  ```powershell
  .\.venv\Scripts\python.exe -m scripts.run_all --quick
  .\.venv\Scripts\python.exe -m scripts.run_all
  ```
- **Individual stages:**
  ```powershell
  .\.venv\Scripts\python.exe scripts/build_datasets.py
  .\.venv\Scripts\python.exe -m scripts.run_baseline --repeats 5
  .\.venv\Scripts\python.exe -m src.exact --time-limit 60 --workers 8
  .\.venv\Scripts\python.exe -m scripts.run_experiments
  .\.venv\Scripts\python.exe -m scripts.run_lambda_sweep
  .\.venv\Scripts\python.exe -m scripts.run_embedding
  .\.venv\Scripts\python.exe -m scripts.make_figures
  .\.venv\Scripts\python.exe -m scripts.make_tables
  .\.venv\Scripts\python.exe -m src.qaoa_demo
  ```
- **Run full test suite:**
  ```powershell
  .\.venv\Scripts\python.exe -m pytest -q
  ```
- **Launch the Streamlit app:**
  ```powershell
  .\.venv\Scripts\streamlit.exe run app/streamlit_app.py
  ```

## Reproducibility & Expected Runtimes

- Stochastic methods run deterministically with seeds `[0, 1, 2, 3, 4]`.
- Typical full runtimes on a modern 8-core CPU: `run_baseline` (~20 s), `src.exact` (~2.2 min), `run_experiments` (~10 min across 4 instances × 5 seeds × 4 variants), `run_lambda_sweep` (~9 min), `run_embedding` (~27 min with 120 s timeouts), `make_figures` (~1 min), `qaoa_demo` (~1 min). Use `--quick` during development.

## Honest Results Interpretation

- **Small (`10` boxes) & Medium (`15` boxes):** The hybrid outperforms `baseline_meta` (`61.35%` -> `72.18%` optimal on `small`; `69.82%` -> `77.99%` best / `72.73%` mean Tabu on `medium`).
- **Large (`20` boxes) & Weight Stress:** Best-of-5 hybrid reaches `74.46%` on `large` (`+3.39 pp` over `baseline_meta`'s `71.08%`), and `hybrid_tabu` averages `71.95%`. However, **mean SA (`hybrid_cold` `68.85%`, `hybrid_warm` `65.59%`) underperforms `baseline_meta` (`71.08%`)** because `WARM_SA_BETA_RANGE = (15.0, 150.0)` was too hot for $\varepsilon = 0.001$, causing `53.6–54.6` raw violations per run before repair (`docs/analysis_invalid.md`). Almost all feasibility and much of `large` recovery comes from the 6-stage repair + `fill_remaining`.
- **Hardware embedding:** Full QUBOs (`240–676` vars, `0.36–0.61` density) failed to minor-embed onto `Pegasus(16)` within `120 s`; induced subgraphs embedded up to `150` variables (`max_chain_len = 29–61`) before timing out at `200`.

## Limitations

1. Single container (`590 × 235 × 239 cm`, `21,700 kg` illustrative test values); no multi-container routing.
2. `min_support >= 0.75` is a geometric proxy; crush strength (`load_bearing`) and centre of gravity are out of scope.
3. CP-SAT ground truth (`src/exact.py`) omits support to remain a valid upper bound and hits `60 s` limit on `medium` and `large`.
4. Candidate space is restricted to `K = 40` EP positions per box.
5. Classical SA/Tabu and Statevector QAOA only; no real QPU execution and no quantum advantage claimed.

## Deliverable Map (`D1–D7`)

- **D1 (Data Model, Pipeline, Feasibility):** [src/model.py](src/model.py), [src/dataset.py](src/dataset.py), [src/feasibility.py](src/feasibility.py), [scripts/download_data.py](scripts/download_data.py), [scripts/build_datasets.py](scripts/build_datasets.py)
- **D2 (EP Baseline, Metrics, Viz):** [src/baseline.py](src/baseline.py), [src/metrics.py](src/metrics.py), [src/viz.py](src/viz.py), [src/plots.py](src/plots.py), [scripts/run_baseline.py](scripts/run_baseline.py)
- **D3 (CP-SAT, Candidates, QUBO, Repair, Hybrid):** [src/exact.py](src/exact.py), [src/candidates.py](src/candidates.py), [src/qubo.py](src/qubo.py), [src/solvers.py](src/solvers.py), [src/repair.py](src/repair.py), [src/hybrid.py](src/hybrid.py)
- **D4 (Experiments, Sweep, Embedding, Figures, Tables):** [scripts/run_experiments.py](scripts/run_experiments.py), [scripts/run_lambda_sweep.py](scripts/run_lambda_sweep.py), [scripts/run_embedding.py](scripts/run_embedding.py), [scripts/make_figures.py](scripts/make_figures.py), [scripts/make_tables.py](scripts/make_tables.py), [docs/results.md](docs/results.md), [docs/analysis_invalid.md](docs/analysis_invalid.md)
- **D5 (Technical Report & Reproduction):** [docs/REPORT.md](docs/REPORT.md), [scripts/run_all.py](scripts/run_all.py), [src/qaoa_demo.py](src/qaoa_demo.py)
- **D6 (Interactive App):** [app/streamlit_app.py](app/streamlit_app.py), [tests/test_app.py](tests/test_app.py)
- **D7 (Demo & Interview Prep):** [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md), [docs/decisions.md](docs/decisions.md), [docs/references.md](docs/references.md)

## References

See [docs/references.md](docs/references.md) (Bischoff & Ratcliff OR-Library; Ratcliff & Bischoff 1998; Crainic et al. 2008; Phillipson & Chiscop 2021; Pilon et al. 2021; Romero et al. 2023; Cellini et al. 2024; Mommessin et al. 2025; Gao et al.; Fang et al.).

## Streamlit Deployment

Run locally with `.\.venv\Scripts\streamlit.exe run app/streamlit_app.py`, or deploy on Streamlit Community Cloud pointing at `app/streamlit_app.py` with `requirements.txt`. The app reads precomputed CSVs and `experiments/results/solutions/*.json` (with friendly guidance if missing) and includes a **Live Run** page for interactive SA/Tabu experiments.
