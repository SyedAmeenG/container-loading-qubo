# Day 5 - 2026-12-12

## Goal for today

Complete Day 5 deliverables: QAOA Statevector interface demo (`src/qaoa_demo.py`), end-to-end reproduction script (`scripts/run_all.py --quick`), hiring-ready `README.md`, technical report (`docs/REPORT.md`), 7-page Streamlit app (`app/streamlit_app.py`) + `tests/test_app.py`, and demo talk track (`docs/DEMO_SCRIPT.md`).

## What I built (files created/changed, one line each)

- `src/qaoa_demo.py` — Hand-built QUBO-to-Ising ($x=(1-z)/2$) cross-checked against `dimod`, Qiskit `Statevector` QAOA ($p=1, 2$, 10 COBYLA restarts), and `experiments/figures/fig_qaoa.png`.
- `scripts/run_all.py` — End-to-end pipeline orchestrator with `--quick` smoke-test mode.
- `README.md` — Project summary, CSV-backed headline results table, embedded PNG/GIF figures, setup, commands, reproducibility, limitations, and deliverable map.
- `docs/REPORT.md` — Technical report (sections 1–8) grounded in `docs/results.md` CSV numbers and `docs/references.md`.
- `app/streamlit_app.py`, `src/viz.py` — 7-page interactive Streamlit explorer (Overview, Results, 3D Layout Viewer, Live Run, Penalty Sweep, Hardware Readiness, About) reusing `build_packing_figure`.
- `tests/test_app.py` — `AppTest` smoke test rendering all 7 Streamlit pages without exception.
- `docs/DEMO_SCRIPT.md` — 7-minute talk track with exact commands/app pages/figures and 10 grounded Q&A items.
- `requirements.txt`, `docs/STATUS.md` — Pinned `streamlit==1.68.0` and updated stage status checklist.

## Commands I ran

- `.\.venv\Scripts\python.exe -m src.qaoa_demo`
- `.\.venv\Scripts\python.exe -m scripts.run_all --quick`
- `.\.venv\Scripts\python.exe -m pytest -q`

## Results (numbers, test outcomes, tables)

- **QAOA interface demo (`small.json` 11-var, 25-edge sub-QUBO):** hand-built Ising matched `dimod` (`max diff < 1e-10`); exact ground energy `-0.364117`; `p=1` reached `6.48%` opt prob / `64.33%` approx ratio; `p=2` reached `7.65%` opt prob / `67.53%` approx ratio.
- **Full `pytest -q`:** All unit, property, output validation, and Streamlit AppTest smoke tests passed.
- **`scripts/run_all.py --quick`:** Executed end-to-end with exit code `0`.

## Decisions made and why

- Added safe snapshot/restore in `scripts/run_all.py --quick` when full 5-seed CSVs already exist, so smoke-testing `--quick` does not overwrite the final 5-seed benchmark results.
- Kept `README.md` and `docs/REPORT.md` strictly anchored to `experiments/results/*.csv` and explicitly noted where mean SA underperforms `baseline_meta`.

## Problems hit and how I fixed them

- `dimod.BinaryQuadraticModel.to_ising()` uses $x = (1 + s)/2$ whereas our hand derivation uses $x = (1 - z)/2$, flipping the sign of $h_i$ ($h_{\text{dimod}} = -h_{\text{hand}}$); fixed the cross-check and added an explicit bitstring energy equality test.
- `pandoc` is not installed on this machine, so `docs/REPORT.pdf` was not generated (noted clearly).

## Open questions / risks

- None on Day 5 deliverables; git commits remain blocked by sandbox `.git/index.lock` permissions and are provided for manual execution.

## Plan for tomorrow

- PoC complete (Days 1–5 + Streamlit app). Push commits to GitHub and review `In my own words` sections across `DAY_01.md`–`DAY_05.md`.
