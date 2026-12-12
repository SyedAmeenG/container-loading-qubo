"""Hybrid QUBO + repair pipeline (cold, warm-start, iterative refresh, and tabu)."""

from __future__ import annotations

from dataclasses import dataclass, field
import logging
import time

from src.baseline import placement_support_ratio
from src.candidates import Candidate, CandidateSet, generate_candidates
from src.feasibility import check_solution, find_overlaps_numpy
from src.model import Container, Package, PackingSolution, Placement
from src.qubo import QUBOModel, build_mwis_qubo
from src.repair import repair_selection
from src.solvers import solve

logger = logging.getLogger(__name__)


@dataclass
class RawSampleDiagnostics:
    """Violation counts and feasibility flags evaluated on a raw QUBO bitstring."""

    is_independent_set: bool
    is_full_feasible: bool
    n_overlap_pairs: int
    n_duplicate_boxes: int
    n_unsupported_boxes: int
    weight_excess_kg: float


@dataclass
class HybridResult:
    """Full output, diagnostics, and split timings for a hybrid solver run."""

    solution: PackingSolution
    variant: str
    backend: str
    seed: int
    utilisation_pct: float
    n_packed: int
    independent_set_rate: float
    full_feasible_rate: float
    raw_overlap_pairs: int
    raw_duplicate_boxes: int
    raw_unsupported_boxes: int
    raw_weight_excess_kg: float
    raw_utilisation_pct: float
    mean_raw_energy: float
    final_violations: int
    used_baseline_safeguard: bool
    iter_rounds_executed: int
    iter_candidates_added: int
    iter_rounds_improved: int
    iter_round_logs: list[dict[str, float | int]] = field(default_factory=list)
    t_candidates: float = 0.0
    t_qubo: float = 0.0
    t_solver: float = 0.0
    t_repair: float = 0.0
    t_total: float = 0.0
    n_vars: int = 0
    n_edges: int = 0
    density: float = 0.0


def evaluate_raw_sample(
    selected_indices: list[int],
    candidates: list[Candidate],
    container: Container,
    min_support: float = 0.75,
) -> RawSampleDiagnostics:
    """Evaluate independence, support, and payload violations on a raw QUBO sample."""
    seen_ids: set[str] = set()
    dup_count = 0
    for idx in selected_indices:
        pid = candidates[idx].package_id
        if pid in seen_ids:
            dup_count += 1
        else:
            seen_ids.add(pid)

    placements = [candidates[idx].to_placement() for idx in selected_indices]
    n_overlaps = len(find_overlaps_numpy(placements))
    is_indep = dup_count == 0 and n_overlaps == 0

    total_wt = sum(candidates[idx].weight for idx in selected_indices)
    weight_excess = max(0.0, total_wt - container.max_weight)

    n_unsup = 0
    for i, pl in enumerate(placements):
        sup = placement_support_ratio(pl, placements[:i] + placements[i + 1 :])
        if sup + 1e-9 < min_support:
            n_unsup += 1

    is_full = is_indep and n_unsup == 0 and weight_excess <= 1e-9
    return RawSampleDiagnostics(
        is_independent_set=is_indep,
        is_full_feasible=is_full,
        n_overlap_pairs=n_overlaps,
        n_duplicate_boxes=dup_count,
        n_unsupported_boxes=n_unsup,
        weight_excess_kg=weight_excess,
    )


def _distinct_top_k_samples(sampleset, k: int = 10) -> list[list[int]]:
    """Return up to k distinct lowest-energy selected-index lists from a SampleSet."""
    ordered = sampleset.aggregate()
    records = sorted(
        zip(ordered.record.sample, ordered.record.energy),
        key=lambda item: float(item[1]),
    )
    variables = list(ordered.variables)
    distinct: list[list[int]] = []
    seen_tuples: set[tuple[int, ...]] = set()
    for sample_arr, _ in records:
        chosen = tuple(
            sorted(int(variables[pos]) for pos, val in enumerate(sample_arr) if int(val) == 1)
        )
        if chosen not in seen_tuples:
            seen_tuples.add(chosen)
            distinct.append(list(chosen))
            if len(distinct) >= k:
                break
    return distinct


