"""OR-Tools CP-SAT exact ground-truth / upper-bound solver (without support constraint).

Note on relaxation:
    This CP-SAT model enforces integer-cm boundaries, allowed orientations,
    pairwise non-overlap (via 6 separation booleans), and payload limits,
    but intentionally omits the min_support >= 0.75 constraint. Its optimum (and
    dual bound) is therefore a valid UPPER BOUND for the supported problem.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import math
from pathlib import Path
import time

from ortools.sat.python import cp_model
import pandas as pd

from src.baseline import pack_meta_baseline
from src.dataset import load_instance_json
from src.feasibility import check_solution
from src.model import Container, Package, PackingSolution, Placement


@dataclass(frozen=True)
class ExactResult:
    """Result summary from CP-SAT exact/bounded optimisation."""

    status: str
    best_objective: int
    best_bound: float
    utilisation_pct: float
    bound_pct: float
    n_packed: int
    runtime_s: float
    solution: PackingSolution


def solve_exact_cpsat(
    container: Container,
    packages: list[Package],
    baseline_hint: PackingSolution | None = None,
    time_limit_s: float = 60.0,
    num_workers: int = 8,
) -> ExactResult:
    """Solve the unsupported 3D container-loading MILP/CP-SAT relaxation.

    Args:
        container: Target container bounds and payload limit.
        packages: Candidate packages.
        baseline_hint: Optional feasible PackingSolution used as a warm-start hint.
            If None, ``pack_meta_baseline(..., min_support=0.75)`` is used.
        time_limit_s: Solver wall-clock time limit in seconds (default 60.0).
        num_workers: Number of parallel CP-SAT search workers (default 8).

    Returns:
        ``ExactResult`` containing status, objective, dual bound, percentages, and solution.
    """
    t0 = time.perf_counter()
    if baseline_hint is None:
        baseline_hint, _ = pack_meta_baseline(container, packages, min_support=0.75)

    model = cp_model.CpModel()
    n = len(packages)
    L, W, H = container.length, container.width, container.height

    present: list[cp_model.IntVar] = []
    x_vars: list[cp_model.IntVar] = []
    y_vars: list[cp_model.IntVar] = []
    z_vars: list[cp_model.IntVar] = []
    dx_vars: list[cp_model.IntVar] = []
    dy_vars: list[cp_model.IntVar] = []
    dz_vars: list[cp_model.IntVar] = []
    orient_vars_all: list[list[cp_model.IntVar]] = []
    orients_all: list[list[tuple[int, int, int]]] = []

    for i, pkg in enumerate(packages):
        fitting_orients = [
            (dx, dy, dz)
            for dx, dy, dz in pkg.orientations()
            if dx <= L and dy <= W and dz <= H
        ]
        orients_all.append(fitting_orients)

        p_var = model.NewBoolVar(f"present_{i}")
        present.append(p_var)

        x_v = model.NewIntVar(0, L, f"x_{i}")
        y_v = model.NewIntVar(0, W, f"y_{i}")
        z_v = model.NewIntVar(0, H, f"z_{i}")
        dx_v = model.NewIntVar(0, L, f"dx_{i}")
        dy_v = model.NewIntVar(0, W, f"dy_{i}")
        dz_v = model.NewIntVar(0, H, f"dz_{i}")

        x_vars.append(x_v)
        y_vars.append(y_v)
        z_vars.append(z_v)
        dx_vars.append(dx_v)
        dy_vars.append(dy_v)
        dz_vars.append(dz_v)

        if not fitting_orients:
            model.Add(p_var == 0)
            model.Add(x_v == 0)
            model.Add(y_v == 0)
            model.Add(z_v == 0)
            model.Add(dx_v == 0)
            model.Add(dy_v == 0)
            model.Add(dz_v == 0)
            orient_vars_all.append([])
            continue

        o_vars = [model.NewBoolVar(f"orient_{i}_{k}") for k in range(len(fitting_orients))]
        orient_vars_all.append(o_vars)

        model.Add(sum(o_vars) == p_var)
        model.Add(dx_v == sum(fitting_orients[k][0] * o_vars[k] for k in range(len(fitting_orients))))
        model.Add(dy_v == sum(fitting_orients[k][1] * o_vars[k] for k in range(len(fitting_orients))))
        model.Add(dz_v == sum(fitting_orients[k][2] * o_vars[k] for k in range(len(fitting_orients))))

        model.Add(x_v + dx_v <= L)
        model.Add(y_v + dy_v <= W)
        model.Add(z_v + dz_v <= H)

        # Symmetry breaking when box is not packed
        model.Add(x_v == 0).OnlyEnforceIf(p_var.Not())
        model.Add(y_v == 0).OnlyEnforceIf(p_var.Not())
        model.Add(z_v == 0).OnlyEnforceIf(p_var.Not())

    # Pairwise non-overlap via 6 separation booleans
    for i in range(n):
        if not orients_all[i]:
            continue
        for j in range(i + 1, n):
            if not orients_all[j]:
                continue
            s0 = model.NewBoolVar(f"sep_x1_{i}_{j}")
            s1 = model.NewBoolVar(f"sep_x2_{i}_{j}")
            s2 = model.NewBoolVar(f"sep_y1_{i}_{j}")
            s3 = model.NewBoolVar(f"sep_y2_{i}_{j}")
            s4 = model.NewBoolVar(f"sep_z1_{i}_{j}")
            s5 = model.NewBoolVar(f"sep_z2_{i}_{j}")

            model.Add(x_vars[i] + dx_vars[i] <= x_vars[j]).OnlyEnforceIf(s0)
            model.Add(x_vars[j] + dx_vars[j] <= x_vars[i]).OnlyEnforceIf(s1)
            model.Add(y_vars[i] + dy_vars[i] <= y_vars[j]).OnlyEnforceIf(s2)
            model.Add(y_vars[j] + dy_vars[j] <= y_vars[i]).OnlyEnforceIf(s3)
            model.Add(z_vars[i] + dz_vars[i] <= z_vars[j]).OnlyEnforceIf(s4)
            model.Add(z_vars[j] + dz_vars[j] <= z_vars[i]).OnlyEnforceIf(s5)

            model.AddBoolOr([s0, s1, s2, s3, s4, s5, present[i].Not(), present[j].Not()])

    # Weight limit in integer grams (1 kg = 1000 g)
    weights_g = [int(round(pkg.weight * 1000.0)) for pkg in packages]
    max_weight_g = int(math.floor(container.max_weight * 1000.0 + 1e-6))
    model.Add(sum(weights_g[i] * present[i] for i in range(n)) <= max_weight_g)

    # Objective: maximise packed volume (cm^3)
    volumes = [int(pkg.volume) for pkg in packages]
    model.Maximize(sum(volumes[i] * present[i] for i in range(n)))

    # Warm-start hints from baseline solution
    hint_map = {pl.package_id: pl for pl in baseline_hint.placements}
    for i, pkg in enumerate(packages):
        pl = hint_map.get(pkg.id)
        if pl is not None and (pl.dx, pl.dy, pl.dz) in orients_all[i]:
            model.AddHint(present[i], 1)
            model.AddHint(x_vars[i], pl.x)
            model.AddHint(y_vars[i], pl.y)
            model.AddHint(z_vars[i], pl.z)
            for k, orient in enumerate(orients_all[i]):
                model.AddHint(orient_vars_all[i][k], 1 if orient == (pl.dx, pl.dy, pl.dz) else 0)
        else:
            model.AddHint(present[i], 0)
            model.AddHint(x_vars[i], 0)
            model.AddHint(y_vars[i], 0)
            model.AddHint(z_vars[i], 0)
            for o_var in orient_vars_all[i]:
                model.AddHint(o_var, 0)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(time_limit_s)
    solver.parameters.num_search_workers = int(num_workers)

    status_code = solver.Solve(model)
    status_name = solver.StatusName(status_code)
    runtime_s = time.perf_counter() - t0

    placements: list[Placement] = []
    if status_code in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        for i, pkg in enumerate(packages):
            if solver.Value(present[i]) == 1:
                placements.append(
                    Placement(
                        package_id=pkg.id,
                        x=int(solver.Value(x_vars[i])),
                        y=int(solver.Value(y_vars[i])),
                        z=int(solver.Value(z_vars[i])),
                        dx=int(solver.Value(dx_vars[i])),
                        dy=int(solver.Value(dy_vars[i])),
                        dz=int(solver.Value(dz_vars[i])),
                    )
                )
        best_obj = int(round(solver.ObjectiveValue()))
    else:
        best_obj = 0

    best_bound = float(solver.BestObjectiveBound())
    util_pct = (sum(pl.volume for pl in placements) / container.volume) * 100.0
    bound_pct = min(100.0, (best_bound / container.volume) * 100.0) if container.volume > 0 else 0.0

    solution = PackingSolution(
        container=container,
        placements=placements,
        method_name="exact_cpsat",
        metadata={
            "status": status_name,
            "best_objective": best_obj,
            "best_bound": best_bound,
            "bound_pct": bound_pct,
            "runtime_s": runtime_s,
            "support_enforced": False,
        },
    )
    report = check_solution(solution, packages)
    if not report.is_feasible:
        raise RuntimeError(f"CP-SAT produced infeasible solution: {report}")

    return ExactResult(
        status=status_name,
        best_objective=best_obj,
        best_bound=best_bound,
        utilisation_pct=util_pct,
        bound_pct=bound_pct,
        n_packed=len(placements),
        runtime_s=runtime_s,
        solution=solution,
    )


def solve_mwis_exact_cpsat(
    weights: list[float],
    conflict_edges: list[tuple[int, int]],
    package_ids: list[str],
    time_limit_s: float = 20.0,
    num_workers: int = 8,
) -> tuple[list[int], str, float]:
    """Solve the Maximum-Weight Independent Set on a candidate conflict graph via CP-SAT.

    Used as the ``qubo_exact`` control to separate candidate-set quality from SA/Tabu
    annealer quality. Returns ``(selected_indices, status_name, solver_time_s)``.
    """
    t0 = time.perf_counter()
    n = len(weights)
    if n == 0:
        return [], "OPTIMAL", 0.0

    model = cp_model.CpModel()
    x = [model.NewBoolVar(f"x_{i}") for i in range(n)]

    # Group same-box constraints into at-most-one cliques for tighter propagation
    by_pkg: dict[str, list[int]] = {}
    for idx, pid in enumerate(package_ids):
        by_pkg.setdefault(pid, []).append(idx)
    for idxs in by_pkg.values():
        if len(idxs) > 1:
            model.AddAtMostOne([x[i] for i in idxs])

    for u, v in conflict_edges:
        if package_ids[u] != package_ids[v]:
            model.Add(x[u] + x[v] <= 1)

    scale = 1_000_000
    int_w = [int(round(w * scale)) for w in weights]
    model.Maximize(sum(int_w[i] * x[i] for i in range(n)))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(time_limit_s)
    solver.parameters.num_search_workers = int(num_workers)
    status_code = solver.Solve(model)
    status_name = solver.StatusName(status_code)
    dt = time.perf_counter() - t0

    if status_code in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        chosen = [i for i in range(n) if solver.Value(x[i]) == 1]
    else:
        chosen = []
    return chosen, status_name, dt


def run_all_exact(
    instances_dir: Path,
    out_csv: Path,
    time_limit_s: float = 60.0,
    num_workers: int = 8,
) -> pd.DataFrame:
    """Run CP-SAT exact solver on all 4 processed datasets and write exact_results.csv."""
    rows: list[dict[str, object]] = []
    for json_path in sorted(instances_dir.glob("*.json")):
        instance_name = json_path.stem
        container, packages, _ = load_instance_json(json_path)
        baseline_sol, _ = pack_meta_baseline(container, packages, min_support=0.75)
        res = solve_exact_cpsat(
            container,
            packages,
            baseline_hint=baseline_sol,
            time_limit_s=time_limit_s,
            num_workers=num_workers,
        )
        rows.append(
            {
                "instance": instance_name,
                "status": res.status,
                "best_objective": res.best_objective,
                "best_bound": res.best_bound,
                "utilisation_pct": res.utilisation_pct,
                "bound_pct": res.bound_pct,
                "n_packed": res.n_packed,
                "n_total": len(packages),
                "runtime_s": res.runtime_s,
                "time_limit_s": time_limit_s,
                "workers": num_workers,
                "note": "No support constraint (valid upper bound for min_support=0.75)",
            }
        )

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(out_csv, index=False)
    return df


def main() -> int:
    parser = argparse.ArgumentParser(description="Run CP-SAT exact relaxation on processed instances.")
    parser.add_argument("--time-limit", type=float, default=60.0)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    df = run_all_exact(
        repo_root / "data" / "processed",
        repo_root / "experiments" / "results" / "exact_results.csv",
        time_limit_s=args.time_limit,
        num_workers=args.workers,
    )
    print(df.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
