# Experiment Results (Generated from CSVs)

## Table 1: Main Comparison

| Instance | Method | Util Mean (%) | Util Std (%) | Util Best (%) | Packed (mean / best) | Total Time (s) | Solver Time (s) | Raw Viol. (mean) | Final Viol. |
| --- | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| small | exact | 72.18 | 0.00 | 72.18 | 5.0 / 5/10 | 0.854 | 0.854 | 0.00 | 0 |
| small | baseline_meta | 61.35 | 0.00 | 61.35 | 5.0 / 5/10 | 0.007 | 0.007 | 0.00 | 0 |
| small | hybrid_cold | 70.81 | 3.05 | 72.18 | 5.0 / 5/10 | 3.981 | 3.693 | 2.40 | 0 |
| small | hybrid_warm | 70.81 | 3.05 | 72.18 | 5.0 / 5/10 | 1.321 | 1.064 | 6.80 | 0 |
| small | hybrid_iter | 70.81 | 3.05 | 72.18 | 5.0 / 5/10 | 1.423 | 1.118 | 6.80 | 0 |
| small | hybrid_tabu | 72.18 | 0.00 | 72.18 | 5.0 / 5/10 | 2.524 | 2.267 | 1.00 | 0 |
| medium | exact | 84.80 | 0.00 | 84.80 | 12.0 / 12/15 | 60.147 | 60.147 | 0.00 | 0 |
| medium | baseline_meta | 69.82 | 0.00 | 69.82 | 8.0 / 8/15 | 0.013 | 0.013 | 0.00 | 0 |
| medium | hybrid_cold | 70.44 | 4.25 | 74.09 | 10.2 / 11/15 | 8.733 | 8.066 | 5.00 | 0 |
| medium | hybrid_warm | 71.33 | 6.76 | 77.99 | 10.4 / 12/15 | 3.155 | 2.511 | 28.60 | 0 |
| medium | hybrid_iter | 71.33 | 6.76 | 77.99 | 10.4 / 12/15 | 3.348 | 2.568 | 28.60 | 0 |
| medium | hybrid_tabu | 72.73 | 3.71 | 77.99 | 10.4 / 11/15 | 3.848 | 3.122 | 2.40 | 0 |
| large | exact | 87.33 | 0.00 | 87.33 | 17.0 / 17/20 | 60.173 | 60.173 | 0.00 | 0 |
| large | baseline_meta | 71.08 | 0.00 | 71.08 | 13.0 / 13/20 | 0.043 | 0.043 | 0.00 | 0 |
| large | hybrid_cold | 68.85 | 7.09 | 74.46 | 13.0 / 15/20 | 23.620 | 21.458 | 7.80 | 0 |
| large | hybrid_warm | 65.59 | 8.77 | 74.46 | 13.0 / 14/20 | 7.810 | 6.095 | 53.60 | 0 |
| large | hybrid_iter | 65.59 | 8.77 | 74.46 | 13.0 / 14/20 | 9.059 | 6.553 | 53.60 | 0 |
| large | hybrid_tabu | 71.95 | 3.08 | 74.46 | 12.6 / 14/20 | 8.210 | 5.730 | 0.80 | 0 |
| large_weight_stress | exact | 72.43 | 0.00 | 72.43 | 8.0 / 8/20 | 2.085 | 2.085 | 0.00 | 0 |
| large_weight_stress | baseline_meta | 71.08 | 0.00 | 71.08 | 13.0 / 13/20 | 0.049 | 0.049 | 0.00 | 0 |
| large_weight_stress | hybrid_cold | 67.70 | 6.08 | 72.31 | 11.8 / 15/20 | 23.941 | 21.424 | 8.40 | 0 |
| large_weight_stress | hybrid_warm | 64.86 | 7.90 | 72.30 | 12.4 / 14/20 | 5.998 | 4.669 | 54.60 | 0 |
| large_weight_stress | hybrid_iter | 64.86 | 7.90 | 72.30 | 12.4 / 14/20 | 6.014 | 4.535 | 54.60 | 0 |
| large_weight_stress | hybrid_tabu | 70.62 | 2.04 | 72.12 | 11.6 / 13/20 | 5.182 | 3.827 | 1.40 | 0 |

## Table 2: Gap to Unsupported CP-SAT Bound

