# Project Stage Status

| Stage | Status | Notes |
| --- | --- | --- |
| Days 1–3 | DONE | Model, dataset pipeline, feasibility, EP baseline, exact CP-SAT, candidates, MWIS QUBO, SA/Tabu/Exact solvers, 6-stage repair, hybrid pipeline, `src/plots.py` |
| Stage A (Experiments & Tables) | DONE | 5-seed experiments, lambda sweep, Pegasus(16) embedding, `solutions/*.json`, `docs/results.md`, `docs/analysis_invalid.md`, `tests/test_outputs.py` |
| Stage B (Figures PNG/GIF) | DONE | All 6 analysis PNGs, `baseline_*.png`, `packing_*_best.png`, `compare_layouts_*.png`, `rotate_small.gif`, `rotate_large.gif` |
| Stage C (README + Report) | DONE | Hiring-ready `README.md`, `docs/REPORT.md` (no pandoc installed for PDF), `scripts/run_all.py` |
| Stage D (Streamlit App) | DONE | `streamlit==1.68.0` pinned, 7-page `app/streamlit_app.py`, `tests/test_app.py` AppTest |
| Stage E (Demo Script) | DONE | `docs/DEMO_SCRIPT.md` (7-min talk track + 10 grounded Q&A) |
| Stage F (QAOA Demo) | DONE | `src/qaoa_demo.py` + `experiments/figures/fig_qaoa.png` (11-var Ising verified vs `dimod`, `p=1,2` COBYLA) |