def _repair_top_k(
    sampleset,
    candidates: list[Candidate],
    weights: list[float],
    container: Container,
    packages: list[Package],
    k_repair: int,
    min_support: float,
    method_name: str,
    prefix_placed: list[Placement] | None = None,
    safeguard_selection: list[int] | None = None,
) -> tuple[PackingSolution, float, bool]:
    """Repair top-k distinct lowest-energy samples (+ optional baseline safeguard)."""
    t0 = time.perf_counter()
    top_selections = _distinct_top_k_samples(sampleset, k=k_repair)
    if not top_selections:
        top_selections = [[]]

    prefix = list(prefix_placed) if prefix_placed is not None else []
    prefix_ids = {pl.package_id for pl in prefix}

    def _repair_one(sel: list[int]) -> PackingSolution:
        if prefix:
            combined_cands = list(candidates)
            combined_weights = list(weights)
            prefix_indices: list[int] = []
            pkg_map = {p.id: p for p in packages}
            for pl in prefix:
                idx = len(combined_cands)
                prefix_indices.append(idx)
                combined_cands.append(
                    Candidate(
                        index=idx,
                        package_id=pl.package_id,
                        x=pl.x,
                        y=pl.y,
                        z=pl.z,
                        dx=pl.dx,
                        dy=pl.dy,
                        dz=pl.dz,
                        volume=pl.volume,
                        weight=pkg_map[pl.package_id].weight,
                        is_baseline_meta=True,
                    )
                )
                combined_weights.append(10.0)
            filtered_sel = [i for i in sel if candidates[i].package_id not in prefix_ids]
            res = repair_selection(
                prefix_indices + filtered_sel,
                combined_cands,
                combined_weights,
                container,
                packages,
                min_support=min_support,
                method_name=method_name,
            )
            return res.solution

        res = repair_selection(
            sel,
            candidates,
            weights,
            container,
            packages,
            min_support=min_support,
            method_name=method_name,
        )
        return res.solution

    best_sa_sol: PackingSolution | None = None
    best_sa_score: tuple[int, int] = (-1, -1)
    for sel in top_selections:
        sol = _repair_one(sel)
        score = (sum(pl.volume for pl in sol.placements), len(sol.placements))
        if score > best_sa_score:
            best_sa_score = score
            best_sa_sol = sol

    assert best_sa_sol is not None
    used_safeguard = False
    best_sol = best_sa_sol

    if safeguard_selection is not None:
        safe_sol = _repair_one(safeguard_selection)
        safe_score = (sum(pl.volume for pl in safe_sol.placements), len(safe_sol.placements))
        if safe_score > best_sa_score:
            used_safeguard = True
            best_sol = safe_sol
            logger.info("Warm-start baseline safeguard produced the final answer for %s.", method_name)

    return best_sol, time.perf_counter() - t0, used_safeguard


