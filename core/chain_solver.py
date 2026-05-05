"""Multi-strategy chain solver — public entry point.

Three strategies are tried in order. The first that reaches the target
variable wins. All three rely on
``_strategy_helpers.solvable_targets`` which uses
``solver_introspect.required_variables`` to correctly handle
multi-equation formulas with auxiliary variables (the previous
"exactly one declared unknown" heuristic was too strict).

1. **Greedy forward propagation** — for each formula in the universe,
   list every variable it can currently solve for given the knowns;
   solve the most useful one; restart.
2. **Exhaustive BFS** — search the space of knowledge-states for any
   chain of length ≤ ``MAX_BFS_DEPTH``. Catches cases where greedy
   stalls.
3. **Coupled sympy system** — last-resort, bounded.

Verbose stage-by-stage logging is emitted via ``print`` so the user
can see exactly what's happening.
"""
from __future__ import annotations

from src.calculator.solver import Solver

from chain_solver.core.graph import FormulaGraph
from chain_solver.core.step_record import ChainStep, MissingVarsError
from chain_solver.core._strategy_helpers import (
    deterministic_order, solvable_targets, try_solve_one, required_for,
    solvable_for,
)
from chain_solver.core._backward_strategy import backward_chain
from chain_solver.core._bfs_strategy import exhaustive_bfs
from chain_solver.core._system_strategy import (
    coupled_system, diagnose_missing, SYSTEM_TOO_LARGE,
)
from chain_solver.core.step_record import FailureMode
from chain_solver.data.formula_contexts import (
    detect_context, is_compatible,
)
from chain_solver.data.variable_aliases import expand_knowns


def _relevant_vars(
    solver: Solver, universe: set[str], target_formula_id: str,
    target_var: str, max_depth: int = 6,
) -> set[str]:
    """Variables that could plausibly contribute to producing
    ``target_var`` of ``target_formula_id``.

    Backward closure: start from target formula's vars; for each var
    that's not the target itself, find every formula that lists it
    as a solve_for and add THEIR vars; repeat. Bounded by depth.

    Used by the greedy strategy to ignore formulas that compute
    physically-irrelevant quantities (e.g. cross_section_circle
    interpreting a toroid's inner diameter d as a cross-section
    diameter, then deriving an unrelated A and r).
    """
    target_info = solver.formulas[target_formula_id]
    relevant: set[str] = set((target_info.get('variables', {}) or {}).keys())
    frontier = set(relevant)
    for _ in range(max_depth):
        new_frontier: set[str] = set()
        for v in frontier:
            if v == target_var:
                continue
            # Producers of v: formulas where v ∈ solve_for and v is a
            # declared variable.
            for fid in universe:
                info = solver.formulas[fid]
                if v not in (info.get('variables', {}) or {}):
                    continue
                if v not in (info.get('solve_for', []) or []):
                    continue
                if v not in solvable_for(info):
                    continue
                fvars = set((info.get('variables', {}) or {}).keys())
                added = fvars - relevant
                if added:
                    new_frontier |= added
                    relevant |= fvars
        if not new_frontier:
            break
        frontier = new_frontier
    return relevant


