"""Persistent disk cache for compiled fast-solver expressions.

The original ``_fast_solver.get_fast_solver`` pays ~50-200 ms per
(formula, target) pair the first time, dominated by sympy.solve and
sp.lambdify codegen. With ~220 (formula, var) pairs, the warmup cost
is several seconds on a cold start, blocking the user.

This module:

* Persists the *Python source code string* produced by sympy for each
  (formula_id, target_var, formula_sympy_hash) into a single pickle
  file at ``~/.magnetismus_rechner/fast_solver_cache.pkl``.
* On subsequent launches, loads the strings (microseconds) and
  ``compile`` + ``eval``\\s them into callables — no sympy needed.
* Detects formula edits via a hash of ``formula_sympy``; stale entries
  are silently recomputed.

This turns the second-launch warmup from ~5 s to ~50 ms.
"""
from __future__ import annotations

import hashlib
import os
import pickle
import sys
import threading
from pathlib import Path
from typing import Callable

import sympy as sp

from chain_solver.paths import USER_DATA_ROOT
from src.calculator.universal_solver import (
    _build_symbols, _parse_equations, _select_physical_root,
    PHYSICAL_NONNEG,
)


CACHE_PATH = USER_DATA_ROOT / 'fast_solver_cache_v2.pkl'

# In-memory cache once loaded. All access guarded by _LOCK to prevent
# the warmup thread + the SolveWorker thread from racing on dict
# read-modify-write.
_LOCK = threading.RLock()
_LOAD_DONE = threading.Event()
# key: (formula_id, target_var) -> dict {hash, candidates: [(src, inputs), ...]}
_CACHE: dict[tuple[str, str], dict] = {}
# Compiled callables list (rebuilt from sources on first use).
# Each entry is a list of (callable, inputs) — multiple alternative
# closed forms for the same target.
_COMPILED: dict[tuple[str, str], list[tuple[Callable, list[str]]]] = {}
_DIRTY = False


def _hash_sympy(s: str) -> str:
    return hashlib.sha1(s.encode('utf-8')).hexdigest()[:16]


def _load() -> None:
    """Read the on-disk cache into _CACHE. Called once, lazily, under
    _LOCK. Idempotent — re-entrant calls return immediately."""
    global _CACHE
    with _LOCK:
        if _LOAD_DONE.is_set():
            return
        if not CACHE_PATH.exists():
            _CACHE = {}
        else:
            try:
                with open(CACHE_PATH, 'rb') as f:
                    loaded = pickle.load(f)
                _CACHE = loaded if isinstance(loaded, dict) else {}
            except Exception:
                _CACHE = {}
        _LOAD_DONE.set()


def _save() -> None:
    """Persist _CACHE atomically. Writes to a .tmp file and renames so
    a crash mid-write can never corrupt the cache."""
    global _DIRTY
    with _LOCK:
        if not _DIRTY:
            return
        try:
            CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
            tmp = CACHE_PATH.with_suffix(CACHE_PATH.suffix + '.tmp')
            # Snapshot under the lock so a writer can't mutate mid-dump.
            snapshot = dict(_CACHE)
        except Exception:
            return
        try:
            with open(tmp, 'wb') as f:
                pickle.dump(snapshot, f, protocol=pickle.HIGHEST_PROTOCOL)
            os.replace(tmp, CACHE_PATH)
            _DIRTY = False
        except Exception:
            try:
                if tmp.exists():
                    tmp.unlink()
            except Exception:
                pass


