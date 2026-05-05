"""Coupled-equation strategy (strategy 3) and missing-variable diagnosis."""
from __future__ import annotations

import sympy as sp

from src.calculator.solver import Solver
from src.calculator.universal_solver import _build_symbols, _parse_equations

from chain_solver.core.step_record import ChainStep


# Sentinel returned by ``coupled_system`` when the equation system was
# too large for sympy.solve. The chain_solver caller turns this into a
# MissingVarsError with failure_mode=SYSTEM_TOO_LARGE so the UI can
# surface a useful "the chain is too tangled, give an intermediate
# value" hint instead of "Eingaben unvollständig".
SYSTEM_TOO_LARGE = "__system_too_large__"


# Variables for which a negative numeric solution should be discarded
# in the coupled-system fallback. Mirrors PHYSICAL_NONNEG from the
# existing universal_solver but kept narrow to avoid false negatives
# in this last-resort path.
_NONNEG = {
    'N', 'N1', 'N2', 'l', 'l_m', 'A', 'L', 'C', 'R', 'mu_r',
    'B', 'H', 'Phi', 'Theta', 'I', 'f', 'tau', 'W', 'mu',
    'X_L', 'Z', 'P', 'R_m',
}


def _select_relevant(
    equations: list[sp.Eq], target_sym: sp.Symbol,
) -> list[sp.Eq]:
    """Greedy closure: start from equations mentioning target_sym, then
    pull in any equation that shares a free symbol with the chosen set
    until no new ones are added. Bounds the system size.

    The 12-equation cap is applied to the SUBSTITUTED equations (the
    callers pre-subbed knowns + constants), so it counts genuinely
    free equations rather than total equations. Pre-Session-3 the
    cap operated on raw equations and rejected solvable problems
    where 15 raw equations collapsed to 2 unknowns after substitution.
    """
    chosen: list[sp.Eq] = []
    chosen_idx: set[int] = set()
    needed: set[sp.Symbol] = {target_sym}
    changed = True
    while changed and len(chosen) < 12:
        changed = False
        for i, eq in enumerate(equations):
            if i in chosen_idx:
                continue
            if eq.free_symbols & needed:
                chosen.append(eq)
                chosen_idx.add(i)
                needed |= eq.free_symbols
                changed = True
    return chosen


