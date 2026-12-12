# Analysis of Invalid Raw QUBO Placements (`docs/analysis_invalid.md`)

All counts below come directly from `experiments/results/hybrid_results.csv` (20 runs per method across `small`, `medium`, `large`, and `large_weight_stress` with seeds `0..4`, 100 reads per run). After the 6-stage repair pipeline, **every run in every method achieved `final_violations = 0`** and `support_min >= 0.75`.

## 1. Raw Violation Counts Before Repair (Lowest-Energy Sample per Run)

| Method | Total Runs | Mean Raw Feas. Rate | Overlap Pairs (sum) | Duplicate Boxes (sum) | Unsupported Boxes (sum) | Weight-Overruns (runs > 0 kg) | Total Raw Violations (sum) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hybrid_cold` (SA) | 20 | 0.05% | 44 | 19 | 52 | 5 (`large_weight_stress`) | 118 |
| `hybrid_warm` (SA) | 20 | 0.00% | 464 | 149 | 98 | 12 | 718 |
| `hybrid_iter` (SA) | 20 | 0.00% | 464 | 149 | 98 | 12 | 718 |
| `hybrid_tabu` (Tabu) | 20 | 6.80% | 0 | 0 | 26 | 2 (`large_weight_stress`) | 28 |

*(Note: `raw_total_violations` counts `overlap_pairs + duplicate_boxes + unsupported_boxes + 1{weight_excess_kg > 0}` per run.)*

## 2. Why Each Violation Type Occurs in Raw Samples

1. **Unsupported boxes (`52` in `hybrid_cold`, `98` in `hybrid_warm`/`hybrid_iter`, `26` in `hybrid_tabu`):**
   Even when a raw sample is a strict independent set (as in **100% of `hybrid_tabu` lowest-energy reads**, which had `0` overlaps and `0` duplicates), `min_support >= 0.75` is a **multi-box conditional geometric constraint**: candidate `c` placed at `z > 0` was feasible during candidate generation only *conditional on* the specific lower boxes present in that EP trace. When the QUBO drops or swaps one of those lower boxes for another box/orientation, `c` loses its base support. Because the pairwise MWIS conflict graph cannot encode multi-body conditional support, repair step 4 iteratively prunes unsupported boxes (`< 0.75`).

2. **Weight overruns (`12,000 kg` stress case and multi-selection):**
   Container payload is a **global knapsack constraint**, intentionally omitted from the QUBO (to avoid dense all-to-all quadratic slack terms). Consequently, on `large_weight_stress`, `hybrid_cold` exceeded `12,000 kg` on all 5 seeds (mean excess `998.0 kg`), and `hybrid_tabu` exceeded `12,000 kg` on 2 of 5 seeds (mean excess `96.2 kg`), before repair step 3 pruned lowest-$w_i$ boxes down to `<= 12,000 kg`.

3. **Overlap pairs & duplicate boxes in SA (`hybrid_cold` vs. `hybrid_warm`/`hybrid_iter`):**
   - `hybrid_tabu` never violated any conflict edge (`0` overlap pairs, `0` duplicates across all 20 runs), proving that the `"per_edge"` penalty ($\lambda_{ij} = \min(w_i, w_j) + \varepsilon$ with $\varepsilon = 0.001$) **does** make independent sets strictly lower in energy.
   - However, under `per_edge`, adding a conflicting edge only raises energy by $\Delta E \ge \varepsilon = 0.001$.
   - In `hybrid_cold`, default SA leaves small residual thermal noise (`44` overlap pairs, `19` duplicates across 20 runs; raw utilisation `~76.6%` before repair vs. `~68–71%` after).
   - In `hybrid_warm` / `hybrid_iter`, `WARM_SA_BETA_RANGE = (15.0, 150.0)` proved **too hot** for $\varepsilon = 0.001$: at $\beta_{\text{start}} = 15.0$, flipping an extra conflicting candidate from $0 \to 1$ has Metropolis acceptance $\exp(-15 \times 0.001) \approx 98.5\%$, flooding the warm-started layout with extra boxes (`raw_utilisation_pct` up to `92.96%`, `53.6–54.6` violations on `large` / `large_weight_stress`). Repair then stripped boxes down, leaving `hybrid_warm`/`hybrid_iter` identical and worse on mean than `baseline_meta` on `large` (`65.59%` vs. `71.08%`), while `hybrid_tabu` (`71.95%`) beat `baseline_meta`.
