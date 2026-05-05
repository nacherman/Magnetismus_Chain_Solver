"""Variable-sharing graph for the chain solver.

Builds an undirected graph over all formulas in the project's master DB
where two formulas are connected if they share at least one *declared
variable* (entries of ``info["variables"]`` minus entries of
``info["constants"]``). The connected component of any starting formula
is the "universe" the chain solver may apply.

Constants like ``mu_0`` are excluded so they don't connect every formula
to every other one — they're available everywhere already.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Iterable

from src.calculator.solver import Solver


# Variables that, although declared as ``variables`` in some formulas,
# are universally available constants/auxiliary helpers and should NOT
# create an edge by themselves. ``mu_0`` is the most important — it's
# constant in `b_from_h` but in `permeability` it's a variable too, so
# the constants check below already skips it for `b_from_h`. This list
# catches a few extras like geometric helpers that crowd the universe
# without representing real physical coupling.
ALWAYS_TRIVIAL_VARS = {
    'mu_0',  # vacuum permeability — a constant in physics
    'pi',    # mathematical constant if it ever shows up
    'e',     # Euler's number
}


def _formula_var_set(info: dict) -> set[str]:
    """Return the set of variables for a formula that count for graph
    connectivity — declared variables minus declared constants minus the
    universally-trivial set."""
    variables = info.get('variables', {}) or {}
    constants = info.get('constants', {}) or {}
    return {v for v in variables.keys()
            if v not in constants and v not in ALWAYS_TRIVIAL_VARS}


@dataclass
class VarMeta:
    """Aggregated metadata for a variable across the universe."""
    name: str
    symbol: str
    unit: str
    description: str
    used_by: set[str] = field(default_factory=set)
    conflicts: list[str] = field(default_factory=list)


class FormulaGraph:
    """Lazy variable-sharing graph over all formulas in the Solver."""

    def __init__(self, solver: Solver | None = None):
        self.solver = solver or Solver()
        self._var_sets: dict[str, set[str]] = {}
        self._var_to_formulas: dict[str, set[str]] = {}
        self._build()

    def _build(self) -> None:
        for fid, info in self.solver.formulas.items():
            vs = _formula_var_set(info)
            self._var_sets[fid] = vs
            for v in vs:
                self._var_to_formulas.setdefault(v, set()).add(fid)

    def neighbours(self, fid: str) -> set[str]:
        """Formulas that share at least one variable with ``fid``."""
        out: set[str] = set()
        for v in self._var_sets.get(fid, set()):
            out |= self._var_to_formulas.get(v, set())
        out.discard(fid)
        return out

    def universe(self, target_fid: str) -> set[str]:
        """Connected component containing ``target_fid`` (cached)."""
        if target_fid not in self.solver.formulas:
            raise KeyError(f"Unbekannte Formel: {target_fid}")
        cached = getattr(self, '_universe_cache', None)
        if cached is None:
            cached = {}
            self._universe_cache = cached
        if target_fid in cached:
            return cached[target_fid]
        seen = {target_fid}
        q: deque[str] = deque([target_fid])
        while q:
            cur = q.popleft()
            for n in self.neighbours(cur):
                if n not in seen:
                    seen.add(n)
                    q.append(n)
        cached[target_fid] = seen
        return seen

    def collect_variables(
        self, formula_ids: Iterable[str],
        preferred_formula_id: str | None = None,
    ) -> dict[str, VarMeta]:
        """Deduplicated map of every declared variable across the given
        formulas. Constants are skipped (they're auto-injected by the
        solver anyway). The ``used_by`` set lists which formulas in
        ``formula_ids`` declare each variable.

        If ``preferred_formula_id`` is provided and present in
        ``formula_ids``, that formula's metadata is taken first. This
        avoids arbitrary first-seen selection for overloaded variables
        like ``A_Fe``/``Q`` where unit/description differ by formula.
        """
        out: dict[str, VarMeta] = {}
        ordered_ids = sorted(set(formula_ids))
        if preferred_formula_id and preferred_formula_id in ordered_ids:
            ordered_ids = [preferred_formula_id] + [
                f for f in ordered_ids if f != preferred_formula_id
            ]
        for fid in ordered_ids:
            info = self.solver.formulas.get(fid)
            if not info:
                continue
            constants = (info.get('constants', {}) or {}).keys()
            for vname, vmeta in (info.get('variables', {}) or {}).items():
                if vname in constants:
                    continue
                symbol = vmeta.get('symbol', vname)
                unit = vmeta.get('unit', '')
                desc = vmeta.get('description', '')
                if vname not in out:
                    out[vname] = VarMeta(
                        name=vname,
                        symbol=symbol,
                        unit=unit,
                        description=desc,
                    )
                else:
                    meta = out[vname]
                    if unit and meta.unit and unit != meta.unit:
                        msg = (f"Einheitenkonflikt: {meta.unit} "
                               f"(bevorzugt) vs {unit} in {fid}")
                        if msg not in meta.conflicts:
                            meta.conflicts.append(msg)
                    if symbol and meta.symbol and symbol != meta.symbol:
                        msg = (f"Symbolkonflikt: {meta.symbol} "
                               f"(bevorzugt) vs {symbol} in {fid}")
                        if msg not in meta.conflicts:
                            meta.conflicts.append(msg)
                    if desc and meta.description and desc != meta.description:
                        msg = f"Bedeutungsvariante in {fid}: {desc}"
                        if msg not in meta.conflicts:
                            meta.conflicts.append(msg)
                out[vname].used_by.add(fid)
        return out
