# 7-Minute Demo Script & Interview Q&A

## 7-Minute Talk Track

### 0:00–1:00 — Problem & Input Data
- **Say:** We are solving single-container 3D loading in integer centimetres with orientation restrictions, payload caps, and a `min_support >= 0.75` physical support proxy. Our 4 benchmark instances (`small`, `medium`, `large`, `large_weight_stress`) are sampled and scaled from Ratcliff & Bischoff's OR-Library `wtpack` problems at `500 kg/m³` density so cargo cubes out under the `21,700 kg` payload limit (break-even `~655 kg/m³`), while `large_weight_stress` lowers the payload to `12,000 kg` (`72.43%` bound) to stress weight constraints.
- **Command to show:**
  ```powershell
  .\.venv\Scripts\python.exe scripts/build_datasets.py
  ```
- **File to show:** `data/processed/small.json` (provenance block), `docs/decisions.md`, and Streamlit page **Overview**.

### 1:00–2:15 — Deterministic Extreme-Point Baseline
- **Say:** Our classical baseline is a deterministic Extreme-Point (EP) first-fit heuristic (Crainic et al., 2008) run across 4 size-measure sort rules (`volume`, `linf`, `l1`, `l2`; Mommessin et al., 2025) plus a `meta` selector. Setting `min_support = 0.75` eliminates floating boxes (`support_min = 0.000` seen under `0.0` on `large`), yielding `61.35%` (`small`), `69.82%` (`medium`), and `71.08%` (`large` / `large_weight_stress`).
- **Command to show:**
  ```powershell
  .\.venv\Scripts\python.exe -m scripts.run_baseline --repeats 5
  ```
- **Figure / App page to show:** `experiments/figures/baseline_large.png` (contrast with `experiments/figures/baseline_large_nosupport.png`, where unsupported boxes are outlined in red with `(!)`), or Streamlit page **3D Layout Viewer** (`baseline_meta`).

### 2:15–3:30 — Hybrid Pipeline (Candidates -> MWIS QUBO -> Solver -> Repair)
- **Say:** Rather than encoding a full 3D voxel grid into qubits, we generate a reduced candidate set (`<= 40` feasible `(box, orientation, EP)` placements per box across 4 baseline + 30 random EP traces), build a pairwise conflict graph (same box or 3D overlap) in NumPy, and formulate a Maximum-Weight Independent Set (MWIS) QUBO with $\lambda_{ij} = \min(w_i, w_j) + \varepsilon$. We solve with SA / Tabu and run a 6-stage deterministic repair pipeline on the top-10 distinct lowest-energy reads so every output strictly passes `check_solution` and `support >= 0.75`.
- **Command to show:**
  ```powershell
  .\.venv\Scripts\python.exe -m scripts.run_experiments --quick
  ```
- **Figure / App page to show:** `experiments/figures/fig_raw_vs_repaired.png`, `experiments/figures/fig_lambda_sweep.png`, and Streamlit pages **Live Run** / **Penalty Sweep**.

### 3:30–4:45 — Final Layouts & 3D Visualisation
- **Say:** On `small`, hybrid SA best-of-5 and Tabu match the `72.18%` CP-SAT optimal bound (`+10.83 pp` over baseline's `61.35%`). On `medium`, best hybrid reaches `77.99%` (`+8.17 pp` over baseline's `69.82%`). On `large`, best hybrid reaches `74.46%` (`+3.39 pp`), though mean SA drops below baseline due to raw conflict noise before repair.
- **Figures / App page to show:** `experiments/figures/compare_layouts_small.png`, `experiments/figures/compare_layouts_medium.png`, `experiments/figures/rotate_small.gif`, and Streamlit page **3D Layout Viewer** (side-by-side compare mode).

### 4:45–6:00 — Quantitative Comparison & Hardware Readiness
- **Say:** We benchmark against an unsupported OR-Tools CP-SAT relaxation (valid upper bound), inspect why raw violations happen (`docs/analysis_invalid.md`), test minor embedding on D-Wave `Pegasus(16)` (`experiments/figures/fig_embedding.png`), and demonstrate Qiskit Statevector QAOA on an 11-variable gap sub-QUBO (`experiments/figures/fig_qaoa.png`) as an interface check only.
- **Commands to show:**
  ```powershell
  .\.venv\Scripts\python.exe -m scripts.make_tables
  .\.venv\Scripts\python.exe -m src.qaoa_demo
  ```
- **Figures / App page to show:** `experiments/figures/fig_utilisation.png`, `experiments/figures/fig_gap_to_bound.png`, `experiments/figures/fig_embedding.png`, `experiments/figures/fig_qaoa.png`, and Streamlit pages **Results** & **Hardware Readiness**.

### 6:00–7:00 — Honest Limitations & Next Steps
- **Say:** No quantum advantage is claimed: all hybrid runs used classical SA/Tabu simulators, dense conflict graphs exceed/stress Pegasus chain lengths, SA warm-start at `beta_start=15.0` is too hot relative to $\varepsilon = 0.001$, and `min_support = 0.75` is a geometric proxy rather than load-bearing physics. Next steps: cooler warm-start schedule / higher $\varepsilon$ or Tabu-first hybrid, and multi-container extensions.

