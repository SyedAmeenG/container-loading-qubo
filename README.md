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

## Day 1 Commands

1. Build processed test instances (`small.json`, `medium.json`, `large.json`):

```powershell
.\.venv\Scripts\python.exe scripts/build_datasets.py
```

2. Run the unit test suite:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
