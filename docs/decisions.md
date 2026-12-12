# Architecture and Design Decisions

## Environment

- Python 3.12.5 (`.venv`)

## Units and Coordinate System

- **Geometry units:** All container dimensions, box dimensions, and placement coordinates are **integer centimetres**.
- **Weight units:** Box weights and container max payload are **floating-point kilograms (kg)**. Load-bearing limits from the raw dataset are in **kg/cm²**.
- **Coordinate system:** Origin `(0, 0, 0)` is at the **back-bottom-left** corner of the container:
  - `x` = length (`[0, container.length]`)
  - `y` = width (`[0, container.width]`)
  - `z` = height / vertical (`[0, container.height]`)
- **Placement representation:** Min corner `(x, y, z)` plus oriented dimensions `(dx, dy, dz)`, giving upper bounds `(x2, y2, z2) = (x + dx, y + dy, z + dz)`.

## Test Container and Payload

- **Default container:** `590 x 235 x 239 cm` (`33.13735 m³`, ~`33.14 m³`), max payload `21,700 kg`.
- Both dimensions and max payload are configurable on `Container` and are labelled as **illustrative test values from the project brief**.

## Feasibility Rules and Scoring Metric

- **Touching faces allowed:** Two placements overlap if and only if their intervals overlap strictly (`a.x < b.x2 and b.x < a.x2`, etc.) on **all three** axes. Shared faces/edges/corners are valid.
- **Load-bearing out of scope:** `Package.load_bearing` is parsed and stored for reporting/provenance only and is **not enforced** during feasibility checks (out of scope per project brief).
- **Scoring metric:**
  - Primary: **Volume utilisation %** (`packed_volume / container.volume * 100`).
  - Tie-breaker: **Number of boxes packed** (`n_packed`).

## Dataset Citation, Sampling, Scaling, and Density

- **Citation:** M.S.W. Ratcliff and E.E. Bischoff, *"Allowing for weight considerations in container loading"*, OR Spektrum 20 (1998) 65–71; data from J.E. Beasley's OR-Library (`wtpack1`–`wtpack7`).
- **Raw file structure & safety:** Verified across all 7 files (`700` problems, `7,300` box-type rows): 100 problems concatenated per file with no file-level count line and no per-problem seed/ID line. Raw files are write-once (`download_data.py` has no overwrite path; SHA-256 hashes are recorded in `data/raw/CHECKSUMS.txt`).
- **Processed density (`500 kg/m³`) and cube-out rationale:**
  - Processed test instances use **`density_kg_m3 = 500 kg/m³`** (`weight_kg = volume_m3 * 500`).
  - Break-even density of the test container is `21,700 / 33.14 ≈ 655 kg/m³`.
  - At `500 kg/m³`, the cargo **"cubes out"** (volume is the binding constraint before payload), matching the brief's volume-utilisation objective.
  - By contrast, the raw OR-Library source data's own rule is `1,000 kg/m³` (`weight_kg = volume_cm3 / 1000`, verified to `0.005 kg` max diff across all `7,300` raw rows); at `1,000 kg/m³` the `21,700 kg` payload would cap utilisation at `~65.5%`, turning the task into a weight knapsack rather than 3D geometric packing.
- **Weight-limit stress case (`large_weight_stress.json`):** Uses the exact same boxes as `large.json` (`n=20`, `500 kg/m³`) with `max_payload_kg = 12,000 kg` so payload binds at `12,000 / 500 = 24.0 m³` (`72.43%` of container volume) to test weight-constrained behaviour.
- **Sampling & scaling (`seed=42`, `problem_index=0`, `target_fill=1.2`):**
  - `sample_instance` uses `numpy.random.default_rng(seed)`, picking 1 random box from each type when `n_boxes >= n_types` and sampling remaining boxes without replacement.
  - `scale_instance` applies one common scale factor `s` to all dimensions, rounds to integer cm, recomputes weights via `volume_m3 * density_kg_m3`, and clamps `s` if needed so every box fits inside the container in at least one allowed orientation:
    - `small.json` (`wtpack1.txt`, `n=10`, 3 types): `s = 2.4044`
    - `medium.json` (`wtpack3.txt`, `n=15`, 8 types): `s = 2.0973`
    - `large.json` (`wtpack6.txt`, `n=20`, 15 types): `s = 2.0064`
    - `large_weight_stress.json` (`wtpack6.txt`, `n=20`, `max_payload_kg=12000`): `s = 2.0064`
  - *Scale-factor note:* These scale factors (`2.40 / 2.10 / 2.01`) differ slightly from an independent estimate (`2.39 / 1.97 / 1.96`) because `sample_instance` selects a random box index within each box type before sampling remaining indices, producing a slightly different raw box volume total for `seed=42`.

## Day 2: Extreme-Point Baseline, Meta-Baseline, and Upper Bounds

- **Extreme-Point (EP) first-fit heuristic (`src/baseline.py`):**
  - Follows Crainic, Perboli & Tadei (2008): maintains a list of candidate anchor points initialized to `[(0, 0, 0)]`.
  - After placing a box of size `(dx, dy, dz)` at `(x, y, z)`, spawns `(x + dx, y, z)`, `(x, y + dy, z)`, and `(x, y, z + dz)`, plus their origin-ward projections (`-z` onto floor or supporting top face, then `-y`, then `-x` onto nearest box face or wall). Retains both original and projected points, removing duplicates, out-of-container points, and points strictly inside placed boxes.