---

## 10 Likely Interview Questions & Grounded Answers

1. **Why does $\lambda_{ij} > \min(w_i, w_j)$ guarantee every QUBO ground state is an independent set?**
   In $E(x) = -\sum_i w_i x_i + \sum_{(i,j)\in E} \lambda_{ij} x_i x_j$, if an optimal state $x^*$ had $x_i^* = x_j^* = 1$ on edge $(i, j)$ with $w_i \le w_j$, flipping $x_i^* : 1 \to 0$ changes energy by $\Delta E \le w_i - \lambda_{ij} < 0$, contradicting optimality (proven in `docs/decisions.md` and brute-force verified in `tests/test_day3.py`).

2. **Why repair the top-K (`K = 10`) distinct lowest-energy samples instead of only the single lowest-energy sample?**
   Because payload capacity and `min_support >= 0.75` are not in the pairwise QUBO. The lowest-energy raw bitstring may include an overweight or poorly supported box whose repair cascade drops several upper boxes, whereas the 2nd–10th lowest-energy distinct samples can repair to higher valid utilisation.

3. **Why did you enforce `min_support = 0.75` as the primary setting instead of `0.0`?**
   At `min_support = 0.0`, `ep_linf` and `ep_l2` placed elevated boxes with `support_min = 0.000` (floating/cantilevered) on `large` and `large_weight_stress`. Requiring `>= 0.75` base contact prevents physically impossible layouts while keeping detailed crush/load-bearing physics out of scope; the same rule is enforced across baseline and hybrid for fair comparison.

4. **Why do you report `hybrid_warm` separately from `hybrid_cold`, and why did `hybrid_warm` score lower on `large`?**
   Warm-starting injects the baseline solution so any gain over baseline must be distinguished from cold-start search. In `hybrid_warm`, `WARM_SA_BETA_RANGE = (15.0, 150.0)` was still too hot for $\varepsilon = 0.001$ ($\exp(-15 \times 0.001) \approx 98.5\%$ flip acceptance), causing `53.6` raw violations on `large` (`docs/analysis_invalid.md`) and pulling mean SA down (`65.59%`) even though best-of-5 reached `74.46%`.

5. **What does the OR-Tools CP-SAT bound relax, and why is it still valid?**
   `src/exact.py` enforces integer-cm boundaries, allowed orientations, 6-boolean non-overlap, and gram-exact payload limits, but omits `min_support >= 0.75`. Every feasible supported layout is also feasible in this relaxation, so CP-SAT's optimum/dual bound is a guaranteed upper bound on the supported problem.

6. **Why handle the payload limit in `repair.py` instead of inside the QUBO?**
   Encoding a knapsack inequality $\sum w_i^{\text{kg}} x_i \le W_{\max}$ into a QUBO adds slack variables and dense all-to-all $O(|V|^2)$ quadratic couplings with huge dynamic range, worsening SA mixing and hardware minor-embedding chain lengths. Pruning lowest-$w_i$ boxes in repair step 3 keeps the MWIS graph clean.

7. **Why did `hybrid_tabu` have `0` overlap/duplicate violations while SA had many?**
   `TabuSampler` enforces hard local search moves that rapidly eliminate positive-cost edge violations under `per_edge`, achieving `0` overlaps and `0` duplicates across all 20 runs (`docs/analysis_invalid.md`); its only remaining raw violations were multi-box support (`26`) and global payload (`2` runs on `large_weight_stress`).

8. **Why does `large_weight_stress` exist when `small/medium/large` use `500 kg/m³`?**
   At `500 kg/m³` (below the `~655 kg/m³` break-even density of `21,700 kg / 33.14 m³`), `small`, `medium`, and `large` cube out on volume. `large_weight_stress` drops `max_payload_kg` to `12,000 kg` (`72.43%` volume bound) to verify that the baseline, CP-SAT, and hybrid repair all respect a binding weight constraint.

9. **What did the `Pegasus(16)` minor-embedding experiment tell us?**
   `scripts/run_embedding.py` tests how candidate-set conflict graphs map onto physical D-Wave `Pegasus(16)` couplers, showing how chain lengths grow with variable count and density (`experiments/results/embedding.csv`), quantifying the hardware bottleneck before any real QPU run is claimed.

10. **What is the QAOA script proving, and what is it NOT proving?**
    `src/qaoa_demo.py` verifies our hand-derived QUBO-to-Ising mapping ($x = (1 - z)/2$) against `dimod` (`h_hand == -h_dimod`, exact energy match) and demonstrates Qiskit `Statevector` QAOA (`p=1, 2`) on an 11-variable gap sub-QUBO (`fig_qaoa.png`). It is strictly an interface demonstration on a toy subproblem, not a performance or scaling result.