def _build_sources_for(info: dict, target_var: str
                       ) -> list[tuple[str, list[str]]]:
    """Symbolically rearrange. Return a LIST of ``(python_source,
    inputs)`` candidate pairs — multiple, because some formulas have
    alternative equation forms (cross_section_circle: A = π·d²/4 OR
    A = π·r²). At runtime the chain solver picks the first candidate
    whose required inputs are all in the user's knowns.

    Strategies attempted (results deduplicated by (sorted-inputs, src)):
    1. Per-equation solve: for each individual equation containing
       ``target_var``, run ``sp.solve(eq, target_sym)``. Yields the
       most "natural" forms.
    2. System solve over the full equation set: lets sympy eliminate
       phantom/auxiliary variables (e.g. ``d_m`` in
       ``mean_path_toroid``).
    """
    fid = info.get('id', '')
    variables = info.get('variables', {}) or {}
    constants = info.get('constants', {}) or {}
    formula_sympy = info.get('formula_sympy', '') or ''
    if not formula_sympy or 'sum(' in formula_sympy.lower():
        return []
    if target_var not in variables:
        return []

    syms = _build_symbols(variables)
    equations = _parse_equations(formula_sympy, syms)
    if not equations:
        return []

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
    const_subs: dict[sp.Symbol, sp.Float] = {}
    for cname, cval in constants.items():
        if cname in syms:
            const_subs[syms[cname]] = sp.Float(cval)
    eqs = [eq.subs(const_subs) for eq in equations]

    candidates: list[sp.Expr] = []

    # 1. Per-equation single-target solve
    for eq in eqs:
        if target_sym not in eq.free_symbols:
            continue
        try:
            sols = sp.solve(eq, target_sym)
        except Exception:
            continue
        if sols:
            candidates.extend(sols)

    # 2. System solve (handles phantom-var elimination)
    if len(eqs) > 1:
        try:
            sys_sols = sp.solve(eqs, list(syms.values()), dict=True)
        except Exception:
            sys_sols = []
        for m in sys_sols or []:
            if target_sym in m:
                candidates.append(m[target_sym])

    if not candidates:
        return []

    candidates = _select_physical_root(candidates, target_var)

    # Deduplicate by (inputs, source) so we don't store identical
    # entries.
    out: list[tuple[str, list[str]]] = []
    seen: set[tuple[tuple[str, ...], str]] = set()
    for expr in candidates:
        free_names = sorted(s.name for s in expr.free_symbols)
        inputs = [n for n in free_names
                  if n in variables and n not in constants
                  and n != target_var]
        leaked = [n for n in free_names if n not in inputs]
        if leaked:
            continue
        try:
            from sympy.printing.pycode import pycode
            src = pycode(expr, fully_qualified_modules=False)
        except Exception:
            src = str(expr)
        key = (tuple(inputs), src)
        if key in seen:
            continue
        seen.add(key)
        out.append((src, inputs))
    return out


def _build_eval_globals() -> dict:
    """Module-level eval namespace shared by every compiled lambda.

    Includes:
    - math.* trig/exp/log/sqrt
    - builtins min, max, abs, pow, complex, True, False, None
      (sympy.pycode emits these for Piecewise / sign branches)
    """
    import math as _m
    g: dict = {
        '__builtins__': {
            'min': min, 'max': max, 'abs': abs, 'pow': pow,
            'complex': complex, 'True': True, 'False': False,
            'None': None, 'float': float, 'int': int,
        },
        'math': _m,
    }
    for n in (
        'sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'atan2',
        'sinh', 'cosh', 'tanh', 'log', 'log10', 'log2', 'exp',
        'sqrt', 'pi', 'e', 'fabs', 'pow', 'floor', 'ceil',
        'inf', 'nan',
    ):
        if hasattr(_m, n):
            g[n] = getattr(_m, n)
    return g


_EVAL_GLOBALS = _build_eval_globals()


def _compile(src: str, inputs: list[str]) -> Callable:
    """Compile ``src`` into a fast callable taking positional floats.

    Globals are shared module-wide (saved memory: ~150KB across 220
    formulas). Restricted to math + a handful of builtins sympy.pycode
    actually emits (min/max/abs/Piecewise sentinels)."""
    arg_list = ', '.join(inputs) if inputs else ''
    full = f"lambda {arg_list}: ({src})"
    return eval(full, _EVAL_GLOBALS)


def get_compiled(info: dict, target_var: str
                 ) -> tuple[Callable, list[str]] | None:
    """Return one (callable, inputs) — the FIRST alternative form
    cached for this (formula, target). Used by solvability probing.
    For actual evaluation use ``get_compiled_all`` and pick the form
    whose inputs are satisfied.
    """
    candidates = get_compiled_all(info, target_var)
    return candidates[0] if candidates else None


