"""Unified input form — one ChainVarRow per variable in the universe.

Includes a top search bar so the user can quickly find a field by
typing part of its name or symbol — typing 'ur' finds 'mu_r'
(μᵣ, Permeabilitätszahl), typing 'durchm' finds 'd' and 'D'.
"""
from __future__ import annotations

import re
import unicodedata

from PyQt6.QtCore import pyqtSignal, QTimer
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea, QFrame,
    QPushButton, QSizePolicy, QGridLayout, QLineEdit,
)

from chain_solver.core.graph import VarMeta
from chain_solver.ui.var_row import ChainVarRow
from chain_solver.data.synonyms import VARIABLE_ALIASES


def _normalize_query(s: str) -> str:
    """ASCII-fold + lowercase so 'ur' matches 'μᵣ' (mu_r) etc."""
    s = (s or '').lower()
    s = unicodedata.normalize('NFKD', s)
    s = ''.join(c for c in s if not unicodedata.combining(c))
    for a, b in (('ß', 'ss'), ('ä', 'ae'), ('ö', 'oe'), ('ü', 'ue')):
        s = s.replace(a, b)
    return re.sub(r'[^\w\s]', ' ', s).strip()


def _row_haystack(vname: str, meta: VarMeta) -> str:
    """Searchable text for a row: var id, symbol, description, aliases."""
    aliases = VARIABLE_ALIASES.get(vname, [])
    parts = [vname, meta.symbol or '', meta.description or '',
             meta.unit or ''] + list(aliases)
    return _normalize_query(' '.join(p for p in parts if p))


