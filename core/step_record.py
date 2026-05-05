"""Lightweight value objects for the chain solver."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class FailureMode(Enum):
    """Why ``solve_chain`` could not produce a chain.

    The UI uses this to render context-appropriate help text instead
    of always showing "Eingaben unvollständig" — which is misleading
    when the real cause is search-space limit or naming mismatch.

    Members
    -------
    MISSING_INPUTS
        The user genuinely needs to provide more values. ``missing``
        lists which ones would unblock the next step.
    SEARCH_CAP
        Solver hit a search-space limit (BFS state cap, system-fallback
        unknown cap). Adding an *intermediate* value would break the
        problem into smaller chunks.
    FREE_VAR
        Target variable is on the ``_FREE_VARS`` blocklist — it's a
        genuine user input (x, y, B_r, H_c, ...) that no formula can
        derive.
    ALIAS_MISMATCH
        Inputs are physically present but under variable names the
        target formula doesn't recognise. After Schicht 2 (variable
        aliasing) this should be rare; if it appears, the alias table
        needs an entry.
    SYSTEM_TOO_LARGE
        Coupled-system fallback could not reduce the equation set
        below its complexity cap.
    INTERNAL_ERROR
        An unexpected exception inside the solver. Treat as a bug.
    """
    MISSING_INPUTS = "missing_inputs"
    SEARCH_CAP = "search_cap"
    FREE_VAR = "free_var"
    ALIAS_MISMATCH = "alias_mismatch"
    SYSTEM_TOO_LARGE = "system_too_large"
    INTERNAL_ERROR = "internal_error"


@dataclass
class ChainStep:
    """One application of a single formula in a chain.

    ``knowns_before`` is a snapshot of the values known *before* this
    step ran — useful for the Lösungsweg renderer which needs to
    substitute exactly those values into step 3 of the per-formula
    template.
    """
    formula_id: str
    solved_var: str
    value: float
    knowns_before: dict[str, float] = field(default_factory=dict)


@dataclass
class MissingVarsError:
    """Returned by ``solve_chain`` when no path exists with the given
    inputs. ``missing`` lists every variable that — if provided — would
    let the chain advance one more step toward the goal.

    ``failure_mode`` (added Session 3) lets the UI distinguish "give
    me more inputs" from "search budget exhausted" — different user
    actions resolve them.
    """
    target_var: str
    missing: list[str] = field(default_factory=list)
    reason: str = ''
    partial_steps: list[ChainStep] = field(default_factory=list)
    failure_mode: FailureMode = FailureMode.MISSING_INPUTS
