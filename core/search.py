"""Robust fuzzy formula search with synonym expansion.

Each search hit is a **(formula_id, target_var)** pair so the user can
pick the exact quantity they want, not just a formula. With 63
formulas and 2-5 solvable variables each, this gives ~200 searchable
entries instead of 63.

Goals (per user):
* Tolerate spelling errors / typos / Umlaut quirks.
* Find via German aliases and variable synonyms.
* Doesn't need to be lightning fast, but must be **reliable**.
* Show the formula's Formelzeichen (LaTeX) alongside the name.

Implementation: rapidfuzz token_set_ratio + partial_ratio over a
per-entry haystack assembled from the formula's name, the variable's
description and symbol, and the matching synonym entries.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from rapidfuzz import fuzz

from src.calculator.solver import Solver
from src.calculator.universal_solver import solvable_variables

from chain_solver.data.synonyms import aliases_for, VARIABLE_ALIASES


_STOPWORDS = {
    'der', 'die', 'das', 'und', 'oder', 'aus', 'für', 'fuer',
    'mit', 'von', 'bei', 'im', 'in', 'am', 'an', 'zu', 'auf',
    'eine', 'einer', 'eines', 'ein', 'einen',
    'the', 'and', 'or', 'from', 'for', 'with', 'of', 'to',
}


def _normalize(s: str) -> str:
    """Lowercase, strip diacritics, drop punctuation + stopwords."""
    if not s:
        return ''
    s = s.lower()
    s = unicodedata.normalize('NFKD', s)
    s = ''.join(c for c in s if not unicodedata.combining(c))
    for a, b in (('ß', 'ss'), ('ä', 'ae'), ('ö', 'oe'), ('ü', 'ue')):
        s = s.replace(a, b)
    s = re.sub(r'[^\w\s]', ' ', s, flags=re.UNICODE)
    tokens = [t for t in s.split() if t and t not in _STOPWORDS]
    return ' '.join(tokens)


@dataclass
class SearchHit:
    formula_id: str
    target_var: str        # the specific variable this entry solves for
    score: float
    name_de: str           # formula name
    var_symbol: str        # e.g. "Θ" or "N"
    var_description: str   # short German description of the variable
    formula_text: str      # plain-text formula (e.g. "Theta = I*N")


class FormulaSearch:
    """Builds and queries the per-(formula, variable) search index."""

    def __init__(self, solver: Solver | None = None):
        self.solver = solver or Solver()
        self._entries: list[SearchHit] = []
        # Per-entry haystack tuple (strong, full, raw_symbols)
        self._haystacks: list[tuple[str, str, set[str]]] = []
        self._build_index()

    def _build_index(self) -> None:
        for fid, info in self.solver.formulas.items():
            variables = info.get('variables', {}) or {}
            constants = (info.get('constants', {}) or {}).keys()
            try:
                solvable = solvable_variables(info)
            except Exception:
                solvable = set(variables.keys())
            # Fall back to declared variables if introspection
            # returned nothing (info-only formula). The user can still
            # pick those — the engine may surprise us.
            if not solvable:
                solvable = set(variables.keys())
            preferred_order = info.get('solve_for', []) or []
            ordered = [v for v in preferred_order
                       if v in variables and v not in constants
                       and v in solvable]
            ordered += [v for v in variables.keys()
                        if v not in constants and v not in ordered
                        and v in solvable]

            formula_aliases = aliases_for(fid, list(variables.keys()))
            name_de = info.get('name_de', fid)
            name_en = info.get('name_en', '')
            circuit = (info.get('circuit_description', '') or '')[:300]
            formula_text = info.get('formula_latex', '') or ''

            for vname in ordered:
                vmeta = variables[vname]
                vsym = vmeta.get('symbol', vname)
                vdesc = vmeta.get('description', '')
                vunit = vmeta.get('unit', '')
                var_aliases = VARIABLE_ALIASES.get(vname, [])

                strong_parts = [
                    name_de, name_en, vsym, vname, vdesc,
                    ' '.join(var_aliases),
                ]
                full_parts = strong_parts + [
                    circuit, ' '.join(formula_aliases), vunit,
                ]
                strong = _normalize(' '.join(p for p in strong_parts if p))
                full = _normalize(' '.join(p for p in full_parts if p))
                # Drop single-char tokens to avoid matching "i"
                # against half the database
                strong = ' '.join(t for t in strong.split() if len(t) > 1)
                full = ' '.join(t for t in full.split() if len(t) > 1)

                symbols = {vname.lower(), vsym.lower()}

                hit = SearchHit(
                    formula_id=fid, target_var=vname, score=0.0,
                    name_de=name_de, var_symbol=vsym,
                    var_description=vdesc, formula_text=formula_text,
                )
                self._entries.append(hit)
                self._haystacks.append((strong, full, symbols))

    def search(self, query: str, top_k: int = 999) -> list[SearchHit]:
        if not query or not query.strip():
            sorted_entries = sorted(
                self._entries,
                key=lambda h: (h.formula_id, h.target_var)
            )
            return [SearchHit(
                formula_id=h.formula_id, target_var=h.target_var,
                score=100.0, name_de=h.name_de,
                var_symbol=h.var_symbol,
                var_description=h.var_description,
                formula_text=h.formula_text,
            ) for h in sorted_entries][:top_k]

        raw = query.strip().lower()
        nquery = _normalize(query)
        if not nquery:
            return []

        # Single-letter queries ("Q", "B", "I", …) are usually symbol
        # lookups. Fuzzy/substring scoring on one character is too broad
        # and can rank unrelated words (e.g. "Querschnitt") as perfect.
        if len(nquery.split()) == 1 and len(nquery) == 1:
            out: list[SearchHit] = []
            for hit, (_strong, _full, symbols) in zip(
                    self._entries, self._haystacks):
                if raw not in symbols and nquery not in symbols:
                    continue
                out.append(SearchHit(
                    formula_id=hit.formula_id,
                    target_var=hit.target_var, score=100.0,
                    name_de=hit.name_de, var_symbol=hit.var_symbol,
                    var_description=hit.var_description,
                    formula_text=hit.formula_text,
                ))
            out.sort(key=lambda h: (h.formula_id, h.target_var))
            return out[:top_k]

        out: list[SearchHit] = []
        for hit, (strong, full, symbols) in zip(
                self._entries, self._haystacks):
            score = self._score(raw, nquery, strong, full, symbols)
            if score > 35:
                out.append(SearchHit(
                    formula_id=hit.formula_id,
                    target_var=hit.target_var, score=score,
                    name_de=hit.name_de, var_symbol=hit.var_symbol,
                    var_description=hit.var_description,
                    formula_text=hit.formula_text,
                ))
        out.sort(key=lambda h: -h.score)
        return out[:top_k]

    @staticmethod
    def _score(raw: str, nquery: str, strong: str, full: str,
               symbols: set[str]) -> float:
        s_strong_t = fuzz.token_set_ratio(nquery, strong) if strong else 0
        s_strong_p = fuzz.partial_ratio(nquery, strong) if strong else 0
        s_full_t = fuzz.token_set_ratio(nquery, full) if full else 0
        s_full_p = fuzz.partial_ratio(nquery, full) if full else 0
        strong_best = max(s_strong_t, s_strong_p)
        full_best = max(s_full_t, s_full_p)
        score = max(strong_best, full_best - 8)
        if nquery and nquery in strong:
            score = max(score, 92)
        elif nquery and nquery in full:
            score = max(score, 78)
        short_tokens = [t for t in nquery.split() if len(t) == 1]
        if short_tokens:
            if any(t in symbols for t in short_tokens):
                score = max(score, 90)
            else:
                # Keep symbol-bearing phrases ("B in Eisen", "H im Luftspalt")
                # from being dominated by entries that only match the word part.
                score -= 25
        if raw in symbols:
            score = max(score, 95)
        return min(100.0, float(score))