def _greedy_forward(
    solver: Solver, universe: set[str], knowns: dict[str, float],
    target_var: str, verbose: bool = True,
    target_formula_id: str | None = None,
) -> tuple[list[ChainStep], dict[str, float]]:
    """Greedy forward propagation. Returns ``(steps, final_knowns)``.

    Two key choices:

    * **Relevance filter**: only attempt to derive variables that are
      in the backward-closure of the target. This prevents physically
      wrong paths like deriving A from a toroid's inner diameter when
      the user actually wants B/H/Φ.
    * **Tiebreaker by user-input usage**: when several formulas can
      produce the same variable, prefer the one that consumes more
      *user-provided* knowns rather than derived ones. mean_path_toroid
      using {D, d} beats a formula using only {d} for that same var.
    """
    knowns = {k: v for k, v in knowns.items() if v is not None}
    user_knowns = set(knowns.keys())
    steps: list[ChainStep] = []

    if target_formula_id:
        relevant = _relevant_vars(
            solver, universe, target_formula_id, target_var)
    else:
        relevant = None  # no filter

    target_neighbour_vars: set[str] = set()
    for fid in universe:
        info = solver.formulas[fid]
        decl = set((info.get('variables', {}) or {}).keys())
        if target_var in decl:
            target_neighbour_vars |= decl

    if verbose:
        print(f"[chain] greedy start. target={target_var}, "
              f"knowns={sorted(knowns.keys())}, "
              f"universe size={len(universe)}, "
              f"relevant vars: {len(relevant) if relevant else 'all'}")

    progress = True
    rounds = 0
    while progress and target_var not in knowns and rounds < 50:
        progress = False
        rounds += 1
        candidates: list[tuple[int, int, str, str, dict]] = []
        for fid in deterministic_order(universe):
            info = solver.formulas[fid]
            for v, used in solvable_targets(info, knowns):
                if relevant is not None and v not in relevant:
                    continue
                if v == target_var:
                    rank = 0
                elif v in target_neighbour_vars:
                    rank = 1
                else:
                    rank = 2
                # Tiebreak: prefer formulas using more *user* knowns
                user_inputs_used = len(set(used.keys()) & user_knowns)
                candidates.append(
                    (rank, -user_inputs_used, fid, v, used))
        candidates.sort(key=lambda c: (c[0], c[1], c[2], c[3]))

        for rank, _neg_user_used, fid, v, used in candidates:
            if v in knowns:
                continue
            val = try_solve_one(solver.formulas[fid], used, v)
            if val is None:
                continue
            steps.append(ChainStep(
                formula_id=fid,
                solved_var=v,
                value=val,
                knowns_before=dict(used),
            ))
            knowns[v] = val
            if verbose:
                print(f"[chain] round {rounds}: {fid} → {v} = {val:g} "
                      f"(rank {rank})")
            progress = True
            break

    if verbose:
        print(f"[chain] greedy done after {rounds} rounds. "
              f"target reached: {target_var in knowns}")
    return steps, knowns


def _prune_to_target(
    steps: list[ChainStep], target_var: str,
) -> list[ChainStep]:
    """Keep only steps that contribute to producing ``target_var``."""
    if not steps:
        return steps
    needed = {target_var}
    keep: list[bool] = [False] * len(steps)
    for i in range(len(steps) - 1, -1, -1):
        s = steps[i]
        if s.solved_var in needed:
            keep[i] = True
            needed.discard(s.solved_var)
            needed |= set(s.knowns_before.keys())
    return [s for s, k in zip(steps, keep) if k]


