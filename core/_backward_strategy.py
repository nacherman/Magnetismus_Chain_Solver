"""Backward-chaining strategy.

Starts from the target variable and walks back through the dependency
graph: which formulas can produce this variable? For each such
formula, recursively figure out how to produce its inputs. The first
complete chain — scored by number of user-provided inputs consumed —
wins.

Why backward instead of forward greedy?
* **Focused.** Forward greedy explores formulas that have nothing to
  do with the goal (cross_section_circle deriving A from a toroid's
  inner diameter d, when the user actually wants B). Backward only
  visits formulas reachable from the goal.
* **Fast.** Bounded by the depth of the goal's dependency tree; never
  attempts formulas that can't possibly contribute.
* **Correct path selection.** Ties broken by "most user knowns
  consumed" naturally prefer mean_path_toroid (uses D + d) over
  cross_section_circle (uses only d) when computing the same
  intermediate.
"""
from __future__ import annotations

from src.calculator.solver import Solver

from chain_solver.core.step_record import ChainStep
from chain_solver.core._strategy_helpers import try_solve_one, solvable_for


MAX_BACKWARD_DEPTH = 6


_PRODUCERS_CACHE: dict[tuple[frozenset, str], list[str]] = {}


def _producers_of(var: str, universe, solver: Solver) -> list[str]:
    """Formulas in the universe that can produce ``var``.

    Producer = the formula declares ``var`` as a non-constant variable,
    lists it in ``solve_for``, and introspection confirms ``var`` is
    actually solvable from that formula's equations. This guards against
    stale metadata where ``solve_for`` includes variables not present in
    ``formula_sympy``.

    Cache keyed by ``(frozenset(universe), var)`` not ``id(universe)``
    because Python may recycle ``id()`` after GC, returning stale
    entries for an unrelated set with the same id.
    """
    cache_key = (frozenset(universe), var)
    if cache_key in _PRODUCERS_CACHE:
        return _PRODUCERS_CACHE[cache_key]
    out = []
    for fid in sorted(universe):
        info = solver.formulas[fid]
        variables = info.get('variables', {}) or {}
        constants = info.get('constants', {}) or {}
        solve_for = info.get('solve_for', []) or []
        if var in variables and var not in constants and \
                var in solve_for and var in solvable_for(info):
            out.append(fid)
    _PRODUCERS_CACHE[cache_key] = out
    return out


# Variables that are truly free user inputs — no formula in the
# database lists them in its solve_for. Verified manually via subagent
# audit against output/formulas/formulas.json (every entry checked for
# absence from every solve_for list).
#
# NOT included on purpose: t, dt, dPhi, dPhi_dt, dI_dt, v, z — the
# auto-generated list had these but several RL/Faraday/motional-EMF
# formulas can rearrange for them. Pre-blocking would forbid valid
# "find the time at which i_L = ..." style chains.
_FREE_VARS = {
    'x', 'y',                                           # h_field_2d
    'x_eval', 'x_conductor1', 'x_conductor2',           # h_superposition
    'B_r', 'H_c',                                       # hysteresis_curve
    'U_N2', 'U_x',                                      # hysteresis_measurement
    'inductances',                                      # coils_series/parallel
}


def _score_chain(
    chain: list[tuple[str, str, dict, float]], user_knowns: set[str],
) -> tuple[int, int]:
    """Lower is better. ``(neg_user_inputs_used, chain_length)``.

    Maximises user-input consumption (so chains using more user-given
    values win), then minimises chain length.
    """
    used_user_inputs: set[str] = set()
    for _fid, _var, inputs, _val in chain:
        used_user_inputs |= set(inputs.keys()) & user_knowns
    return (-len(used_user_inputs), len(chain))


