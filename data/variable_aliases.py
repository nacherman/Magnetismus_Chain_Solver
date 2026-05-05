"""Variable aliases — physically identical quantities under different names.

Background
----------
The 63 formulas in ``output/formulas/formulas.json`` were authored over
time by different teachers and from different reference books. Some
physically-identical quantities ended up with different variable names
across formulas:

* ``H`` (h_toroid, b_from_h) vs ``H_Fe`` (air_gap_circuit) — both are
  magnetic field strength in iron.
* ``l`` (reluctance, inductance_basic) vs ``l_m`` (h_toroid) vs
  ``l_Fe`` (air_gap_circuit, al_definition) — all mean field-line
  length in a magnetic circuit.
* ``L`` vs ``L_total`` — total inductance, produced by coils_series /
  coils_parallel as ``L_total`` but consumed by downstream RL/energy
  formulas as ``L``.

Without an alias mechanism the chain solver treats these as unrelated
variables and breaks chains that physically should connect (the user
case "Θ from H + l_Fe" being the canonical example).

Design
------
Two tiers of equivalence:

* ``ALWAYS_EQUIVALENT`` — pairs that are interchangeable in EVERY
  context (e.g. L↔L_total: total inductance is just inductance).
* ``CONDITIONAL_EQUIVALENT`` — equivalences that only hold when the
  active geometry context permits (e.g. H↔H_Fe is true in pure-iron
  and toroid contexts, but H_L≠H_Fe in air-gap contexts because they
  refer to different regions).

The chain solver calls :func:`expand_knowns` once at the start of
``solve_chain`` to fan out user-provided values to all aliases that
apply in the active context. It also calls :func:`backfill_aliases`
after each successful step so that values produced in one variable
become visible under their alias names for downstream steps.

This is intentionally additive — it never removes or transforms
existing entries, only inserts alias copies where a name was missing.
"""
from __future__ import annotations


# Always-equivalent classes. Each class is a frozenset of variable
# names that refer to the same physical quantity in any context.
ALWAYS_EQUIVALENT: list[frozenset[str]] = [
    # Total inductance: coils_series/coils_parallel produce L_total;
    # everything downstream (energy_magnetic, rl_*, inductive_reactance)
    # uses L. Same Henrys, same physics.
    frozenset({'L', 'L_total'}),
]


# Geometry-conditional classes. Each entry is
# ``(equivalence_set, allowed_contexts)``. The alias is active only
# when the chain solver's detected/chosen context is in the allowed
# set (or when no context is detected — then we fall back to
# always-equivalent behavior to be permissive).
#
# ``allowed_contexts`` uses the same geometry vocabulary as
# ``formula_contexts.FORMULA_GEOMETRY``.
CONDITIONAL_EQUIVALENT: list[tuple[frozenset[str], frozenset[str]]] = [
    # Field strength H ↔ H_Fe — same field strength inside iron.
    # NOT included: H_L (air-gap field). In air_gap_circuit problems
    # H_Fe and H_L are physically different — bridging them would
    # produce wrong answers. Only safe in pure-iron contexts.
    (
        frozenset({'H', 'H_Fe'}),
        frozenset({'toroid', 'solenoid', 'transformer'}),
    ),

    # Mean field-line length: l ↔ l_m ↔ l_Fe.
    # All three name the same physical quantity (mean path length
    # around a magnetic circuit). air_gap_circuit IS allowed because
    # there l_Fe is the iron-portion length and is consistent with
    # how reluctance/inductance_basic use l for the same iron.
    (
        frozenset({'l', 'l_m', 'l_Fe'}),
        frozenset({'toroid', 'solenoid', 'transformer',
                   'air_gap_circuit'}),
    ),
]


def _active_classes(context: str | None) -> list[frozenset[str]]:
    """Return all equivalence classes active in the given context.

    A ``None`` or empty context means no geometry was detected —
    only ``ALWAYS_EQUIVALENT`` applies. We deliberately do NOT
    fall back to all conditional classes in that case, because
    expanding H↔H_Fe outside an iron-circuit context could pollute
    air-gap chains where the two are genuinely different.
    """
    classes: list[frozenset[str]] = list(ALWAYS_EQUIVALENT)
    if context:
        for cls, allowed in CONDITIONAL_EQUIVALENT:
            if context in allowed:
                classes.append(cls)
    return classes


def expand_knowns(
    knowns: dict[str, float], context: str | None,
) -> dict[str, float]:
    """Return a new dict with alias entries populated.

    For every variable in ``knowns`` whose value is non-None, copy
    that value to every alias in the same equivalence class — but only
    if the alias is not already set in ``knowns`` (existing values
    win, never overwritten).

    Parameters
    ----------
    knowns
        User-provided variable values (or accumulated chain knowns).
    context
        Active geometry tag (one of ``FORMULA_GEOMETRY`` values),
        or None / empty if not detected.

    Returns
    -------
    A new dict containing all original entries plus alias copies.
    """
    if not knowns:
        return dict(knowns)
    classes = _active_classes(context)
    if not classes:
        return dict(knowns)
    expanded = dict(knowns)
    for cls in classes:
        # Find which member(s) of this class are already populated.
        present = [v for v in cls if v in knowns and knowns[v] is not None]
        if not present:
            continue
        # Pick the first (deterministic — but all should hold the same
        # physical value, so the choice doesn't matter numerically).
        canonical_value = knowns[sorted(present)[0]]
        for alias in cls:
            if alias not in expanded or expanded[alias] is None:
                expanded[alias] = canonical_value
    return expanded


def backfill_aliases(
    knowns: dict[str, float], newly_solved_var: str,
    newly_solved_value: float, context: str | None,
) -> dict[str, float]:
    """After a chain step produces ``newly_solved_var = newly_solved_value``,
    populate any alias names that aren't yet in ``knowns``.

    Returns a new dict (does not mutate input).

    Used by the strategies so that a step that solves for ``H_Fe`` makes
    ``H`` available to the next step that needs it (and vice versa).
    """
    classes = _active_classes(context)
    out = dict(knowns)
    out[newly_solved_var] = newly_solved_value
    for cls in classes:
        if newly_solved_var in cls:
            for alias in cls:
                if alias not in out or out[alias] is None:
                    out[alias] = newly_solved_value
    return out


def equivalence_class_of(var: str, context: str | None) -> frozenset[str]:
    """Return the equivalence class containing ``var`` in the given
    context, or a single-element frozenset({var}) if ``var`` has no
    active aliases.

    Used by introspection / diagnostic code to explain to the user
    why a value given as ``H`` was used to satisfy a requirement for
    ``H_Fe``.
    """
    for cls in _active_classes(context):
        if var in cls:
            return cls
    return frozenset({var})