def solve_chain(
    target_formula_id: str, target_var: str,
    knowns: dict[str, float], universe: set[str] | None = None,
    solver: Solver | None = None, verbose: bool = False,
    geometry: str | None = None,
) -> list[ChainStep] | MissingVarsError:
    """Solve for ``target_var`` using formulas from ``universe``.

    Strategy order (each capped to be fast):
    1. **Backward chaining** (``_backward_strategy``) — primary
       strategy. Walks back from the goal; only visits relevant
       formulas. Picks the chain that consumes the most user inputs
       (matches user intent).
    2. **Greedy forward** — fallback when backward couldn't reach
       (e.g. target_var doesn't have a clean producer chain).
    3. **Exhaustive BFS** — last resort within bounded depth.
    4. **Coupled sympy system** — for genuinely coupled cases.

    All strategies use ``fast_solve`` for cached lambdified
    evaluation, so the symbolic rearrangement is paid once per
    (formula, target) and re-evaluations are microsecond-cheap.
    """
    solver = solver or Solver()
    if target_formula_id not in solver.formulas:
        return MissingVarsError(
            target_var=target_var,
            reason=f"Unbekannte Formel: {target_formula_id}",
            failure_mode=FailureMode.INTERNAL_ERROR,
        )
    target_info = solver.formulas[target_formula_id]
    if target_var not in (target_info.get('variables', {}) or {}):
        return MissingVarsError(
            target_var=target_var,
            reason=f"Variable '{target_var}' nicht in "
                   f"Formel '{target_formula_id}'",
            failure_mode=FailureMode.INTERNAL_ERROR,
        )

    if universe is None:
        graph = FormulaGraph(solver)
        universe = graph.universe(target_formula_id)

    cleaned = {k: v for k, v in knowns.items() if v is not None}

    # Determine the active physical context. Explicit user choice
    # (geometry parameter) wins; otherwise auto-detect from inputs.
    # Why: even "general" target variables like B can be reached via
    # *geometry-specific* formula chains. Picking "Toroid" must
    # forbid `h_straight_conductor` even though both can produce H.
    ctx = (geometry or '').strip() or detect_context(cleaned.keys())
    if ctx:
        if verbose:
            print(f"[chain] active context: {ctx}")
        universe = {
            fid for fid in universe
            if is_compatible(fid, ctx) or fid == target_formula_id
        }
        if verbose:
            print(f"[chain] universe filtered to "
                  f"{len(universe)} formulas")

    # Variable aliasing: if the user gave H but a downstream formula
    # wants H_Fe (same physical quantity in iron), copy the value to
    # the alias so chains aren't broken by historical naming splits.
    # Strictly additive — never overwrites existing entries.
    cleaned_pre_alias = cleaned
    cleaned = expand_knowns(cleaned, ctx)
    if verbose and cleaned != cleaned_pre_alias:
        added = set(cleaned) - set(cleaned_pre_alias)
        if added:
            print(f"[chain] aliased inputs: {sorted(added)}")

    if verbose:
        print(f"\n[chain] === solve_chain target_formula="
              f"{target_formula_id} target_var={target_var}")
        print(f"[chain] inputs: {cleaned}")

    if target_var in cleaned:
        if verbose:
            print(f"[chain] target already known")
        return []

    # Always-defined collector for partial steps from greedy/BFS;
    # surfaced in MissingVarsError if every strategy fails. Avoids the
    # fragile `'steps' in dir()` idiom that doesn't work reliably
    # outside class bodies.
    steps: list[ChainStep] = []

    # 1. Backward chaining (primary, fastest, most-correct path)
    bw = backward_chain(solver, universe, cleaned, target_var,
                        target_formula_id=target_formula_id,
                        verbose=verbose)
    if bw is not None:
        if verbose:
            print(f"[chain] SUCCESS via backward chain "
                  f"({len(bw)} steps)")
        return bw

    # 2. Greedy forward (fallback)
    if verbose:
        print(f"[chain] backward chain found nothing — trying greedy")
    new_steps, final = _greedy_forward(
        solver, universe, cleaned, target_var, verbose=verbose,
        target_formula_id=target_formula_id)
    steps = new_steps
    if target_var in final:
        pruned = _prune_to_target(steps, target_var)
        if verbose:
            print(f"[chain] SUCCESS via greedy ({len(pruned)} steps)")
        return pruned

    # 3. Exhaustive BFS
    if verbose:
        print(f"[chain] greedy failed — trying BFS")
    bfs = exhaustive_bfs(solver, universe, cleaned, target_var)
    if bfs is not None:
        pruned = _prune_to_target(bfs, target_var)
        if verbose:
            print(f"[chain] SUCCESS via BFS ({len(pruned)} steps)")
        return pruned

    # 4. Coupled system
    if verbose:
        print(f"[chain] BFS failed — trying coupled system")
    sys_step = coupled_system(solver, universe, cleaned, target_var)
    if isinstance(sys_step, list):
        if verbose:
            print(f"[chain] SUCCESS via coupled system")
        return sys_step
    system_too_large = (sys_step == SYSTEM_TOO_LARGE)

    missing = diagnose_missing(
        solver, universe, cleaned, target_var, target_formula_id)

    if system_too_large:
        # The chain is solvable in principle but the equation graph is
        # too tangled for sympy. The user's right move is usually to
        # provide one intermediate value (e.g. compute B = Φ/A by hand
        # and feed B in) so the solver only has to handle the rest.
        reason = (f"Die Formelkette zur Berechnung von '{target_var}' "
                  f"ist zu komplex für die automatische Lösung. "
                  f"Tipp: Eine Zwischengrösse von Hand berechnen und "
                  f"eingeben — z.B. eine der vorgeschlagenen Variablen "
                  f"({', '.join(missing[:4]) if missing else 'eine Zwischenformel'})"
                  f" — dann läuft die Kette weiter.")
        return MissingVarsError(
            target_var=target_var,
            missing=missing,
            reason=reason,
            partial_steps=steps,
            failure_mode=FailureMode.SYSTEM_TOO_LARGE,
        )

    return MissingVarsError(
        target_var=target_var,
        missing=missing,
        reason=("Aktuelle Eingaben reichen nicht aus, um "
                f"'{target_var}' zu berechnen. Zusätzlich nötig: "
                f"{', '.join(missing[:6]) if missing else '(unbestimmt)'}"),
        partial_steps=steps,
        failure_mode=FailureMode.MISSING_INPUTS,
    )