- **Sort rules and size-measure mapping:**
  - Following Mommessin, Erlebach & Shakhlevich (2025, *Computers & Operations Research*), packages are sorted descending by scalar size measures (with ascending `package.id` tie-breaking):
    - `"volume"`: `L * W * H` (product measure)
    - `"linf"`: `max(L, W, H)` ($L_\infty$ norm / longest edge)
    - `"l1"`: `L + W + H` ($L_1$ norm / sum of dimensions)
    - `"l2"`: `L^2 + W^2 + H^2` (squared $L_2$ norm)
- **Placement preference:** For each package, evaluate all `(EP, allowed_orientation)` pairs satisfying container bounds, strict non-overlap, and payload capacity; select the feasible pair minimizing `(z, y, x, orientation_index)` (bottom-back-left preference).
- **Base support (primary setting `min_support = 0.75`):** Although detailed load-bearing physics (`Package.load_bearing`) remains out of scope per the brief, running with `min_support = 0.0` allowed physically impossible fully floating boxes (`support_min = 0.000` on `large` and `large_weight_stress` for `linf` and `l2`). Therefore, **`min_support = 0.75` is the primary evaluation setting** (at least 75% of each box's base area must rest on the floor or placed box top faces), while `min_support = 0.0` is retained for comparison (`_nosupport` figures and CSV rows). The same `min_support = 0.75` rule will be enforced on the hybrid solver for a fair comparison.
- **Meta-baseline (`pack_meta_baseline`):** Runs EP first-fit across `("volume", "linf", "l1", "l2")` and selects the best solution by highest utilisation % (packed volume), tie-broken by `n_packed`, then rule order.
- **Upper bounds and gap (`src/metrics.py`):**
  - `volume_upper_bound_pct`: `min(100, total_box_volume / container_volume * 100)`.
  - `weight_upper_bound_pct`: fractional 0-1 knapsack relaxation ordered by `volume / weight` descending up to `container.max_weight`, expressed as `%` of container volume and capped at `100%`.
  - `upper_bound_pct = min(volume_upper_bound_pct, weight_upper_bound_pct)`, and `gap_pct = upper_bound_pct - utilisation_pct`.

## Day 3: Exact Relaxation, MWIS QUBO, Warm-Start SA, and Repair

- **CP-SAT exact relaxation (`src/exact.py`):** Models integer-cm boundaries, allowed orientations, 6-boolean pairwise non-overlap, and gram-precision payload limit (`60 s` limit, `8` workers, hinted by `baseline_meta`), intentionally **omitting** `min_support >= 0.75`. Because any valid supported solution is also feasible for this relaxation, the CP-SAT optimum / dual bound is a valid **upper bound** on the supported problem.
- **Candidate generation (`src/candidates.py`):** Combines 4 deterministic EP rules + 30 seeded random-order EP runs (`min_support = 0.75`), collects all feasible evaluated and placed `(box, orientation, position)` tuples, deduplicates, always retains the `baseline_meta` placements, and caps at `K = 40` candidates per box via orientation round-robin ordered by lowest `(z, y, x)`. Conflict edges `(i, j)` link same-box candidates or geometrically overlapping boxes.
- **MWIS QUBO penalty bound proof sketch (`src/qubo.py`):**
  - Energy is $E(x) = -\sum_i w_i x_i + \sum_{(i, j) \in E} \lambda_{ij} x_i x_j$ with $w_i = v_i / V_{\text{container}} + \alpha (1 - z_i / H) > 0$ ($\alpha = 0.02$).
  - **Claim:** If $\lambda_{ij} > \min(w_i, w_j)$ for every $(i, j) \in E$ (implemented as $\lambda_{ij} = \min(w_i, w_j) + \varepsilon$ with $\varepsilon = 10^{-3}$ in `"per_edge"` mode), then every minimum-energy state $x^*$ is an independent set on $G = (V, E)$.
  - **Proof sketch:** Suppose for contradiction that $x^*$ violates some conflict edge $(i, j) \in E$ with $x_i^* = x_j^* = 1$. Assume without loss of generality $w_i \le w_j$, so $\lambda_{ij} > w_i$. Flipping $x_i^* : 1 \to 0$ changes the objective by $\Delta E = +w_i - \lambda_{ij} x_j^* - \sum_{k \neq j, (i,k) \in E} \lambda_{ik} x_k^* \le w_i - \lambda_{ij} < 0$ (since $\lambda_{ik} \ge 0$ and $x_k^* \in \{0, 1\}$). Dropping the lighter endpoint strictly lowers energy, contradicting minimality of $x^*$.
  - **Weight limit note:** The container payload cap is global (not pairwise) and is enforced in the repair pipeline rather than via dense all-to-all quadratic slack terms.
- **SA warm-start beta range (`src/solvers.py`):** Cold SA uses `dwave-samplers` default schedule; `hybrid_warm` and `hybrid_iter` pass the `baseline_meta` binary selection as `initial_states` with cooler `WARM_SA_BETA_RANGE = (15.0, 150.0)` so local neighbourhoods around the baseline are explored without immediately randomising the warm start at high temperature.
- **Six-stage deterministic repair (`src/repair.py`):** (1) deduplicate box IDs keeping highest $w_i$, (2) drop lowest-$w_i$ overlapping box until overlap-free, (3) drop lowest-$w_i$ box until within payload, (4) iteratively drop lowest-support box with `< 0.75` until stable, (5) gravity compaction (`-z`, `-y`, `-x`) preserving validity & `>= 0.75` support, (6) greedy EP fill of remaining unpacked boxes (`fill_remaining`).


