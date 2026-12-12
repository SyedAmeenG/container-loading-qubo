# Technical Report: Hybrid QUBO vs. Extreme-Point Heuristic for 3D Container-Loading Optimisation

## 1. Problem Definition and Scope

This proof of concept evaluates whether a hybrid classical-quantum workflow—combining heuristic candidate generation, a Maximum-Weight Independent Set (MWIS) Quadratic Unconstrained Binary Optimisation (QUBO) formulation, and deterministic repair—can improve 3D single-container loading over a strong classical Extreme-Point (EP) baseline.

- **Geometry & units:** Container dimensions, box dimensions, and placements `(x, y, z, dx, dy, dz)` are integer centimetres, with origin `(0, 0, 0)` at the back-bottom-left corner (`x` = length, `y` = width, `z` = height).
- **Container & payload:** Illustrative brief container `590 × 235 × 239 cm` (`33.1373 m³`), default max payload `21,700 kg`. Processed benchmarks use `500 kg/m³` cargo density so `small`, `medium`, and `large` cube out on volume (break-even density `21,700 / 33.14 ≈ 655 kg/m³`), while `large_weight_stress` lowers max payload to `12,000 kg` (`72.43%` volume cap).
- **Physical & feasibility rules:** Every final solution must pass `src.feasibility.check_solution` (in-bounds, allowed orientation, unique box IDs, strict non-overlap with face-touching permitted, payload limit) **and** maintain `support_ratio >= 0.75` for every placed box (at least 75% of base area resting on the floor `z = 0` or top faces of boxes at `z2 = z`). Detailed crush/load-bearing limits (`Package.load_bearing`) are stored for provenance only and are out of scope.
- **No quantum advantage claimed:** All QUBO runs execute on classical simulated annealing (`SimulatedAnnealingSampler`) and tabu search (`TabuSampler`), alongside a small-scale Pegasus(16) minor-embedding feasibility study and an 11-variable QAOA interface check.

## 2. Related Work

- **Classical 3D packing & size measures:** Crainic, Perboli & Tadei (2008) introduced the Extreme-Point (EP) constructive framework adopted for our baseline (`src/baseline.py`) and candidate generator (`src/candidates.py`). Mommessin, Erlebach & Shakhlevich (2025) systematically evaluated scalar size measures (`volume`, $L_\infty$, $L_1$, $L_2$) for vector/bin packing, which directly motivates our four EP sort rules and meta-baseline selector.
- **Container-loading benchmarks:** Bischoff & Ratcliff's OR-Library `wtpack1`–`wtpack7` problems and Ratcliff & Bischoff (1998) provide the base box dimensions and vertical-orientation flags from which `small`, `medium`, `large`, and `large_weight_stress` are sampled and scaled.
- **QUBO formulations for 3D/multimodal packing:** Phillipson & Chiscop (2021) and Pilon, Gugole & Massarenti (2021) formulated container and aircraft loading as QUBOs, while Romero et al. (2023) studied hybrid quantum-annealer workflows for real-world bin packing and Cellini, Macaluso & Lombardi (2024) proposed QAL-BP using augmented Lagrangian penalties. Rather than discretising the entire 3D space into $O(L W H)$ voxel binaries (which explodes qubit counts), our work follows a candidate-placement conflict-graph MWIS reduction.
- **Related / future ML & knowledge-reuse directions:** Deep reinforcement learning approaches such as One4Many-StablePacker (Gao et al.) and knowledge-reuse heuristics (Fang et al.) address multi-item sequence/orientation learning without QUBO penalty tuning and represent natural classical comparators for future extensions.

## 3. Mathematical Formulation (Conflict-Graph MWIS QUBO)

Let $V = \{1, \dots, N\}$ denote the reduced set of feasible candidate placements `(package_id, x, y, z, dx, dy, dz)`. We associate a binary variable $x_i \in \{0, 1\}$ with each candidate $i \in V$ and construct the conflict graph $G = (V, E)$, where $(i, j) \in E$ iff candidates $i$ and $j$ belong to the same `package_id` or overlap strictly in 3D.

### 3.1 Objective and Penalty Bound

We minimise the MWIS QUBO energy (`src/qubo.py`):
$$E(x) = -\sum_{i \in V} w_i x_i + \sum_{(i, j) \in E} \lambda_{ij} x_i x_j, \qquad w_i = \frac{v_i}{V_{\text{container}}} + \alpha \left(1 - \frac{z_i}{H}\right)$$
with $\alpha = 0.02$ rewarding lower placements. In `"per_edge"` mode, $\lambda_{ij} = \min(w_i, w_j) + \varepsilon$ ($\varepsilon = 10^{-3}$).

