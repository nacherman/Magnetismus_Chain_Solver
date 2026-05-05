"""Shared helpers for the chain-solver strategies.

Solvability detection uses ``required_variables(info, target)`` from
the existing solver introspection so that multi-equation formulas
(``mean_path_toroid`` with auxiliary ``d_m``, ``cross_section_circle``
with the alternative ``r``-form) are handled correctly. The naive
"exactly one declared unknown" heuristic incorrectly skips those.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Iterable

from src.calculator.universal_solver import (
    solve_universal, required_variables, solvable_variables,
)


def deterministic_order(universe: Iterable[str]) -> list[str]:
    """Sort formulas so chains are reproducible across runs."""
    return sorted(universe)


# Memoise the introspection per (formula_id, target_var) — these
# computations involve sympy and aren't free.
@lru_cache(maxsize=4096)
def _required_cached(fid: str, target: str, info_id: int) -> frozenset[str]:
    """Internal: cache key uses ``id(info)`` to invalidate on reload."""
    # info_id is just the cache key — we look up the info in the
    # registry below
    info = _INFO_REGISTRY[info_id]
    try:
        return frozenset(required_variables(info, target))
    except Exception:
        # Fall back to "every declared non-constant variable except target"
        variables = (info.get('variables', {}) or {})
        constants = (info.get('constants', {}) or {})
        return frozenset(
            v for v in variables
            if v != target and v not in constants
        )


_INFO_REGISTRY: dict[int, dict] = {}


def required_for(info: dict, target: str) -> frozenset[str]:
    """Return the variable ids that ``target`` actually needs.

    Wraps ``required_variables`` with caching. Auxiliary/phantom
    variables introduced by alternate equation forms are excluded.
    """
    info_id = id(info)
    _INFO_REGISTRY[info_id] = info
    return _required_cached(info.get('id', ''), target, info_id)


@lru_cache(maxsize=512)
def _solvable_cached(fid: str, info_id: int) -> frozenset[str]:
    info = _INFO_REGISTRY[info_id]
    try:
        return frozenset(solvable_variables(info))
    except Exception:
        variables = (info.get('variables', {}) or {})
        constants = (info.get('constants', {}) or {})
        return frozenset(v for v in variables if v not in constants)


def solvable_for(info: dict) -> frozenset[str]:
    info_id = id(info)
    _INFO_REGISTRY[info_id] = info
    return _solvable_cached(info.get('id', ''), info_id)


def solvable_targets(
    info: dict, knowns: dict[str, float],
) -> list[tuple[str, dict[str, float]]]:
    """Every variable of ``info`` that can be solved for *given*
    ``knowns``. Returns ``(target_var, used_inputs)`` pairs.

    **Fast path** (≤1 µs): use the lambdified fast-solver's input
    list as the required-variables set. If those inputs are all in
    knowns, the formula CAN solve for the target. We skip the
    expensive sympy probe entirely.

    Falls back to the universal-solver path only for formulas that
    fast_solver can't compile (multi-equation systems with branches
    sympy can't simplify cleanly).
    """
    variables = (info.get('variables', {}) or {})
    constants = (info.get('constants', {}) or {})
    knowns_keys = set(knowns.keys())
    if not info.get('formula_sympy'):
        return []

    declared_set = set(variables.keys())
    relevant_knowns = {k: knowns[k] for k in declared_set & knowns_keys}

    from chain_solver.core._persistent_cache import get_compiled_all

    preferred = info.get('solve_for', []) or []
    rest = [v for v in variables if v not in preferred]
    out: list[tuple[str, dict[str, float]]] = []
    for v in list(preferred) + rest:
        if v in knowns_keys or v in constants or v not in declared_set:
            continue
        # Try every alternative closed form; pick the first whose
        # required inputs are all satisfied. cross_section_circle has
        # two forms (A from d, A from r); we use whichever the user
        # has provided.
        candidates = get_compiled_all(info, v)
        chosen_inputs = None
        for _fn, required in candidates:
            if set(required).issubset(knowns_keys):
                chosen_inputs = required
                break
        if chosen_inputs is not None:
            used = {k: knowns[k] for k in chosen_inputs}
            out.append((v, used))
            continue
        # Fallback for formulas whose closed-form lambdify failed.
        approx_required = (declared_set - {v}) - set(constants.keys())
        if approx_required.issubset(knowns_keys):
            used = {k: knowns[k] for k in approx_required if k in knowns_keys}
            out.append((v, used))
    return out


def try_solve_one(
    info: dict, used_inputs: dict[str, float], target: str,
    verbose: bool = False,
) -> float | None:
    """Numerically solve for one variable; return value or None on
    failure.

    Hot path: ``fast_solve`` returns in microseconds for already-cached
    (formula, target) pairs by evaluating a precompiled lambdified
    expression. Cold path / multi-equation fallback: full
    ``solve_universal`` (~5-50 ms).
    """
    # Keep solve/evaluate on the same cache backend as warmup/flush.
    from chain_solver.core._persistent_cache import fast_solve
    fast = fast_solve(info, target, used_inputs)
    if fast is not None:
        return fast
    try:
        result = solve_universal(info, used_inputs, target)
    except Exception as e:
        if verbose:
            print(f"[chain] solve_universal({info.get('id')},{target}) "
                  f"failed: {e}")
        return None
    val = result.get(target)
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None
