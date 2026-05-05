"""Target picker — search bar + geometry-context dropdown + ranked
list of (formula, variable) entries. Choosing a row commits both the
formula AND the specific variable to solve for, and (optionally) a
manual geometry context that overrides auto-detection.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal, QTimer
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QHBoxLayout, QPushButton, QComboBox,
)

from chain_solver.core.search import FormulaSearch
from src.gui.losungsweg import _latex_to_display


# Pretty German labels for each geometry tag known to the engine.
GEOMETRY_CHOICES = [
    ("",                     "Automatisch erkennen"),
    ("toroid",               "Ringkern (Toroid)"),
    ("solenoid",             "Zylinderspule (Solenoid)"),
    ("straight_conductor",   "Gerader Leiter"),
    ("parallel_conductors",  "Parallele Leiter"),
    ("transformer",          "Transformator"),
    ("air_gap_circuit",      "Magnetkreis mit Luftspalt"),
    ("voice_coil",           "Tauchspule (Lautsprecher/Motor)"),
    ("point_charge",         "Bewegte Ladung (Lorentz)"),
    ("circuit_rl",           "RL-Kreis (Gleich/Wechselstrom)"),
    ("resonant_lc",          "Schwingkreis (LC)"),
    ("general",              "Nur geometrie-unabhängige Formeln (kein Aufbau)"),
]


class SearchPanel(QWidget):
    """Search bar + geometry dropdown + list.
    Emits ``targetChosen(formula_id, target_var, geometry)``.
    ``geometry`` is one of the GEOMETRY_CHOICES keys, or '' for
    automatic detection from the user's inputs.
    """

    targetChosen = pyqtSignal(str, str, str)

    def __init__(self, search: FormulaSearch | None = None, parent=None):
        super().__init__(parent)
        self.search = search or FormulaSearch()

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 28, 24, 24)
        root.setSpacing(14)

        title = QLabel("Was möchtest du berechnen?")
        title.setObjectName("Hero")
        root.addWidget(title)

        sub = QLabel(
            "Wähle die gesuchte Grösse — jede solvable Variable jeder "
            "Formel ist hier einzeln auswählbar. Tippfehler, Synonyme "
            "und Variablensymbole funktionieren alle "
            "(z. B. „Permeabilitätszahl“, „Durchflutung“, „μᵣ“, "
            "„permabilitaet“, „Windungszahl“).")
        sub.setStyleSheet("color:#5a6070; font-size:12px;")
        sub.setWordWrap(True)
        root.addWidget(sub)

        self.search_box = QLineEdit()
        self.search_box.setObjectName("SearchBox")
        self.search_box.setPlaceholderText(
            "Suche … (z. B. „Windungszahl“, „Resonanzfrequenz“, „X_L“)")
        self.search_box.textChanged.connect(self._on_query_changed)
        self.search_box.returnPressed.connect(self._on_enter)
        root.addWidget(self.search_box)

        # Geometry-context dropdown. Default: "" = automatic detection
        # based on which input variables the user enters later.
        geom_row = QHBoxLayout()
        geom_row.setSpacing(8)
        geom_row.addWidget(QLabel("Aufbau:"))
        self.geom_combo = QComboBox()
        self.geom_combo.setObjectName("UnitCombo")
        self.geom_combo.setMinimumWidth(260)
        for tag, label in GEOMETRY_CHOICES:
            self.geom_combo.addItem(label, tag)
        self.geom_combo.setToolTip(
            "Optional: lege explizit fest, um welchen Aufbau es geht. "
            "Bei „Automatisch erkennen“ leitet die Engine den Kontext "
            "aus den eingegebenen Variablen ab (z. B. D + d → Ringkern).")
        geom_row.addWidget(self.geom_combo)
        geom_row.addStretch(1)
        root.addLayout(geom_row)

        self.results = QListWidget()
        self.results.itemDoubleClicked.connect(self._on_item_activated)
        root.addWidget(self.results, 1)

        action = QHBoxLayout()
        self.count_lbl = QLabel("")
        self.count_lbl.setStyleSheet("color:#5a6070; font-size:11px;")
        action.addWidget(self.count_lbl)
        action.addStretch(1)
        self.choose_btn = QPushButton("Weiter →")
        self.choose_btn.setObjectName("Primary")
        self.choose_btn.clicked.connect(self._on_choose_btn)
        action.addWidget(self.choose_btn)
        root.addLayout(action)

        # Debounce keystrokes for smooth typing
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(80)  # #58: 80ms still groups burst keystrokes
        self._debounce.timeout.connect(self._refresh)
        self._refresh()

    def _on_query_changed(self, _txt: str):
        self._debounce.start()

    def _refresh(self):
        q = self.search_box.text().strip()
        hits = self.search.search(q, top_k=999)
        self.results.clear()
        for h in hits:
            formula_pretty = _latex_to_display(h.formula_text) if \
                h.formula_text else ''
            desc = h.var_description or ''
            # Show the unit so collisions like Q (Coulomb, Lorentz) vs
            # Q_coil (dimensionless, Spulengüte) vs Q (dimensionless,
            # Schwingkreis-Güte) are visually distinguishable. Without
            # this the student sees three identical-looking "Q ·"
            # rows and may pick the wrong one.
            unit = self._unit_for(h.formula_id, h.target_var)
            unit_part = f"  [{unit}]" if unit and unit not in ('1', '-') \
                else ('  [-]' if unit in ('1', '-') else '')
            label = (f"{desc or h.var_symbol}  ·  "
                     f"{h.var_symbol}{unit_part}  →  "
                     f"{h.name_de}    [{formula_pretty}]")
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole,
                         (h.formula_id, h.target_var))
            self.results.addItem(item)
        if self.results.count() > 0:
            self.results.setCurrentRow(0)
        self.count_lbl.setText(f"{self.results.count()} Treffer")

    def _unit_for(self, formula_id: str, target_var: str) -> str:
        """Look up the variable's unit from the master formula DB."""
        try:
            info = self.search.solver.formulas.get(formula_id)
            if not info:
                return ''
            v = (info.get('variables', {}) or {}).get(target_var)
            if v:
                return v.get('unit', '') or ''
        except Exception:
            pass
        return ''

    def _on_enter(self):
        # #57: The user may have hit Enter before the debounce timer fired,
        # meaning the list still reflects the *previous* query. Cancel the
        # pending debounce and force a synchronous refresh first so we always
        # act on up-to-date results.
        self._debounce.stop()
        self._refresh()
        if self.results.count() > 0:
            self.results.setCurrentRow(0)
            self._on_choose_btn()

    def _on_item_activated(self, item: QListWidgetItem):
        data = item.data(Qt.ItemDataRole.UserRole)
        if not data:
            return
        fid, var = data
        self.targetChosen.emit(fid, var, self.geom_combo.currentData() or '')

    def _on_choose_btn(self):
        item = self.results.currentItem()
        if item is None and self.results.count() > 0:
            self.results.setCurrentRow(0)
            item = self.results.currentItem()
        if item is None:
            return
        data = item.data(Qt.ItemDataRole.UserRole)
        if not data:
            return
        fid, var = data
        self.targetChosen.emit(fid, var, self.geom_combo.currentData() or '')
