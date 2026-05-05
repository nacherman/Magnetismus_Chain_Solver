"""Fast cached evaluator: precompile each (formula, target) to a
callable that takes raw floats and returns the result.

The bottleneck in solve_universal is the per-call sympy.solve. By
caching the symbolic solution once per (formula_id, target_var) and
``sp.lambdify``-ing it into a numpy-backed Python function, every
subsequent evaluation is microseconds instead of milliseconds. For
chain solving this is a 50-100× speedup on the hot path.

The cache keys are immutable (formula_id, target_var), so it's
process-wide safe. The lambdified function may handle multi-equation
formulas with auxiliary variables (mean_path_toroid's d_m) by
falling back to ``solve_universal`` once per (fid, target, aux_pattern)
to derive the substituted expression first.
"""
from __future__ import annotations

from functools import lru_cache
from typing import Callable

import sympy as sp

from src.calculator.universal_solver import (
    _build_symbols, _parse_equations, _select_physical_root,
    PHYSICAL_NONNEG,
)


# (formula_id, target_var) -> compiled function or None if uncompilable
_COMPILED_CACHE: dict[tuple[str, str], Callable | tuple] = {}
# (formula_id, target_var) -> sorted list of input variable names
_ARG_ORDER: dict[tuple[str, str], list[str]] = {}


def _build_fast_solver(info: dict, target_var: str
                       ) -> tuple[Callable, list[str]] | None:
    """Symbolically rearrange ``info`` for ``target_var`` once, then
    return a (callable, arg_order) tuple. Callable takes positional
    floats matching arg_order and returns a float (or raises).
    """
    fid = info.get('id', '')
    variables = info.get('variables', {}) or {}
    constants = info.get('constants', {}) or {}
    formula_sympy = info.get('formula_sympy', '') or ''
    if target_var not in variables:
        return None
    if not formula_sympy or 'sum(' in formula_sympy.lower():
        return None

    syms = _build_symbols(variables)
    equations = _parse_equations(formula_sympy, syms)
    if not equations:
        return None

    # Pull in auxiliary symbols
    declared = set(syms.values())
    aux: set[sp.Symbol] = set()
    for eq in equations:
        for s in eq.free_symbols:
            if s not in declared:
                aux.add(s)
    if aux:
        ext = dict(syms)
        for a in aux:
            ext[a.name] = a
        syms = ext
        equations = _parse_equations(formula_sympy, syms)

    target_sym = syms[target_var]

    # Substitute compile-time constants (mu_0 etc.)
    const_subs: dict[sp.Symbol, sp.Float] = {}
    for cname, cval in constants.items():
        if cname in syms:
            const_subs[syms[cname]] = sp.Float(cval)

    eqs = [eq.subs(const_subs) for eq in equations]

    # Variables we'll allow as inputs: declared variables minus target
    # minus constants. Auxiliary symbols are solved away.
    inputs = sorted(
        v for v in variables
        if v != target_var and v not in constants
    )
    input_syms = [syms[v] for v in inputs]
    aux_syms = [s for s in syms.values()
                if s != target_sym and s not in input_syms
                and s.name not in constants]

    # Solve symbolically for the target (and aux), with the input
    # symbols left as free parameters.
    try:
        sols = sp.solve(eqs, [target_sym] + aux_syms, dict=True)
    except Exception:
        sols = []
    if not sols:
        # Try equation-by-equation
        for eq in eqs:
            try:
                single = sp.solve(eq, target_sym)
            except Exception:
                continue
            if single:
                sols = [{target_sym: s} for s in single]
                break
    if not sols:
        return None

    # Pick a physical solution
    candidates = [m[target_sym] for m in sols if target_sym in m]
    if not candidates:
        return None
    candidates = _select_physical_root(candidates, target_var)
    expr = candidates[0]

    # Free symbols of expr should be a subset of input_syms.
    if not expr.free_symbols.issubset(set(input_syms)):
        # Some aux symbol leaked; bail out — caller falls back to
        # solve_universal.
        return None

    try:
        fn = sp.lambdify(input_syms, expr, modules=['math'])
    except Exception:
        return None

    return fn, inputs


def get_fast_solver(info: dict, target_var: str):
    """Return ``(fn, inputs)`` or None. Cached."""
    fid = info.get('id', '')
    key = (fid, target_var)
    if key in _COMPILED_CACHE:
        cached = _COMPILED_CACHE[key]
        if cached is None:
            return None
        return cached
    result = _build_fast_solver(info, target_var)
    _COMPILED_CACHE[key] = result
    return result


def fast_solve(info: dict, target_var: str,
               knowns: dict[str, float]) -> float | None:
    """Fast numeric solve. Returns None on failure (caller falls back
    to solve_universal). Microseconds when the cache is warm."""
    cached = get_fast_solver(info, target_var)
    if cached is None:
        return None
    fn, inputs = cached
    try:
        args = [knowns[v] for v in inputs]
    except KeyError:
        return None
    try:
        val = float(fn(*args))
    except Exception:
        return None
    import math
    if not math.isfinite(val):
        return None
    if target_var in PHYSICAL_NONNEG and val < -1e-12:
        return None
    return val


def warmup_all(solver) -> None:
    """Precompile every (formula, target_var) combination so the first
    user solve doesn't pay for sympy compilation. Done once at GUI
    startup in a background thread.
    """
    for fid, info in solver.formulas.items():
        variables = info.get('variables', {}) or {}
        constants = info.get('constants', {}) or {}
        for v in variables:
            if v in constants:
                continue
            try:
                get_fast_solver(info, v)
            except Exception:
                pass