**Proof sketch that every ground state is an independent set:** Suppose $x^*$ minimises $E(x)$ and violates an edge $(i, j) \in E$ ($x_i^* = x_j^* = 1$). Without loss of generality assume $w_i \le w_j$, so $\lambda_{ij} > w_i$. Flipping $x_i^* : 1 \to 0$ changes the energy by
$$\Delta E = +w_i - \lambda_{ij} - \sum_{k \neq j,\, (i,k) \in E} \lambda_{ik} x_k^* \le w_i - \lambda_{ij} = -\varepsilon < 0,$$
contradicting optimality of $x^*$. Hence every minimum-energy state contains at most one candidate per box and zero pairwise overlaps.

### 3.2 Constraints Handled Outside the QUBO

Two constraints are intentionally delegated to the repair pipeline (`src/repair.py`) rather than quadratic QUBO penalties:
1. **Payload limit ($\sum m_i x_i \le W_{\max}$):** A global knapsack term introduces dense $O(|V|^2)$ couplings with wide coefficient range, degrading SA mixing and hardware embedding.
2. **Base support (`support_ratio >= 0.75`):** Support at $z > 0$ depends on the simultaneous presence of supporting boxes beneath `(x, y)`—a multi-body condition not expressible as a pairwise conflict edge.

## 4. Algorithms Implemented

1. **Extreme-Point Baseline & Meta-Baseline (`src/baseline.py`):** Deterministic EP first-fit with origin-ward `-z/-y/-x` projection (`min_support = 0.75`) over `("volume", "linf", "l1", "l2")`; `pack_meta_baseline` selects the best rule by packed volume, then `n_packed`.
2. **CP-SAT Relaxation (`src/exact.py`):** OR-Tools CP-SAT with 6 separation booleans per pair, gram-precision weight limit, baseline hints, `60 s` limit, `8` workers, and **no support constraint**—yielding a valid upper bound on the supported problem.
3. **Candidate Generation (`src/candidates.py`):** Runs the 4 baseline rules plus 30 seeded random-order EP passes (`min_support = 0.75`), deduplicates evaluated and placed candidates, keeps `baseline_meta` placements first, and caps at `K = 40` per box via orientation round-robin ordered by `(z, y, x)`.
4. **Hybrid Variants (`src/hybrid.py`, `src/solvers.py`):**
   - `hybrid_cold`: 100-read SA (`num_sweeps = 1000`, `per_edge` QUBO) from scratch.
   - `hybrid_warm`: 100-read SA warm-started from `baseline_meta` with `WARM_SA_BETA_RANGE = (15.0, 150.0)`.
   - `hybrid_iter`: `hybrid_warm` followed by up to 3 refresh rounds regenerating candidates for unpacked boxes on residual EPs.
   - `hybrid_tabu`: 100-read `TabuSampler` from scratch for comparison against SA.
5. **Six-Stage Repair (`src/repair.py`):** Applied to the top-10 distinct lowest-energy samples per run: (1) deduplicate boxes, (2) drop lowest-$w_i$ overlapping boxes, (3) drop lowest-$w_i$ boxes if overweight, (4) iteratively drop lowest-support box `< 0.75`, (5) `-z/-y/-x` gravity compaction, and (6) `fill_remaining` greedy EP fill.

## 5. Experiments and Results

All values below are generated directly from `experiments/results/*.csv` (`docs/results.md`, 5 seeds `[0..4]`).

### 5.1 Main Comparison and Gap to CP-SAT Bound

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

*(Note: `hybrid_iter` produced identical mean/best results to `hybrid_warm` across all 4 instances, indicating that iterative refresh rounds did not improve upon the initial warm-started top-10 repaired layout.)*

![Utilisation Comparison](../experiments/figures/fig_utilisation.png)
![Gap to Bound](../experiments/figures/fig_gap_to_bound.png)

### 5.2 Honest Interpretation: Where Hybrid Helps vs. Where It Does Not

