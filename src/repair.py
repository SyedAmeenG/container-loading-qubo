"""Six-stage deterministic repair pipeline for raw QUBO candidate selections."""

from __future__ import annotations

from dataclasses import dataclass, field

from src.baseline import fill_remaining, placement_support_ratio
from src.candidates import Candidate
from src.feasibility import boxes_overlap, check_solution, find_overlaps_numpy
from src.model import Container, Package, PackingSolution, Placement


@dataclass
class RepairResult:
    """Repaired PackingSolution along with step-by-step repair log."""

    solution: PackingSolution
    log: list[str] = field(default_factory=list)


def _all_supported(placements: list[Placement], min_support: float) -> bool:
    for idx, pl in enumerate(placements):
        sup = placement_support_ratio(pl, placements[:idx] + placements[idx + 1 :])
        if sup + 1e-9 < min_support:
            return False
    return True


def _compact_layout(
    placements: list[Placement],
    container: Container,
    packages: list[Package],
    min_support: float,
) -> tuple[list[Placement], int]:
    """Gravity compaction: move each box -z, then -y, then -x to nearest contact if valid."""
    current = list(placements)
    # Process bottom-up, back-to-front, left-to-right so supporting bases settle first
    order = sorted(range(len(current)), key=lambda i: (current[i].z, current[i].y, current[i].x))
    n_moves = 0

    for idx in order:
        pl = current[idx]
        others = [current[j] for j in range(len(current)) if j != idx]

        # Try -z down to floor or highest top face under (x, x2) x (y, y2), then -y, then -x
        new_z = pl.z
        z_targets = sorted(
            {0}
            | {
                o.z2
                for o in others
                if o.z2 <= pl.z and o.x < pl.x2 and pl.x < o.x2 and o.y < pl.y2 and pl.y < o.y2
            },
            reverse=True,
        )
        for tz in z_targets:
            if tz >= new_z:
                continue
            cand = Placement(pl.package_id, pl.x, pl.y, tz, pl.dx, pl.dy, pl.dz)
            if any(boxes_overlap(cand, o) for o in others):
                continue
            trial = list(current)
            trial[idx] = cand
            if _all_supported(trial, min_support) and check_solution(
                PackingSolution(container, trial, "compact"), packages
            ).is_feasible:
                current = trial
                pl = cand
                new_z = tz
                n_moves += 1
                break

        new_y = pl.y
        y_targets = sorted(
            {0}
            | {
                o.y2
                for o in others
                if o.y2 <= pl.y and o.x < pl.x2 and pl.x < o.x2 and o.z < pl.z2 and pl.z < o.z2
            }
        )
        for ty in y_targets:
            if ty >= new_y:
                continue
            cand = Placement(pl.package_id, pl.x, ty, pl.z, pl.dx, pl.dy, pl.dz)
            if any(boxes_overlap(cand, o) for o in others):
                continue
            trial = list(current)
            trial[idx] = cand
            if _all_supported(trial, min_support) and check_solution(
                PackingSolution(container, trial, "compact"), packages
            ).is_feasible:
                current = trial
                pl = cand
                new_y = ty
                n_moves += 1
                break

        new_x = pl.x
        x_targets = sorted(
            {0}
            | {
                o.x2
                for o in others
                if o.x2 <= pl.x and o.y < pl.y2 and pl.y < o.y2 and o.z < pl.z2 and pl.z < o.z2
            }
        )
        for tx in x_targets:
            if tx >= new_x:
                continue
            cand = Placement(pl.package_id, tx, pl.y, pl.z, pl.dx, pl.dy, pl.dz)
            if any(boxes_overlap(cand, o) for o in others):
                continue
            trial = list(current)
            trial[idx] = cand
            if _all_supported(trial, min_support) and check_solution(
                PackingSolution(container, trial, "compact"), packages
            ).is_feasible:
                current = trial
                pl = cand
                new_x = tx
                n_moves += 1
                break

    return current, n_moves