def coupled_system(
    solver: Solver, universe: set[str], knowns: dict[str, float],
    target_var: str,
) -> list[ChainStep] | None:
    """Last-resort: collect all parseable equations from the universe,
    substitute knowns + constants, and let sympy solve the union.
    Returns a single synthetic ChainStep with formula_id ``__system__``
    on success.
    """
    knowns = {k: v for k, v in knowns.items() if v is not None}
    syms: dict[str, sp.Symbol] = {}
    equations: list[sp.Eq] = []
    constants_subs: dict[sp.Symbol, sp.Float] = {}

    for fid in universe:
        info = solver.formulas[fid]
        variables = (info.get('variables', {}) or {})
        formula_sympy = info.get('formula_sympy', '') or ''
        if not formula_sympy or 'sum(' in formula_sympy.lower():
            continue
        for vname in variables:
            if vname not in syms:
                syms[vname] = sp.Symbol(vname, real=True)
        try:
            local_syms = _build_symbols(variables)
            for n, s in local_syms.items():
                syms.setdefault(n, s)
            eqs = _parse_equations(formula_sympy, syms)
            equations.extend(eqs)
        except Exception as e:
            print(f"[chain/system] parse failed for {fid}: {e}")
            continue
        for cname, cval in (info.get('constants', {}) or {}).items():
            if cname in syms:
                constants_subs[syms[cname]] = sp.Float(cval)

    if not equations or target_var not in syms:
        return None

    subs: dict[sp.Symbol, sp.Float] = {}
    for k, v in knowns.items():
        if k in syms and k != target_var:
            subs[syms[k]] = sp.Float(v)
    for sym, val in constants_subs.items():
        subs.setdefault(sym, val)

    target_sym = syms[target_var]
    subbed = [eq.subs(subs) for eq in equations]
    cleaned: list[sp.Eq] = []
    for eq in subbed:
        if eq is sp.true:
            continue
        if eq is sp.false:
            return None
        cleaned.append(eq)

    free: set[sp.Symbol] = set()
    for eq in cleaned:
        free |= eq.free_symbols
    if target_sym not in free:
        return None

    # Hang prevention: a sympy.solve over the full universe is
    # exponential in the number of unknowns and can run for minutes
    # on contrived inputs. Restrict to equations that mention the
    # target_sym (transitively up to one hop) and cap the unknown
    # count.
    relevant_eqs = _select_relevant(cleaned, target_sym)
    if not relevant_eqs:
        return None
    free = set()
    for eq in relevant_eqs:
        free |= eq.free_symbols
    if target_sym not in free:
        return None
    unknowns = sorted(free, key=lambda s: s.name)
    if len(unknowns) > 6:
        # Too many unknowns — sympy.solve becomes very slow and unreliable.
        # We deliberately do NOT print to stdout here: in a packaged Qt
        # build stdout is invisible, and the bare message ("40 unknowns
        # is too many") confused users in Session 2. Return a sentinel
        # so the chain_solver caller can wrap it in a structured
        # MissingVarsError with failure_mode=SYSTEM_TOO_LARGE.
        return SYSTEM_TOO_LARGE
    try:
        sols = sp.solve(relevant_eqs, unknowns, dict=True)
    except Exception as e:
        print(f"[chain/system] sp.solve failed: {e}")
        return None
    if not sols:
        return None

    target_val = None
    for sol_map in sols:
        if target_sym not in sol_map:
            continue
        cand = sol_map[target_sym]
        # If sympy left a free symbol that's actually a *constant* in
        # some other formula in the universe (mu_0, mu in some, etc.),
        # substitute its known numeric value before declaring the
        # candidate unusable. Without this, a coupled system can fail
        # silently because mu_0 is `variable` in `permeability` but
        # `constant` in `b_from_h` — the dual role isn't reconciled.
        if cand.free_symbols:
            extra_subs = {}
            for s in list(cand.free_symbols):
                # Look up s.name across every formula's constants.
                for o_info in solver.formulas.values():
                    o_consts = o_info.get('constants', {}) or {}
                    if s.name in o_consts:
                        extra_subs[s] = sp.Float(o_consts[s.name])
                        break
            if extra_subs:
                cand = cand.subs(extra_subs)
            if cand.free_symbols:
                continue
        try:
            fv = float(cand.evalf())
        except (TypeError, ValueError):
            continue
        if target_var in _NONNEG and fv < 0:
            continue
        target_val = fv
        break
    if target_val is None:
        return None

    return [ChainStep(
        formula_id='__system__',
        solved_var=target_var,
        value=target_val,
        knowns_before=dict(knowns),
    )]


def diagnose_missing(
    solver: Solver, universe: set[str], knowns: dict[str, float],
    target_var: str, target_formula_id: str,
) -> list[str]:
    """Variables that — if added — would let the chain advance one or
    more steps. Variables in the target formula rank higher.
    """
    knowns_keys = {k for k, v in knowns.items() if v is not None}
    target_info = solver.formulas[target_formula_id]
    target_vars = set((target_info.get('variables', {}) or {}).keys())

    candidates: dict[str, int] = {}
    for fid in universe:
        info = solver.formulas[fid]
        variables = set((info.get('variables', {}) or {}).keys())
        constants = set((info.get('constants', {}) or {}).keys())
        unknowns = variables - knowns_keys - constants
        if 1 <= len(unknowns) <= 3:
            for u in unknowns:
                if u == target_var:
                    continue
                score = 0 if u in target_vars else 1
                if u not in candidates or candidates[u] > score:
                    candidates[u] = score

    return [v for v, _ in sorted(candidates.items(),
                                 key=lambda kv: (kv[1], kv[0]))]