1. **Where the hybrid helps:** On `small` and `medium`, the QUBO candidate selection unlocks non-greedy combinations that outperform `baseline_meta`. On `small`, `hybrid_tabu` reaches the exact `72.18%` CP-SAT optimum on all 5 seeds (`+10.83 pp` over `baseline_meta`'s `61.35%`), and SA reaches `72.18%` best (`70.81%` mean). On `medium`, best hybrid reaches `77.99%` (`+8.17 pp` over `baseline_meta`'s `69.82%`), and `hybrid_tabu` averages `72.73%`. On `large`, best-of-5 seeds for every hybrid variant hits `74.46%` (`+3.39 pp` over `baseline_meta`'s `71.08%`).
2. **Where the hybrid does NOT help (mean SA on `large` and `large_weight_stress`):** On `large`, `hybrid_cold` averages `68.85%` (`-2.22 pp` vs `baseline_meta`) and `hybrid_warm`/`iter` average `65.59%` (`-5.48 pp`). On `large_weight_stress`, `baseline_meta` (`71.08%`) already sits within `1.35 pp` of the `72.43%` weight ceiling in `0.049 s`, beating the mean of all stochastic hybrid methods (`64.86%–70.62%`), though best SA reaches `72.31%`.
3. **Role of repair and warm start:** As shown in `docs/analysis_invalid.md` and `fig_raw_vs_repaired.png`, raw SA feasibility before repair is near `0%` (`0.0%–0.2%`). In `hybrid_warm`, `WARM_SA_BETA_RANGE = (15.0, 150.0)` was too hot for $\varepsilon = 0.001$ ($\exp(-15 \times 0.001) \approx 98.5\%$ flip acceptance), creating `53.6–54.6` raw violations on `large` and `large_weight_stress`. Consequently, almost all final feasibility and much of the solution quality on `large` comes from the 6-stage repair + `fill_remaining` rather than raw SA alone. By contrast, `hybrid_tabu` achieved `0` overlap/duplicate violations across all 20 runs (`7%–10.4%` raw feasibility on geometric sets).
4. **Penalty sweep (`lambda_sweep.csv`):** Across 8 global factors `[0.25..5.0]` on `medium` and `large`, `per_edge` achieved the highest mean repaired utilisation (`71.81%` on `medium`, `66.64%` on `large`), because global scaling over-penalises light boxes and pushes raw energy positive (`+4.27` at factor `5.0`).

![Raw vs Repaired](../experiments/figures/fig_raw_vs_repaired.png)
![Lambda Sweep](../experiments/figures/fig_lambda_sweep.png)
![Runtime Breakdown](../experiments/figures/fig_runtime.png)

## 6. Hardware Readiness (`Pegasus(16)` Minor Embedding)

Using `minorminer.find_embedding` onto `dwave_networkx.pegasus_graph(16)` (`120 s` timeout for full QUBOs; `30 s` for 3 draws per subgraph size):

- **Full QUBOs fail to embed:** `small` (`240` vars, `17,359` edges, density `0.6053`), `medium` (`413` vars, `34,586` edges, density `0.4065`), and `large` / `large_weight_stress` (`676` vars, `81,637` edges, density `0.3578`) all failed (`0` mapped within `120 s`).
- **Induced subgraph scaling:** Subgraphs of size `20, 40, 60, 80, 100, 150` embedded in `100%` of draws, with max chain length growing from `2–3` (at 20 vars) to `43–61` on `medium` (`3,043–3,477` qubits) and `29–37` on `large` (`2,180–2,470` qubits) at `150` variables. At `200` variables, all draws timed out at `30 s`.
- **Implication:** Direct monolithic QPU embedding breaks down above `~150–180` logical variables at `0.36–0.41` density; real QPU execution would require sparser candidate sets (`K <= 10–15`) or iterative subproblem decomposition (`fig_qaoa.png` demonstrates the Qiskit `Statevector` interface on an 11-variable, 25-edge gap sub-QUBO).

![Pegasus Embedding Scaling](../experiments/figures/fig_embedding.png)
![QAOA Interface Demo](../experiments/figures/fig_qaoa.png)

## 7. Limitations

- **Single-container scope:** Evaluates 4 synthetic instances (`10–20` boxes) scaled from OR-Library `wtpack`; does not handle multi-container fleet packing.
- **Support proxy vs. physics:** `min_support >= 0.75` prevents floating boxes without modelling crush strength (`load_bearing`), centre-of-gravity balance, or stacking fragility.
- **Relaxed ground-truth bound:** CP-SAT omits support and timed out at `60 s` on `medium` (`98.84%` bound) and `large` (`100.00%` bound).
- **Candidate-set restriction:** Restricting to `K = 40` EP candidates per box excludes non-EP continuum placements.
- **Classical simulation only:** No physical quantum annealer or gate-based QPU was executed; no quantum advantage is claimed.

## 8. Recommendation & Next Experiments

**Verdict:** On small-to-medium instances (`10–15` boxes), the candidate-MWIS + Tabu/SA + repair hybrid demonstrates measurable gains over `baseline_meta` (`+8.17` to `+10.83 pp` best, `+2.9` to `+10.8 pp` mean for Tabu) at `1–9 s` cost. On `20`-box instances (`large`), raw SA noise under small $\varepsilon = 0.001$ currently erodes mean quality below the `43 ms` deterministic baseline unless Tabu or multi-start best-of-5 selection is used. **Further development is warranted only with solver/schedule fixes and subproblem decomposition**, specifically:
1. Increase `WARM_SA_BETA_RANGE` (e.g. `(200.0, 2000.0)`) or increase $\varepsilon$ / use Tabu-seeded local search so warm starts preserve the baseline basin.
2. Benchmark **iterative decomposition** capped at `<= 120` variables per sub-QUBO (`K <= 12`, `~1,500–2,000` Pegasus qubits) to test genuine hardware-embeddable subproblems.
3. Add a CP-SAT `min_support >= 0.75` constraint on `small` and `medium` to tighten the true supported optimality gap.
