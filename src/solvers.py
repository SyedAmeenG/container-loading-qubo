"""Unified QUBO solver interface supporting SA, Tabu, and Exact dimod backends."""

from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Any

import dimod
from dwave.samplers import SimulatedAnnealingSampler, TabuSampler
import numpy as np

# Cooler inverse-temperature schedule for warm-started SA.
# With per-edge penalty margin eps = 0.001, beta_start = 5000 gives ~0.67% single-edge
# conflict acceptance (exp(-5000 * 0.001)), exploring locally without destroying the baseline.
WARM_SA_BETA_RANGE = (5000.0, 50000.0)


@dataclass
class SolveResult:
    """Container for sampleset and measured solver wall-clock time."""

    sampleset: dimod.SampleSet
    solver_time_s: float
    backend: str


def _build_initial_states_tuple(
    bqm: dimod.BinaryQuadraticModel,
    initial_state: dict[Any, int],
    num_reads: int,
) -> tuple[np.ndarray, list[Any]]:
    """Build explicit (array_of_shape_(num_reads, n), variable_labels) for dwave-samplers."""
    var_labels = list(bqm.variables)
    row = np.array([[int(initial_state.get(v, 0)) for v in var_labels]], dtype=np.int8)
    tiled = np.tile(row, (int(num_reads), 1))
    return (tiled, var_labels)


def solve(
    bqm: dimod.BinaryQuadraticModel,
    backend: str = "sa",
    seed: int = 0,
    num_reads: int = 100,
    initial_state: dict[Any, int] | None = None,
    num_sweeps: int = 1000,
    beta_range: tuple[float, float] | None = None,
) -> SolveResult:
    """Solve a BinaryQuadraticModel with a unified backend interface.

    Backends:
        - ``"sa"``: ``dwave.samplers.SimulatedAnnealingSampler``
        - ``"tabu"``: ``dwave.samplers.TabuSampler``
        - ``"exact"``: ``dimod.ExactSolver`` (allowed only when ``num_variables <= 20``)
    """
    t0 = time.perf_counter()

    if bqm.num_variables == 0:
        empty_ss = dimod.SampleSet.from_samples([], vartype=bqm.vartype, energy=[])
        return SolveResult(sampleset=empty_ss, solver_time_s=time.perf_counter() - t0, backend=backend)

    if backend == "sa":
        sampler = SimulatedAnnealingSampler()
        kwargs: dict[str, Any] = {
            "num_reads": int(num_reads),
            "num_sweeps": int(num_sweeps),
            "seed": int(seed),
        }
        if initial_state is not None:
            kwargs["initial_states"] = _build_initial_states_tuple(bqm, initial_state, num_reads)
            kwargs["initial_states_generator"] = "tile"
            kwargs["beta_range"] = beta_range if beta_range is not None else WARM_SA_BETA_RANGE
        elif beta_range is not None:
            kwargs["beta_range"] = beta_range
        sampleset = sampler.sample(bqm, **kwargs)

    elif backend == "tabu":
        sampler = TabuSampler()
        kwargs = {
            "num_reads": int(num_reads),
            "seed": int(seed),
        }
        if initial_state is not None:
            kwargs["initial_states"] = _build_initial_states_tuple(bqm, initial_state, num_reads)
            kwargs["initial_states_generator"] = "tile"
        sampleset = sampler.sample(bqm, **kwargs)

    elif backend == "exact":
        if bqm.num_variables > 20:
            raise ValueError(
                f"ExactSolver is restricted to <= 20 variables, got {bqm.num_variables}."
            )
        sampler = dimod.ExactSolver()
        sampleset = sampler.sample(bqm)

    else:
        raise ValueError(f"Unknown backend {backend!r}; expected 'sa', 'tabu', or 'exact'.")

    elapsed = time.perf_counter() - t0
    return SolveResult(sampleset=sampleset, solver_time_s=elapsed, backend=backend)