class InputForm(QWidget):
    """Single-page input form. ``computeRequested`` carries the dict
    of all entered values; the host knows the target var already."""

    computeRequested = pyqtSignal(dict)
    backRequested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows: dict[str, ChainVarRow] = {}
        self._target_var = ''

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(10)
        self.back_btn = QPushButton("← Zurück zur Suche")
        self.back_btn.setObjectName("Ghost")
        self.back_btn.clicked.connect(self.backRequested.emit)
        head.addWidget(self.back_btn)
        head.addStretch(1)
        root.addLayout(head)

        self.gesucht_lbl = QLabel("Gesucht: —")
        self.gesucht_lbl.setObjectName("Hero")
        self.gesucht_lbl.setWordWrap(True)
        root.addWidget(self.gesucht_lbl)

        info_lbl = QLabel(
            "Trage alle bekannten Werte ein. Felder, die nicht zum "
            "Lösungsweg beitragen, kannst du leer lassen — die Engine "
            "findet automatisch jeden möglichen Weg.")
        info_lbl.setStyleSheet("color:#5a6070; font-size:12px;")
        info_lbl.setWordWrap(True)
        root.addWidget(info_lbl)

        # Field-search bar — filters the input rows in place
        self.row_search = QLineEdit()
        self.row_search.setObjectName("SearchBox")
        self.row_search.setPlaceholderText(
            "Feld suchen … (z. B. 'ur' für μᵣ, 'durchm', "
            "'feldlinienlänge')")
        self.row_search.textChanged.connect(self._on_row_search)
        root.addWidget(self.row_search)
        self._search_debounce = QTimer(self)
        self._search_debounce.setSingleShot(True)
        self._search_debounce.setInterval(120)
        self._search_debounce.timeout.connect(self._apply_row_filter)
        self._row_haystacks: dict[str, str] = {}

        # 2-column scrollable input grid
        self.scroll = QScrollArea()
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setWidgetResizable(True)
        self._rows_container = QWidget()
        self._rows_container.setObjectName("Content")
        self._grid = QGridLayout(self._rows_container)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(24)
        self._grid.setVerticalSpacing(2)
        self.scroll.setWidget(self._rows_container)
        self.scroll.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        root.addWidget(self.scroll, 1)

        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet(
            "color:#a0540a; font-size:12px; font-weight:600;")
        self.status_lbl.setWordWrap(True)
        self.status_lbl.hide()
        root.addWidget(self.status_lbl)

        action = QHBoxLayout()
        action.addStretch(1)
        self.compute_btn = QPushButton("Berechnen")
        self.compute_btn.setObjectName("Primary")
        self.compute_btn.clicked.connect(self._on_compute)
        action.addWidget(self.compute_btn)
        root.addLayout(action)

    def load(self, title: str, target_var: str,
             variables: dict[str, VarMeta]) -> None:
        """Populate the form for a new (formula, target_var) selection."""
        self._target_var = target_var
        self.gesucht_lbl.setText(f"Gesucht: {title}")
        self._clear_rows()
        self._row_haystacks.clear()
        # Order: target var first, then alphabetical.
        ordered_keys = ([target_var] if target_var in variables else []) + \
            sorted(v for v in variables.keys() if v != target_var)
        col_count = 2
        for i, vname in enumerate(ordered_keys):
            meta = variables.get(vname)
            if not meta:
                continue
            row = ChainVarRow(vname, meta)
            if vname == target_var:
                row.input.setEnabled(False)
                row.input.setPlaceholderText("(gesucht)")
                row.unit_combo.setEnabled(False)
                row.sym_lbl.setProperty('class', 'varSymTarget')
            self._rows[vname] = row
            self._row_haystacks[vname] = _row_haystack(vname, meta)
            r, c = divmod(i, col_count)
            self._grid.addWidget(row, r, c)
        self._grid.setColumnStretch(0, 1)
        self._grid.setColumnStretch(1, 1)
        self.status_lbl.hide()
        self.row_search.clear()

    def _on_row_search(self, _txt: str):
        self._search_debounce.start()

    def _apply_row_filter(self):
        q = _normalize_query(self.row_search.text())
        for vname, row in self._rows.items():
            if not q:
                row.setVisible(True)
                continue
            # Always show the target row
            if vname == self._target_var:
                row.setVisible(True)
                continue
            hay = self._row_haystacks.get(vname, '')
            row.setVisible(q in hay)

    def _clear_rows(self) -> None:
        # setParent(None) detaches from the layout; deleteLater() lets
        # Qt destroy the underlying C++ object so we don't accumulate
        # orphan QLineEdit/QComboBox children across navigations.
        self._rows.clear()
        while self._grid.count():
            item = self._grid.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()

    def collect_knowns(self) -> dict[str, float]:
        out: dict[str, float] = {}
        for vname, row in self._rows.items():
            if vname == self._target_var:
                continue
            v = row.value()
            if v is not None:
                out[vname] = v
        return out

    def show_missing(self, missing: list[str], reason: str,
                     partial_steps: list = None) -> None:
        """Show that the chain stalled. If ``partial_steps`` is provided,
        prepend a "Schon berechnet:"-summary so the user sees how far
        the solver got before running out of inputs (Session 3 fix:
        F6/Opus #53).
        """
        for row in self._rows.values():
            row.set_missing(False)
        for vname in missing[:6]:
            row = self._rows.get(vname)
            if row:
                row.set_missing(True,
                                "Wird für die Berechnung benötigt.")

        text = reason
        if partial_steps:
            # Render the chain so far in compact form. Each step:
            # "  <var> = <value:g>  (<formula_id>)"
            partial_lines = []
            for s in partial_steps:
                try:
                    val_str = f"{s.value:.4g}"
                except (TypeError, ValueError):
                    val_str = repr(s.value)
                partial_lines.append(
                    f"  {s.solved_var} = {val_str}  ({s.formula_id})")
            partial_block = "Schon berechnet:\n" + "\n".join(partial_lines)
            text = f"{partial_block}\n\n{reason}"

        self.status_lbl.setText(text)
        self.status_lbl.show()

    def clear_missing(self) -> None:
        for row in self._rows.values():
            row.set_missing(False)
        self.status_lbl.hide()

    def _on_compute(self):
        knowns = self.collect_knowns()
        self.computeRequested.emit({'knowns': knowns})
