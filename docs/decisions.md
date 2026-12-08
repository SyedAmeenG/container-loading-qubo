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

- **Default container:** `590 x 235 x 239 cm` (`33.13735 m³`), max payload `21,700 kg`.
- Both dimensions and max payload are configurable on `Container` and are labelled as **illustrative test values from the project brief**.

## Feasibility Rules and Scoring Metric

- **Touching faces allowed:** Two placements overlap if and only if their intervals overlap strictly (`a.x < b.x2 and b.x < a.x2`, etc.) on **all three** axes. Shared faces/edges/corners are valid.
- **Load-bearing out of scope:** `Package.load_bearing` is parsed and stored for reporting/provenance only and is **not enforced** during feasibility checks (out of scope per project brief).
- **Scoring metric:**
  - Primary: **Volume utilisation %** (`packed_volume / container.volume * 100`).
  - Tie-breaker: **Number of boxes packed** (`n_packed`).

## Dataset Citation, Sampling, and Scaling

- **Citation:** M.S.W. Ratcliff and E.E. Bischoff, *"Allowing for weight considerations in container loading"*, OR Spektrum 20 (1998) 65–71; data from J.E. Beasley's OR-Library (`wtpack1`–`wtpack7`).
- **Raw file structure:** Verified across all 7 files (`700` problems, `7,300` box-type rows): 100 problems concatenated per file with no file-level count line and no per-problem seed/ID line.
- **Weight rule:** Verified on all `7,300` raw box-type rows that `weight_kg = volume_cm3 / 1000` (`max |weight - vol/1000| = 0.005000 kg`, corresponding to 2-decimal rounding of `1,000 kg/m³` density). Scaled boxes recompute weight using `volume_cm3 / 1000`.
- **Payload-vs-volume binding:** Under `1,000 kg/m³` box density and `21,700 kg` payload on a `33.13735 m³` container, the **weight limit binds at 65.49% container volume** (`21.7 m³`) before 100% geometric volume.
- **Sampling & scaling (`seed=42`, `problem_index=0`, `target_fill=1.2`):**
  - `sample_instance` uses `numpy.random.default_rng(seed)` and keeps at least one box per type when `n_boxes >= n_types`.
  - `scale_instance` applies one common scale factor `s` to all dimensions, rounds to integer cm, recomputes weights, and clamps `s` if needed so every box fits inside the container in at least one allowed orientation:
    - `small.json` (`wtpack1.txt`, `n=10`, 3 types): `s = 2.4044` (`39.720 m³`, `119.87%` fill, `39,720.24 kg`)
    - `medium.json` (`wtpack3.txt`, `n=15`, 8 types): `s = 2.0973` (`39.799 m³`, `120.10%` fill, `39,798.91 kg`)
    - `large.json` (`wtpack6.txt`, `n=20`, 15 types): `s = 2.0064` (`39.655 m³`, `119.67%` fill, `39,655.31 kg`)