def run_hybrid(
    container: Container,
    packages: list[Package],
    variant: str = "hybrid_warm",
    backend: str = "sa",
    seed: int = 0,
    num_reads: int = 100,
    k_repair: int = 10,
    k_per_box: int = 40,
    n_random_candidates: int = 30,
    min_support: float = 0.75,
    max_refresh_rounds: int = 3,
    penalty_mode: str = "per_edge",
    lam_factor: float = 1.0,
    alpha: float = 0.02,
    num_sweeps: int = 1000,
    precomputed_cset: CandidateSet | None = None,
    precomputed_qubo: QUBOModel | None = None,
) -> HybridResult:
    """Run one of hybrid_cold, hybrid_warm, or hybrid_iter on an instance."""
    t_start = time.perf_counter()

    if variant not in ("hybrid_cold", "hybrid_warm", "hybrid_iter"):
        raise ValueError(f"Unknown hybrid variant: {variant!r}")

    # 1. Candidates
    if precomputed_cset is not None:
        cset = precomputed_cset
        t_candidates = 0.0
    else:
        cset = generate_candidates(
            container,
            packages,
            k_per_box=k_per_box,
            n_random=n_random_candidates,
            min_support=min_support,
            seed=seed,
        )
        t_candidates = cset.generation_time_s

    # 2. QUBO
    if precomputed_qubo is not None:
        qubo_model = precomputed_qubo
        t_qubo = 0.0
    else:
        qubo_model = build_mwis_qubo(
            cset, alpha=alpha, penalty_mode=penalty_mode, lam_factor=lam_factor
        )
        t_qubo = qubo_model.build_time_s

    # 3. Initial state for warm-start variants
    init_state: dict[int, int] | None = None
    safeguard_sel: list[int] | None = None
    if variant in ("hybrid_warm", "hybrid_iter"):
        base_set = set(cset.baseline_candidate_indices)
        init_state = {i: (1 if i in base_set else 0) for i in range(qubo_model.n_vars)}
        safeguard_sel = list(cset.baseline_candidate_indices)

    # 4. Solve QUBO
    solve_res = solve(
        qubo_model.bqm,
        backend=backend,
        seed=seed,
        num_reads=num_reads,
        initial_state=init_state,
        num_sweeps=num_sweeps,
    )
    t_solver = solve_res.solver_time_s

    # Compute independent_set_rate & full_feasible_rate across ALL reads
    variables = list(solve_res.sampleset.variables)
    n_indep_reads = 0
    n_full_reads = 0
    total_reads = 0
    energy_weighted_sum = 0.0
    lowest_diag: RawSampleDiagnostics | None = None
    lowest_raw_util_pct = 0.0
    best_energy = float("inf")

    for sample_arr, energy, num_occ in zip(
        solve_res.sampleset.record.sample,
        solve_res.sampleset.record.energy,
        solve_res.sampleset.record.num_occurrences,
    ):
        chosen = [int(variables[pos]) for pos, val in enumerate(sample_arr) if int(val) == 1]
        diag = evaluate_raw_sample(chosen, cset.candidates, container, min_support=min_support)
        occ = int(num_occ)
        total_reads += occ
        energy_weighted_sum += float(energy) * occ
        if diag.is_independent_set:
            n_indep_reads += occ
        if diag.is_full_feasible:
            n_full_reads += occ
        if float(energy) < best_energy:
            best_energy = float(energy)
            lowest_diag = diag
            lowest_raw_util_pct = (
                (sum(cset.candidates[idx].volume for idx in chosen) / container.volume) * 100.0
                if container.volume > 0
                else 0.0
            )

    indep_rate = (n_indep_reads / total_reads) if total_reads > 0 else 0.0
    full_rate = (n_full_reads / total_reads) if total_reads > 0 else 0.0
    mean_raw_energy = (energy_weighted_sum / total_reads) if total_reads > 0 else 0.0
    if lowest_diag is None:
        lowest_diag = RawSampleDiagnostics(True, True, 0, 0, 0, 0.0)

    # 5. Repair top-K distinct lowest-energy reads (+ safeguard for warm variants)
    best_sol, t_repair, used_safeguard = _repair_top_k(
        solve_res.sampleset,
        cset.candidates,
        qubo_model.weights,
        container,
        packages,
        k_repair=k_repair,
        min_support=min_support,
        method_name=variant if backend == "sa" else f"{variant}_{backend}",
        safeguard_selection=safeguard_sel,
    )

    # 6. Iterative refresh rounds for hybrid_iter (unfix upper/smaller cavity to allow repacking)
    iter_rounds_executed = 0
    iter_candidates_added = 0
    iter_rounds_improved = 0
    iter_round_logs: list[dict[str, float | int]] = []

    if variant == "hybrid_iter":
        for rnd in range(max_refresh_rounds):
            util_before = (sum(pl.volume for pl in best_sol.placements) / container.volume) * 100.0
            # Unfix up to 4 highest-z / smallest-volume boxes so the QUBO can repack the cavity
            n_unfix = min(4, max(1, len(best_sol.placements) // 3))
            ranked = sorted(best_sol.placements, key=lambda pl: (pl.z, -pl.volume, pl.package_id))
            fixed_prefix = ranked[:-n_unfix] if len(ranked) > n_unfix else []
            fixed_ids = {pl.package_id for pl in fixed_prefix}
            free_pkgs = [p for p in packages if p.id not in fixed_ids]
            if not free_pkgs:
                break

            sub_cset = generate_candidates(
                container,
                free_pkgs,
                k_per_box=min(k_per_box, 20),
                n_random=min(n_random_candidates, 15),
                min_support=min_support,
                seed=seed + 100 + rnd,
                fixed_placed=fixed_prefix,
                baseline_solution=best_sol,
            )
            t_candidates += sub_cset.generation_time_s
            iter_rounds_executed += 1
            n_sub_cands = len(sub_cset.candidates)
            iter_candidates_added += n_sub_cands
            if n_sub_cands == 0:
                iter_round_logs.append(
                    {
                        "round": rnd + 1,
                        "candidates_added": 0,
                        "util_before": util_before,
                        "util_after": util_before,
                        "improved": 0,
                    }
                )
                break

            sub_qubo = build_mwis_qubo(
                sub_cset, alpha=alpha, penalty_mode=penalty_mode, lam_factor=lam_factor
            )
            t_qubo += sub_qubo.build_time_s

            sub_base_set = set(sub_cset.baseline_candidate_indices)
            sub_init = {i: (1 if i in sub_base_set else 0) for i in range(sub_qubo.n_vars)}
            sub_solve = solve(
                sub_qubo.bqm,
                backend=backend,
                seed=seed + 100 + rnd,
                num_reads=max(20, num_reads // 2),
                initial_state=sub_init,
                num_sweeps=num_sweeps,
            )
            t_solver += sub_solve.solver_time_s

            cand_sol, dt_rep, _ = _repair_top_k(
                sub_solve.sampleset,
                sub_cset.candidates,
                sub_qubo.weights,
                container,
                packages,
                k_repair=k_repair,
                min_support=min_support,
                method_name=best_sol.method_name,
                prefix_placed=fixed_prefix,
                safeguard_selection=sub_cset.baseline_candidate_indices,
            )
            t_repair += dt_rep

            new_score = (sum(pl.volume for pl in cand_sol.placements), len(cand_sol.placements))
            cur_score = (sum(pl.volume for pl in best_sol.placements), len(best_sol.placements))
            improved = 1 if new_score > cur_score else 0
            if improved:
                best_sol = cand_sol
                iter_rounds_improved += 1
            util_after = (sum(pl.volume for pl in best_sol.placements) / container.volume) * 100.0
            iter_round_logs.append(
                {
                    "round": rnd + 1,
                    "candidates_added": n_sub_cands,
                    "util_before": util_before,
                    "util_after": util_after,
                    "improved": improved,
                }
            )
            if not improved:
                break

    # Guarantee final solution passes check_solution & support >= 0.75
    report = check_solution(best_sol, packages)
    final_violations = (
        len(report.boundary_violations)
        + len(report.overlap_violations)
        + len(report.duplicate_package_ids)
        + len(report.invalid_orientation_ids)
        + len(report.unknown_package_ids)
        + (0 if report.weight_ok else 1)
    )
    if final_violations > 0 or not report.is_feasible:
        raise RuntimeError(f"Hybrid solution failed check_solution: {report}")

    for idx, pl in enumerate(best_sol.placements):
        sup = placement_support_ratio(pl, best_sol.placements[:idx] + best_sol.placements[idx + 1 :])
        if sup + 1e-9 < min_support:
            raise RuntimeError(f"Hybrid solution box {pl.package_id} has support {sup:.3f} < {min_support}")

    t_total = time.perf_counter() - t_start
    best_sol.metadata["runtime_s"] = t_total
    best_sol.metadata["seed"] = seed
    best_sol.metadata["raw_utilisation_pct"] = lowest_raw_util_pct
    best_sol.metadata["mean_raw_energy"] = mean_raw_energy
    best_sol.metadata["used_baseline_safeguard"] = used_safeguard
    best_sol.metadata["iter_rounds_executed"] = iter_rounds_executed
    best_sol.metadata["iter_candidates_added"] = iter_candidates_added
    best_sol.metadata["iter_rounds_improved"] = iter_rounds_improved
    best_sol.metadata["iter_round_logs"] = iter_round_logs

    return HybridResult(
        solution=best_sol,
        variant=variant,
        backend=backend,
        seed=seed,
        utilisation_pct=report.utilisation_pct,
        n_packed=report.n_packed,
        independent_set_rate=indep_rate,
        full_feasible_rate=full_rate,
        raw_overlap_pairs=lowest_diag.n_overlap_pairs,
        raw_duplicate_boxes=lowest_diag.n_duplicate_boxes,
        raw_unsupported_boxes=lowest_diag.n_unsupported_boxes,
        raw_weight_excess_kg=lowest_diag.weight_excess_kg,
        raw_utilisation_pct=lowest_raw_util_pct,
        mean_raw_energy=mean_raw_energy,
        final_violations=final_violations,
        used_baseline_safeguard=used_safeguard,
        iter_rounds_executed=iter_rounds_executed,
        iter_candidates_added=iter_candidates_added,
        iter_rounds_improved=iter_rounds_improved,
        iter_round_logs=iter_round_logs,
        t_candidates=t_candidates,
        t_qubo=t_qubo,
        t_solver=t_solver,
        t_repair=t_repair,
        t_total=t_total,
        n_vars=qubo_model.n_vars,
        n_edges=qubo_model.n_edges,
        density=qubo_model.density,
    )
