# 3D Container Loading: Classical Baseline vs. Hybrid QUBO

**Live demo:** https://container-loading-qubo.streamlit.app/

A 5-day proof of concept that loads rectangular packages into one container (590 × 235 × 239 cm) and compares a classical extreme-point heuristic with a hybrid method: a QUBO selection stage solved by simulated annealing or tabu search, followed by a classical repair step. Every final layout is checked by an independent validator (no overlaps, inside the container, weight limit, at least 75% base support).

> **Research prototype.** It runs on classical solvers, not quantum hardware, and makes no claim of quantum advantage.

![Layout comparison](experiments/figures/compare_layouts_medium.png)

## Results

Volume utilisation (%), `min_support = 0.75`, 5 seeds. All final layouts have **0 violations**.

| Instance | Boxes | Baseline | Hybrid SA (mean / best) | Hybrid Tabu (mean / best) | CP-SAT reference |
|---|---:|---:|---:|---:|---:|
| small | 10 | 61.35 | 70.81 / 72.18 | 72.18 / 72.18 | 72.18 (optimal) |
| medium | 15 | 69.82 | 70.44 / 74.09 | 72.73 / 77.99 | 84.80 (best found) |
| large | 20 | 71.08 | 68.85 / 74.46 | 71.95 / 74.46 | 87.33 (best found) |
| large, 12 t payload | 20 | 71.08 | 67.70 / 72.31 | 70.62 / 72.12 | 72.43 (optimal) |

**Takeaways**
- **Small:** the hybrid reaches the proven optimum (72.18%), against 61.35% for the baseline. When the hard part is choosing which boxes to load, selecting jointly beats committing greedily.
- **Medium and large:** the best of 5 runs beats the baseline by about 3 to 8 points. Mean SA results on large (68.85%) fall below the baseline (71.08%), so the gain is not consistent. Tabu is steadier than SA.
- **Repair matters:** raw annealer samples usually contain violations, and much of the final quality comes from the repair step.
- **Warm-started variants** (`hybrid_warm`, `hybrid_iter`) are unreliable and not recommended. The cause is under investigation.
- **Runtime:** the hybrid takes seconds, the baseline milliseconds.
- **CP-SAT caveat:** its model omits the support rule, and medium and large hit the 60 s limit. Treat those rows as best-found reference points, not like-for-like optima.

Full tables and per-seed data: [docs/results.md](docs/results.md), [experiments/results/](experiments/results/). Report: [docs/REPORT.md](docs/REPORT.md).

## Method

1. **Baseline:** extreme-point first-fit with four sort rules (volume, longest edge, sum and sum-of-squares of dimensions). The best of the four is kept.
2. **Candidates:** the baseline rules plus 30 random-order runs generate candidate placements (box, orientation, position), capped at 40 per box.
3. **QUBO:** one binary variable per candidate, with an edge between candidates that share a box or overlap in space:

   E(x) = −Σ wᵢxᵢ + Σ₍ᵢ,ⱼ₎ λᵢⱼ xᵢxⱼ,  wᵢ = vᵢ/V_container + α(1 − zᵢ/H),  λᵢⱼ = min(wᵢ, wⱼ) + ε

   With this penalty every minimum-energy state is an independent set, meaning a set of candidates with no overlaps and no duplicate boxes.
4. **Solve and repair:** simulated annealing or tabu search (dimod, dwave-samplers), then a repair pipeline: remove overlaps, fix weight, enforce support, compact, fill gaps.
5. **Hardware readiness:** full QUBOs (240–676 variables) did not embed onto a Pegasus(16) graph within 120 s. Subgraphs up to 150 variables did, with chains of 29–61 qubits. A small QAOA demo (Qiskit) shows the solver interface is swappable and is not a performance result.

**Data:** Bischoff and Ratcliff container-loading instances with weights (OR-Library `wtpack`). Boxes are sampled with a fixed seed and uniformly scaled to about 120% of the container volume, with density 500 kg/m³. Details are in [docs/decisions.md](docs/decisions.md).

## Run it

```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt                  # full environment (Python 3.12)
python -m scripts.run_all --quick                    # reproduce results in ~2 min
pytest -q                                            # test suite
streamlit run app/streamlit_app.py                   # interactive demo
```

A full run takes about 40 minutes, mostly the embedding experiment. Seeds are `[0, 1, 2, 3, 4]`. `requirements.txt` is the slim set used by the hosted app.

## Repository

```text
app/            Streamlit demo (guided walkthrough, 3D viewer, live run)
src/            model, feasibility, baseline, exact (CP-SAT), candidates, qubo, solvers, repair, hybrid
scripts/        dataset build, experiment runners, figures, tables, run_all
data/           raw OR-Library files (checksummed) and processed test instances
experiments/    results (CSV, JSON) and figures (PNG, GIF)
docs/           report, decisions, references, daily log, demo script
tests/          unit, property, output and app tests
```

| Brief deliverable | Location |
|---|---|
| Source code | `src/`, `scripts/` |
| Test dataset | `data/processed/*.json` |
| 3D visualisation | `experiments/figures/`, live app |
| Results comparison | `docs/results.md`, `experiments/results/summary.csv` |
| Technical report | `docs/REPORT.md` |
| Demonstration | live app, `docs/DEMO_SCRIPT.md` |
| Reproduction instructions | this file |

## Limitations

- One container, illustrative dimensions and payload (590 × 235 × 239 cm, 21,700 kg). Confirm real values before any operational use.
- The 75% base-support rule is a geometric proxy. Load-bearing strength, centre of gravity and lashing are out of scope.
- Candidate generation limits the search space, so the hybrid cannot find layouts outside it.
- Support and weight are enforced in the repair step, not inside the QUBO.
- Results come from 4 instances and 5 seeds, which is enough to show trends but not to make statistical claims.

## References

Full list in [docs/references.md](docs/references.md). Main sources: Bischoff and Ratcliff (OR-Library); Crainic, Perboli and Tadei (2008); Phillipson and Chiscop (2021); Pilon, Gugole and Massarenti (2021); Romero et al. (2023); Cellini et al. (2024); Mommessin, Erlebach and Shakhlevich (2025).
