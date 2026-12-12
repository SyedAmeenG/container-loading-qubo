"""Day 3 tests: exact CP-SAT bound, candidates, MWIS QUBO, solvers, repair, and hybrid."""

from pathlib import Path

import numpy as np

from src.baseline import pack_meta_baseline, placement_support_ratio
from src.candidates import generate_candidates
from src.dataset import load_instance_json
from src.exact import solve_exact_cpsat
from src.feasibility import boxes_overlap, check_solution
from src.hybrid import run_hybrid
from src.model import Container, Package
from src.qubo import build_mwis_qubo
from src.repair import repair_selection
from src.solvers import solve

PROCESSED_DIR = Path(__file__).resolve().parent.parent / "data" / "processed"


def test_exact_bound_ge_baseline_on_small() -> None:
    container, packages, _ = load_instance_json(PROCESSED_DIR / "small.json")
    baseline_sol, _ = pack_meta_baseline(container, packages, min_support=0.75)
    base_util = (sum(pl.volume for pl in baseline_sol.placements) / container.volume) * 100.0

    exact_res = solve_exact_cpsat(
        container, packages, baseline_hint=baseline_sol, time_limit_s=15.0, num_workers=4
    )
    assert exact_res.status in ("OPTIMAL", "FEASIBLE")
    assert exact_res.bound_pct + 1e-6 >= base_util
    assert exact_res.utilisation_pct + 1e-6 >= base_util


def test_candidates_in_bounds_and_orientation_valid() -> None:
    container, packages, _ = load_instance_json(PROCESSED_DIR / "small.json")
    pkg_map = {p.id: p for p in packages}
    cset = generate_candidates(container, packages, k_per_box=20, n_random=10, seed=0)
    assert len(cset.candidates) > 0
    for cand in cset.candidates:
        pkg = pkg_map[cand.package_id]
        assert 0 <= cand.x and cand.x + cand.dx <= container.length
        assert 0 <= cand.y and cand.y + cand.dy <= container.width
        assert 0 <= cand.z and cand.z + cand.dz <= container.height
        assert (cand.dx, cand.dy, cand.dz) in pkg.orientations()


def test_independent_set_is_overlap_free_property() -> None:
    rng = np.random.default_rng(7)
    container = Container(length=100, width=100, height=100, max_weight=5000.0)
    packages = [
        Package(
            id=f"P-{i:02d}",
            length=int(rng.integers(20, 45)),
            width=int(rng.integers(20, 45)),
            height=int(rng.integers(20, 45)),
            weight=50.0,
            vertical_allowed=(True, True, True),
        )
        for i in range(6)
    ]
    cset = generate_candidates(container, packages, k_per_box=10, n_random=10, seed=1)
    edge_set = set(cset.conflict_edges)

    # Greedily build 20 random maximal independent sets and verify no box duplicates & no overlaps
    n = len(cset.candidates)
    for trial in range(20):
        order = np.random.default_rng(100 + trial).permutation(n)
        indep: list[int] = []
        for idx in order.tolist():
            if all((min(idx, prev), max(idx, prev)) not in edge_set for prev in indep):
                indep.append(idx)
        pls = [cset.candidates[i].to_placement() for i in indep]
        ids = [pl.package_id for pl in pls]
        assert len(ids) == len(set(ids))
        for a_i in range(len(pls)):
            for b_i in range(a_i + 1, len(pls)):
                assert boxes_overlap(pls[a_i], pls[b_i]) is False


def test_qubo_ground_state_is_independent_set_brute_force() -> None:
    container = Container(length=20, width=20, height=20, max_weight=1000.0)
    packages = [
        Package("A-01", 10, 10, 10, 1.0, (True, True, True)),
        Package("B-01", 10, 10, 10, 1.0, (True, True, True)),
        Package("C-01", 10, 10, 10, 1.0, (True, True, True)),
    ]
    cset = generate_candidates(container, packages, k_per_box=4, n_random=5, seed=0)
    assert len(cset.candidates) <= 20
    qubo_model = build_mwis_qubo(cset, penalty_mode="per_edge")
    exact_res = solve(qubo_model.bqm, backend="exact")
    best_sample = exact_res.sampleset.first.sample
    chosen = [idx for idx, val in best_sample.items() if int(val) == 1]

    edge_set = set(cset.conflict_edges)
    for a in range(len(chosen)):
        for b in range(a + 1, len(chosen)):
            u, v = min(chosen[a], chosen[b]), max(chosen[a], chosen[b])
            assert (u, v) not in edge_set


def test_repair_always_feasible_and_supported() -> None:
    container, packages, _ = load_instance_json(PROCESSED_DIR / "small.json")
    cset = generate_candidates(container, packages, k_per_box=15, n_random=10, seed=0)
    qubo_model = build_mwis_qubo(cset)

    # Deliberately select ALL candidates (massive duplicates, overlaps, overweight, unsupported)
    all_selected = list(range(len(cset.candidates)))
    rep_res = repair_selection(
        all_selected,
        cset.candidates,
        qubo_model.weights,
        container,
        packages,
        min_support=0.75,
        method_name="repair_stress",
    )
    report = check_solution(rep_res.solution, packages)
    assert report.is_feasible is True
    for idx, pl in enumerate(rep_res.solution.placements):
        sup = placement_support_ratio(
            pl, rep_res.solution.placements[:idx] + rep_res.solution.placements[idx + 1 :]
        )
        assert sup + 1e-9 >= 0.75


def test_backends_interchangeable_and_warm_start() -> None:
    container, packages, _ = load_instance_json(PROCESSED_DIR / "small.json")
    cset = generate_candidates(container, packages, k_per_box=15, n_random=10, seed=0)
    qubo_model = build_mwis_qubo(cset)

    for backend in ("sa", "tabu"):
        res = solve(qubo_model.bqm, backend=backend, seed=0, num_reads=10)
        assert len(res.sampleset) > 0
        assert res.solver_time_s >= 0.0

    baseline_sol, _ = pack_meta_baseline(container, packages, min_support=0.75)
    base_util = (sum(pl.volume for pl in baseline_sol.placements) / container.volume) * 100.0
    warm_res = run_hybrid(
        container,
        packages,
        variant="hybrid_warm",
        backend="sa",
        seed=0,
        num_reads=30,
        k_per_box=20,
        n_random_candidates=10,
    )
    assert warm_res.final_violations == 0
    assert warm_res.utilisation_pct + 1e-6 >= base_util
