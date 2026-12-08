# 3D Container-Loading Optimisation (PoC)

A 5-day proof of concept evaluating baseline heuristics and QUBO-based solvers for 3D container-loading optimisation on OR-Library benchmarks.

**Environment:** Python 3.12.5 (`.venv`)

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

If raw OR-Library files are not present in `data/raw/`, fetch them first:

```powershell
.\.venv\Scripts\python.exe scripts/download_data.py
```

## Commands

1. Build processed test instances (`small`, `medium`, `large`, `large_weight_stress`):

```powershell
.\.venv\Scripts\python.exe scripts/build_datasets.py
```

2. Run the Extreme-Point baseline and generate CSV results + 3D HTML figures:

```powershell
.\.venv\Scripts\python.exe -m scripts.run_baseline --instances data/processed/*.json --rules volume linf l1 l2 --repeats 5
```

3. Run the unit test suite:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