| Instance | Method | Util Mean (%) | Exact Bound (%) | Gap to Bound (%) | Raw Feas. Rate |
| --- | --- | ---: | ---: | ---: | ---: |
| small | exact | 72.18 | 72.18 | 0.00 | 100.0% |
| small | baseline_meta | 61.35 | 72.18 | 10.83 | 100.0% |
| small | hybrid_cold | 70.81 | 72.18 | 1.37 | 0.0% |
| small | hybrid_warm | 70.81 | 72.18 | 1.37 | 0.0% |
| small | hybrid_iter | 70.81 | 72.18 | 1.37 | 0.0% |
| small | hybrid_tabu | 72.18 | 72.18 | 0.00 | 9.4% |
| medium | exact | 84.80 | 98.84 | 14.04 | 100.0% |
| medium | baseline_meta | 69.82 | 98.84 | 29.02 | 100.0% |
| medium | hybrid_cold | 70.44 | 98.84 | 28.40 | 0.2% |
| medium | hybrid_warm | 71.33 | 98.84 | 27.51 | 0.0% |
| medium | hybrid_iter | 71.33 | 98.84 | 27.51 | 0.0% |
| medium | hybrid_tabu | 72.73 | 98.84 | 26.12 | 10.4% |
| large | exact | 87.33 | 100.00 | 12.67 | 100.0% |
| large | baseline_meta | 71.08 | 100.00 | 28.92 | 100.0% |
| large | hybrid_cold | 68.85 | 100.00 | 31.15 | 0.0% |
| large | hybrid_warm | 65.59 | 100.00 | 34.41 | 0.0% |
| large | hybrid_iter | 65.59 | 100.00 | 34.41 | 0.0% |
| large | hybrid_tabu | 71.95 | 100.00 | 28.05 | 7.0% |
| large_weight_stress | exact | 72.43 | 72.43 | 0.00 | 100.0% |
| large_weight_stress | baseline_meta | 71.08 | 72.43 | 1.35 | 100.0% |
| large_weight_stress | hybrid_cold | 67.70 | 72.43 | 4.73 | 0.0% |
| large_weight_stress | hybrid_warm | 64.86 | 72.43 | 7.56 | 0.0% |
| large_weight_stress | hybrid_iter | 64.86 | 72.43 | 7.56 | 0.0% |
| large_weight_stress | hybrid_tabu | 70.62 | 72.43 | 1.80 | 0.4% |

## Table 3: QUBO Sizes and Pegasus(16) Minor Embedding

| Instance | n_vars | n_edges | Density | Pegasus(16) Success | Qubits Used | Max Chain | Mean Chain | Note |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | --- |
| small | 240 | 17359 | 0.6053 | False | 0 | 0 | 0.00 | embedding incomplete (0/240 nodes mapped within 120.0s) |
| medium | 413 | 34586 | 0.4065 | False | 0 | 0 | 0.00 | embedding incomplete (0/413 nodes mapped within 120.0s) |
| large | 676 | 81637 | 0.3578 | False | 0 | 0 | 0.00 | embedding incomplete (0/676 nodes mapped within 120.0s) |
| large_weight_stress | 676 | 81637 | 0.3578 | False | 0 | 0 | 0.00 | embedding incomplete (0/676 nodes mapped within 120.0s) |

## Table 4: Lambda Penalty Sweep Summary

| Instance | Mode | lam Factor | Raw Feasible Rate | Mean Raw Energy | Final Util (%) |
| --- | --- | ---: | ---: | ---: | ---: |
| large | global | 0.25 | 0.0% | -0.7838 | 64.49 |
| large | global | 0.50 | 0.0% | -0.3434 | 60.42 |
| large | global | 0.75 | 0.0% | -0.0747 | 61.24 |
| large | global | 1.00 | 0.0% | 0.1991 | 56.66 |
| large | global | 1.50 | 0.0% | 0.7235 | 59.67 |
| large | global | 2.00 | 0.2% | 1.2346 | 54.89 |
| large | global | 3.00 | 0.0% | 2.1961 | 58.83 |
| large | global | 5.00 | 0.2% | 4.2743 | 60.25 |
| large | per_edge | per_edge | 0.0% | -0.7622 | 66.64 |
| medium | global | 0.25 | 0.0% | -0.8003 | 66.71 |
| medium | global | 0.50 | 0.0% | -0.4174 | 67.33 |
| medium | global | 0.75 | 0.4% | -0.2006 | 69.31 |
| medium | global | 1.00 | 0.6% | 0.0048 | 66.86 |
| medium | global | 1.50 | 0.2% | 0.4668 | 71.62 |
| medium | global | 2.00 | 0.4% | 0.8914 | 67.40 |
| medium | global | 3.00 | 0.4% | 1.7467 | 64.86 |
| medium | global | 5.00 | 0.2% | 3.5039 | 66.67 |
| medium | per_edge | per_edge | 0.0% | -0.7063 | 71.81 |