_SYMPY_VERSION = sp.__version__


def _hash_for(info: dict) -> str:
    """Cache invalidation key. Covers:
    - The sympy formula text (a renamed equation invalidates).
    - The declared variable + constant names (a rename forces recompile).
    - The sympy library version (sympy 1.12 vs 1.14 emit different
      ``pycode`` output for Piecewise / sign branches; old cached
      strings could call helpers that no longer exist).
    """
    formula_sympy = info.get('formula_sympy', '') or ''
    variables = info.get('variables', {}) or {}
    constants = info.get('constants', {}) or {}
    payload = (
        formula_sympy
        + '|vars:' + ','.join(sorted(variables.keys()))
        + '|consts:' + ','.join(sorted(constants.keys()))
        + '|sympy:' + _SYMPY_VERSION
    )
    return _hash_sympy(payload)


def get_compiled_all(info: dict, target_var: str
                     ) -> list[tuple[Callable, list[str]]]:
    """Return ALL alternative compiled forms for (formula, target).
    Thread-safe; first caller pays the sympy.solve cost, the rest get
    the cached lambdas for free."""
    global _DIRTY
    if not _LOAD_DONE.is_set():
        _load()
    fid = info.get('id', '')
    key = (fid, target_var)
    with _LOCK:
        if key in _COMPILED:
            return _COMPILED[key]
        h = _hash_for(info)
        cached = _CACHE.get(key)

    if cached and cached.get('hash') == h and \
            cached.get('candidates') is not None:
        out: list[tuple[Callable, list[str]]] = []
        for src, inputs in cached['candidates']:
            try:
                out.append((_compile(src, inputs), inputs))
            except Exception:
                pass
        with _LOCK:
            _COMPILED[key] = out
        return out

    # Cold path: do the expensive sympy.solve outside the lock so we
    # don't block other readers for hundreds of milliseconds.
    built = _build_sources_for(info, target_var)
    out = []
    for src, inputs in built:
        try:
            out.append((_compile(src, inputs), inputs))
        except Exception:
            pass
    with _LOCK:
        _CACHE[key] = {'hash': h, 'candidates': built}
        _DIRTY = True
        _COMPILED[key] = out
    return out



# Formula-specific non-negativity constraints for variables that are
# physically non-negative in those formulas but can't be listed in the
# global PHYSICAL_NONNEG (because t, for example, is legitimately
# negative in other contexts).
#
# #48: rl_switching_time_off: t = -τ·ln(i_L/I0). Negative t means the
# user supplied i_L > I0, which is physically impossible during
# discharge (current only decays). Silently returning a negative time
# previously led to nonsensical results.
# rl_switching_time (on-case) has the same issue: t = -τ·ln(1 - i_L·R/U)
# goes negative when i_L > U/R (current exceeds steady-state limit).
_FORMULA_NONNEG: dict[str, set[str]] = {
    'rl_switching_time_off': {'t'},
    'rl_switching_time':     {'t'},
}


def fast_solve(info: dict, target_var: str,
               knowns: dict[str, float]) -> float | None:
    """Try every compiled alternative form; return the first that has
    all its required inputs in ``knowns`` and produces a finite value.

    Iterates in the SAME order as ``get_compiled_all`` (insertion
    order). ``_strategy_helpers.solvable_targets`` also iterates in
    that order; without a consistent iteration both functions could
    pick different forms for the same (formula, var, knowns) input —
    leading to chain steps whose ``knowns_before`` doesn't match the
    expression that was actually evaluated.
    """
    import math
    candidates = get_compiled_all(info, target_var)
    if not candidates:
        return None
    fid = info.get('id', '')
    formula_nonneg = _FORMULA_NONNEG.get(fid, set())
    knowns_keys = knowns.keys()
    for fn, inputs in candidates:
        if not set(inputs).issubset(knowns_keys):
            continue
        try:
            args = [knowns[v] for v in inputs]
            val = float(fn(*args))
        except Exception:
            continue
        if not math.isfinite(val):
            continue
        if target_var in PHYSICAL_NONNEG and val < -1e-12:
            continue
        # #48: formula-specific non-negativity (e.g. switching time must
        # be ≥ 0; negative means user supplied physically impossible input).
        if target_var in formula_nonneg and val < -1e-12:
            continue
        return val
    return None