def repair_selection(
    selected_indices: list[int],
    candidates: list[Candidate],
    weights: list[float],
    container: Container,
    packages: list[Package],
    min_support: float = 0.75,
    method_name: str = "repaired",
) -> RepairResult:
    """Repair a raw candidate selection into a strictly feasible, well-supported solution.

    Steps (in fixed order):
        1) Drop duplicate boxes (keep highest-w candidate per package_id).
        2) Remove lowest-w overlapping candidate until overlap-free.
        3) Remove lowest-w box while total weight > container.max_weight.
        4) Iteratively remove boxes with support < min_support (lowest support first).
        5) Gravity compaction (-z, -y, -x) while keeping feasibility & support.
        6) Greedy EP fill of remaining unpacked boxes (descending volume).
    """
    log: list[str] = []

    # Step 1: drop duplicate boxes (keep highest-w candidate)
    best_per_box: dict[str, int] = {}
    dropped_dups = 0
    for idx in selected_indices:
        cand = candidates[idx]
        prev_idx = best_per_box.get(cand.package_id)
        if prev_idx is None:
            best_per_box[cand.package_id] = idx
        else:
            dropped_dups += 1
            if (weights[idx], -idx) > (weights[prev_idx], -prev_idx):
                best_per_box[cand.package_id] = idx
    active = list(best_per_box.values())
    log.append(f"1_dedup: dropped {dropped_dups} duplicate candidate(s), {len(active)} remaining")

    # Step 2: while overlapping pairs remain, remove the lowest-w candidate involved
    removed_overlap = 0
    while len(active) >= 2:
        pls = [candidates[i].to_placement() for i in active]
        overlaps = find_overlaps_numpy(pls)
        if not overlaps:
            break
        involved_ids = {pid for a, b in overlaps for pid in (a, b)}
        involved_pos = [
            pos for pos, idx in enumerate(active) if candidates[idx].package_id in involved_ids
        ]
        drop_pos = min(involved_pos, key=lambda pos: (weights[active[pos]], -active[pos]))
        active.pop(drop_pos)
        removed_overlap += 1
    log.append(f"2_overlap: removed {removed_overlap} overlapping box(es), {len(active)} remaining")

    # Step 3: while total weight > limit, remove the lowest-w box
    removed_weight = 0
    total_wt = sum(candidates[i].weight for i in active)
    while total_wt > container.max_weight + 1e-9 and active:
        drop_pos = min(range(len(active)), key=lambda pos: (weights[active[pos]], -active[pos]))
        total_wt -= candidates[active[drop_pos]].weight
        active.pop(drop_pos)
        removed_weight += 1
    log.append(
        f"3_weight: removed {removed_weight} overweight box(es), weight={total_wt:.2f}/{container.max_weight:.1f} kg"
    )

    # Step 4: iteratively remove boxes with support < min_support (lowest support first)
    placed = [candidates[i].to_placement() for i in active]
    cand_w_by_id = {candidates[i].package_id: weights[i] for i in active}
    removed_support = 0
    while placed:
        unsupported: list[tuple[float, float, int]] = []
        for pos, pl in enumerate(placed):
            sup = placement_support_ratio(pl, placed[:pos] + placed[pos + 1 :])
            if sup + 1e-9 < min_support:
                unsupported.append((sup, cand_w_by_id.get(pl.package_id, 0.0), pos))
        if not unsupported:
            break
        unsupported.sort(key=lambda item: (item[0], item[1], item[2]))
        placed.pop(unsupported[0][2])
        removed_support += 1
    log.append(f"4_support: removed {removed_support} unsupported box(es), {len(placed)} remaining")

    # Step 5: gravity compaction (-z, -y, -x)
    placed, n_moves = _compact_layout(placed, container, packages, min_support)
    log.append(f"5_compact: applied {n_moves} compaction move(s)")

    # Step 6: greedy fill of unpacked boxes (descending volume)
    before_fill = len(placed)
    placed, unpacked_ids = fill_remaining(container, placed, packages, min_support=min_support)
    added_fill = len(placed) - before_fill
    log.append(f"6_fill: added {added_fill} box(es), final n_packed={len(placed)}")

    solution = PackingSolution(
        container=container,
        placements=placed,
        method_name=method_name,
        metadata={
            "unpacked_ids": unpacked_ids,
            "repair_log": log,
            "min_support": min_support,
        },
    )
    report = check_solution(solution, packages)
    if not report.is_feasible or not _all_supported(placed, min_support):
        raise RuntimeError(f"Repair failed to guarantee feasibility/support: {report}, log={log}")

    return RepairResult(solution=solution, log=log)
