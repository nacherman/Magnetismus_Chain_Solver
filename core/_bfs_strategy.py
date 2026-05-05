"""Exhaustive BFS over knowledge-states (strategy 2).

Uses ``solvable_targets`` so multi-equation formulas with phantom
variables (mean_path_toroid, cross_section_circle, h_field_2d, …) are
counted as solvable when their *required* inputs are present, not
their *declared* variable count.
"""
from __future__ import annotations

from collections import deque

from src.calculator.solver import Solver

from chain_solver.core.step_record import ChainStep
from chain_solver.core._strategy_helpers import (
    deterministic_order, solvable_targets, try_solve_one,
)


MAX_BFS_STATES = 30000
MAX_BFS_DEPTH = 12


def exhaustive_bfs(
    solver: Solver, universe: set[str], knowns: dict[str, float],
    target_var: str,
) -> list[ChainStep] | None:
    """Find the shortest chain that reaches a state where
    ``target_var`` is known. Returns None if no chain exists within
    the depth/state caps.

    State = frozenset of currently-known variable names. Transitions
    = applying a formula whose required inputs are all in the state
    AND whose numeric solve succeeds with the current values.
    """
    knowns = {k: v for k, v in knowns.items() if v is not None}
    start_keys = frozenset(knowns.keys())
    if target_var in start_keys:
        return []

    parent: dict[frozenset, tuple[frozenset, ChainStep]] = {}
    seen = {start_keys}
    q: deque[tuple[frozenset, dict[str, float], int]] = deque(
        [(start_keys, dict(knowns), 0)]
    )

    found_state: frozenset | None = None
    while q:
        state, cur_knowns, depth = q.popleft()
        if depth >= MAX_BFS_DEPTH:
            continue
        if len(seen) > MAX_BFS_STATES:
            break
        for fid in deterministic_order(universe):
            info = solver.formulas[fid]
            for v, used in solvable_targets(info, cur_knowns):
                if v in state:
                    continue
                val = try_solve_one(info, used, v)
                if val is None:
                    continue
                new_state = state | {v}
                if new_state in seen:
                    continue
                seen.add(new_state)
                step = ChainStep(
                    formula_id=fid, solved_var=v, value=val,
                    knowns_before=dict(used),
                )
                parent[new_state] = (state, step)
                if v == target_var:
                    found_state = new_state
                    q.clear()
                    break
                next_knowns = dict(cur_knowns)
                next_knowns[v] = val
                q.append((new_state, next_knowns, depth + 1))
            if found_state:
                break
        if found_state:
            break

    if found_state is None:
        return None

    chain_rev: list[ChainStep] = []
    cur = found_state
    while cur in parent:
        prev, step = parent[cur]
        chain_rev.append(step)
        cur = prev
    chain_rev.reverse()
    return chain_rev