def backward_chain(
    solver: Solver, universe: set[str], knowns: dict[str, float],
    target_var: str, target_formula_id: str | None = None,
    verbose: bool = False,
) -> list[ChainStep] | None:
    """Find the best chain producing ``target_var`` from ``knowns``.

    If ``target_formula_id`` is provided, the LAST step of the chain
    must be that formula (so the user's chosen formula is honoured).
    Returns None if no chain reaches the target within the depth cap.
    """
    user_knowns = {k for k, v in knowns.items() if v is not None}

    # Memoise per (var, frozen sorted knowns) — avoids re-solving the
    # same subgoals.
    memo: dict[tuple[str, frozenset], list[tuple[str, str, dict, float]] | None] = {}

    def produce(
        var: str, avail: dict[str, float], depth: int,
        in_progress: set[str],
    ) -> list[tuple[str, str, dict, float]] | None:
        """Return a chain of (fid, var_solved, inputs, value) or None."""
        if var in avail:
            return []  # nothing to do
        if var in in_progress or depth > MAX_BACKWARD_DEPTH:
            return None
        if var in _FREE_VARS:
            return None  # never auto-derivable

        key = (var, frozenset(avail.keys()))
        if key in memo:
            cached = memo[key]
            return list(cached) if cached is not None else None

        in_progress = in_progress | {var}
        best: list[tuple[str, str, dict, float]] | None = None
        best_score: tuple[int, int] | None = None

        for fid in _producers_of(var, universe, solver):
            info = solver.formulas[fid]
            decl = set((info.get('variables', {}) or {}).keys())
            consts = set((info.get('constants', {}) or {}).keys())
            other_inputs = (decl - {var}) - consts

            # Recursively secure each other input. Some of them may be
            # already in `avail`; some need to be produced.
            sub_chain: list[tuple[str, str, dict, float]] = []
            sub_avail = dict(avail)
            ok = True
            for ov in sorted(other_inputs):
                if ov in sub_avail:
                    continue
                sub = produce(ov, sub_avail, depth + 1, in_progress)
                if sub is None:
                    ok = False
                    break
                # Apply the sub-chain to extend our knowns
                for step in sub:
                    sub_chain.append(step)
                    _f, _v, _i, val = step
                    sub_avail[_v] = val
            if not ok:
                continue

            # Now actually solve var via this formula.
            inputs = {k: sub_avail[k] for k in decl if k in sub_avail}
            val = try_solve_one(info, inputs, var)
            if val is None:
                continue

            full_chain = sub_chain + [(fid, var, inputs, val)]
            score = _score_chain(full_chain, user_knowns)
            if best is None or score < best_score:
                best = full_chain
                best_score = score

        memo[key] = list(best) if best is not None else None
        return best

    # If user picked a specific target formula, commit to it as the
    # final step. Otherwise just produce target_var any way possible.
    if target_formula_id and target_formula_id in universe:
        info = solver.formulas[target_formula_id]
        decl = set((info.get('variables', {}) or {}).keys())
        consts = set((info.get('constants', {}) or {}).keys())
        other_inputs = (decl - {target_var}) - consts
        sub_chain: list[tuple[str, str, dict, float]] = []
        sub_avail = dict(knowns)
        for ov in sorted(other_inputs):
            if ov in sub_avail:
                continue
            sub = produce(ov, sub_avail, 1, {target_var})
            if sub is None:
                # Fall through to the unconstrained search
                sub_chain = []
                sub_avail = dict(knowns)
                break
            for step in sub:
                sub_chain.append(step)
                _f, _v, _i, val = step
                sub_avail[_v] = val
        else:
            inputs = {k: sub_avail[k] for k in decl if k in sub_avail}
            val = try_solve_one(info, inputs, target_var)
            if val is not None:
                full = sub_chain + [(target_formula_id, target_var,
                                     inputs, val)]
                if verbose:
                    print(f"[backward] success via target-anchored chain, "
                          f"{len(full)} steps")
                return [
                    ChainStep(fid, v, val, dict(inputs))
                    for fid, v, inputs, val in full
                ]

    # Unconstrained: any chain that reaches the target wins.
    chain = produce(target_var, dict(knowns), 0, set())
    if chain is None:
        return None
    if verbose:
        print(f"[backward] success via unconstrained chain, "
              f"{len(chain)} steps")
    return [
        ChainStep(fid, v, val, dict(inputs))
        for fid, v, inputs, val in chain
    ]