def flush() -> None:
    """Persist any new entries to disk."""
    _save()


def warmup(solver) -> int:
    """Sequential warmup. Compiles every (formula, target) pair into
    the in-memory + disk cache. ~30s on a cold cache, microseconds
    when fully cached. Returns count compiled.

    For parallel cold-start compilation across CPU cores, use
    ``warmup_parallel(solver)`` instead.
    """
    count = 0
    for fid, info in solver.formulas.items():
        variables = info.get('variables', {}) or {}
        constants = info.get('constants', {}) or {}
        for v in variables:
            if v in constants:
                continue
            try:
                get_compiled_all(info, v)
                count += 1
            except Exception:
                pass
    flush()
    return count


def _compile_one_worker(args) -> tuple[tuple[str, str], str, list]:
    """ProcessPool worker — symbolically rearranges one (formula, var)
    and returns the source-strings list. Lives at module level so it's
    picklable (Windows requires this)."""
    info, target_var = args
    fid = info.get('id', '')
    try:
        sources = _build_sources_for(info, target_var)
    except Exception:
        sources = []
    return ((fid, target_var), _hash_for(info), sources)


def warmup_parallel(solver, max_workers: int | None = None) -> int:
    """Multi-process cold-start warmup. Each worker compiles its share
    of (formula, var) pairs in a separate process — full CPU utilisation
    on multi-core machines (Python's GIL doesn't release for sympy.solve
    so ProcessPool is the only way to get real parallelism).

    Falls back to sequential warmup if multiprocessing fails (frozen
    .exe with no freeze_support, antivirus blocks spawn, etc.).

    Session 3 fix: in PyInstaller-frozen mode, force sequential warmup.
    Reasons:
      * Each ProcessPool worker would launch as a copy of
        ``MagnetismusChainSolver.exe``; the user sees 8+ instances
        of the app in Task Manager and assumes the program is
        misbehaving (we got the bug report).
      * Each worker loads ~100 MB of Python+sympy state — 800 MB
        warmup spike on 8-core machines is excessive for a desktop
        student tool.
      * The persistent cache means warmup only runs on the very
        first launch after a fresh install or formulas.json change;
        sequential cold-start is acceptable for that frequency.
    """
    if getattr(sys, 'frozen', False):
        return warmup(solver)

    global _DIRTY
    # Build the work list using only entries that aren't already cached.
    if not _LOAD_DONE.is_set():
        _load()
    work: list[tuple[dict, str]] = []
    with _LOCK:
        for fid, info in solver.formulas.items():
            variables = info.get('variables', {}) or {}
            constants = info.get('constants', {}) or {}
            h = _hash_for(info)
            for v in variables:
                if v in constants:
                    continue
                cached = _CACHE.get((fid, v))
                if cached and cached.get('hash') == h and \
                        cached.get('candidates') is not None:
                    continue
                work.append((info, v))
    if not work:
        return 0

    try:
        from concurrent.futures import ProcessPoolExecutor, as_completed
    except Exception:
        return warmup(solver)

    n_workers = max_workers or max(2, (os.cpu_count() or 2))
    n_workers = min(n_workers, len(work), 8)
    count = 0
    try:
        with ProcessPoolExecutor(max_workers=n_workers) as ex:
            futures = [ex.submit(_compile_one_worker, w) for w in work]
            for fut in as_completed(futures):
                try:
                    key, h, sources = fut.result(timeout=30)
                except Exception:
                    continue
                # Compile the source strings in this process and insert
                # under the lock.
                compiled: list[tuple[Callable, list[str]]] = []
                for src, inputs in sources:
                    try:
                        compiled.append((_compile(src, inputs), inputs))
                    except Exception:
                        pass
                with _LOCK:
                    _CACHE[key] = {'hash': h, 'candidates': sources}
                    _COMPILED[key] = compiled
                    _DIRTY = True
                count += 1
    except Exception as e:
        print(f"[persistent_cache] parallel warmup fell back: {e}")
        return warmup(solver)
    flush()
    return count
