"""Main window — wires the four pages (search, input form, results,
settings) into a QStackedWidget and runs the chain solver on
Berechnen with full crash protection.
"""
from __future__ import annotations

import traceback

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QStackedWidget, QStatusBar, QPushButton, QApplication,
)

import threading

from src.calculator.solver import Solver
# universal_solver re-exports solvable_variables; use that to avoid the
# circular import that hits solver_introspect directly.
from src.calculator.universal_solver import solvable_variables
from src.desktop.theme import build_stylesheet, THEMES, DEFAULT_THEME
from src.gui.losungsweg import set_sig_digits

from chain_solver.core._persistent_cache import (
    warmup_parallel as warmup_all,
)

from chain_solver.core.graph import FormulaGraph
from chain_solver.core.search import FormulaSearch
from chain_solver.core.step_record import MissingVarsError
from chain_solver.data.formula_contexts import is_compatible
from chain_solver.ui.search_panel import SearchPanel
from chain_solver.ui.input_form import InputForm
from chain_solver.ui.results_view import ResultsView
from chain_solver.ui.settings_view import SettingsView
from chain_solver.ui.solve_worker import make_worker_thread


PAGE_SEARCH = 0
PAGE_INPUT = 1
PAGE_RESULTS = 2
PAGE_SETTINGS = 3


def _filter_universe_by_geometry(
    graph: FormulaGraph, target_fid: str, geometry: str,
) -> set[str]:
    """Restrict the reachable universe to formulas compatible with
    the explicit geometry selection. Empty geometry keeps full universe.
    """
    universe = set(graph.universe(target_fid))
    ctx = (geometry or '').strip()
    if not ctx:
        return universe
    return {
        fid for fid in universe
        if fid == target_fid or is_compatible(fid, ctx)
    }


class ChainSolverWindow(QMainWindow):
    solveRequested = pyqtSignal(int, str, str, dict, object, str, object)

    def __init__(self):
        super().__init__()
        self.solver = Solver()
        self.graph = FormulaGraph(self.solver)
        self.search = FormulaSearch(self.solver)

        self._theme_id = DEFAULT_THEME
        self._sig_digits = 3
        set_sig_digits(self._sig_digits)

        self.setWindowTitle("Magnetismus Chain Solver")
        self.resize(1280, 860)
        self.setMinimumSize(960, 660)

        self._current_target_fid: str | None = None
        self._current_target_var: str | None = None
        self._current_geometry: str = ''  # '' = auto-detect

        # Monotonically incremented per Berechnen click — stale results
        # from prior clicks (target changed mid-flight) get discarded.
        self._next_request_id: int = 1
        self._latest_request_id: int = 0

        self._build_ui()
        self._apply_theme(self._theme_id)

        self._solve_thread = None
        self._solve_worker = None
        try:
            # Background sympy precompile.
            threading.Thread(
                target=warmup_all, args=(self.solver,),
                daemon=True, name='fast-solver-warmup',
            ).start()

            # Background QThread for solve_chain so the GUI never freezes.
            self._solve_thread, self._solve_worker = make_worker_thread(self)
            self.solveRequested.connect(
                self._solve_worker.run, Qt.ConnectionType.QueuedConnection)
            self._solve_worker.done.connect(self._on_solve_done)
        except Exception:
            # If startup fails mid-way, don't leak a worker thread.
            try:
                if self._solve_thread and self._solve_thread.isRunning():
                    self._solve_thread.quit()
                    self._solve_thread.wait(500)
            except Exception:
                pass
            raise

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Top bar with title + settings button
        title_bar = QFrame()
        title_bar.setObjectName("TitleBar")
        tl = QHBoxLayout(title_bar)
        tl.setContentsMargins(22, 14, 22, 14)
        title = QLabel("Magnetismus Chain Solver")
        title.setObjectName("AppTitle")
        tl.addWidget(title)
        tl.addStretch(1)
        sub = QLabel("Schwesterprogramm — verkettet Formeln automatisch")
        sub.setStyleSheet("color:#5a6070; font-size:11px;")
        tl.addWidget(sub)
        self.settings_btn = QPushButton("⚙ Einstellungen")
        self.settings_btn.setObjectName("Ghost")
        self.settings_btn.clicked.connect(
            lambda: self.stack.setCurrentIndex(PAGE_SETTINGS))
        tl.addWidget(self.settings_btn)
        root.addWidget(title_bar)

        self.stack = QStackedWidget()

        self.search_page = SearchPanel(self.search)
        # targetChosen signature is (formula_id, target_var, geometry)
        self.search_page.targetChosen.connect(
            self._safe(self.on_target_chosen))
        self.stack.addWidget(self.search_page)

        self.input_page = InputForm()
        self.input_page.computeRequested.connect(
            self._safe(self.on_compute))
        self.input_page.backRequested.connect(self.on_back_to_search)
        self.stack.addWidget(self.input_page)

        self.results_page = ResultsView(self.solver)
        self.results_page.backRequested.connect(self.on_back_to_input)
        self.results_page.newQueryRequested.connect(self.on_back_to_search)
        self.stack.addWidget(self.results_page)

        self.settings_page = SettingsView(
            current_theme=self._theme_id, current_sig=self._sig_digits)
        self.settings_page.themeChosen.connect(self._apply_theme)
        self.settings_page.sigDigitsChanged.connect(self._on_sig_changed)
        self.settings_page.backRequested.connect(self.on_back_to_search)
        self.stack.addWidget(self.settings_page)

        root.addWidget(self.stack, 1)

        self.status = QStatusBar()
        n = len(self.solver.formulas)
        self.status.showMessage(
            f"Bereit · {n} Formeln geladen · "
            "Wähle eine Zielgrösse, um zu starten")
        self.setStatusBar(self.status)

    def _safe(self, fn):
        """Wrap a slot so any exception becomes a status-bar message
        instead of a Qt-crashing traceback. Also re-enables the
        Berechnen button if the failure happened before the worker
        started — without this the button stays "Wird berechnet …"
        forever and the user thinks the app is hung.
        """
        def wrapped(*args, **kwargs):
            try:
                return fn(*args, **kwargs)
            except Exception as e:
                tb = traceback.format_exc()
                print("[chain UI] uncaught:", tb)
                self.status.showMessage(f"Fehler: {e}")
                # Reset Berechnen button so the user can retry. Safe
                # even if it was never disabled (no-op).
                try:
                    self.input_page.compute_btn.setEnabled(True)
                    self.input_page.compute_btn.setText("Berechnen")
                except Exception:
                    pass
        return wrapped

    def _apply_theme(self, theme_id: str = DEFAULT_THEME):
        if theme_id not in THEMES:
            theme_id = DEFAULT_THEME
        self._theme_id = theme_id
        palette = THEMES[theme_id]
        QApplication.instance().setStyleSheet(build_stylesheet(theme_id))
        self.results_page.set_latex_color(palette['TEXT'])
        self.settings_page.set_active_theme(theme_id)
        self.status.showMessage(f"Thema: {palette['name']}")

    def _on_sig_changed(self, n: int):
        self._sig_digits = int(n)
        set_sig_digits(self._sig_digits)
        self.status.showMessage(
            f"Signifikante Stellen: {self._sig_digits}")

    def on_target_chosen(self, fid: str, target_var: str,
                         geometry: str = ''):
        if fid not in self.solver.formulas:
            self.status.showMessage(f"Unbekannte Formel: {fid}")
            return
        self._current_target_fid = fid
        self._current_target_var = target_var
        self._current_geometry = geometry or ''
        info = self.solver.formulas[fid]
        name = info.get('name_de', fid)

        universe = _filter_universe_by_geometry(
            self.graph, fid, self._current_geometry)
        variables = self.graph.collect_variables(
            universe, preferred_formula_id=fid)

        target_meta = variables.get(target_var)
        var_desc = target_meta.description if target_meta else ''
        var_sym = target_meta.symbol if target_meta else target_var
        title = f"{var_sym} ({var_desc}) · aus {name}" if var_desc \
            else f"{var_sym} · aus {name}"

        self.input_page.load(title, target_var, variables)
        geom_note = ''
        if geometry:
            from chain_solver.ui.search_panel import GEOMETRY_CHOICES
            label = next((l for k, l in GEOMETRY_CHOICES
                          if k == geometry), geometry)
            geom_note = f" · Aufbau: {label}"
        self.stack.setCurrentIndex(PAGE_INPUT)
        self.status.showMessage(
            f"Eingabe für „{name}“ — "
            f"{len(variables)} mögliche Variablen, "
            f"{len(universe)} verbundene Formeln{geom_note}")

    def on_compute(self, payload: dict):
        if not self._current_target_fid or not self._current_target_var:
            return
        target_var = self._current_target_var
        knowns = payload.get('knowns', {})
        # Defensive copy — passing into the worker thread; never
        # share mutable state across threads.
        universe_snapshot = _filter_universe_by_geometry(
            self.graph, self._current_target_fid, self._current_geometry)

        self.input_page.compute_btn.setEnabled(False)
        self.input_page.compute_btn.setText("Wird berechnet …")
        self.status.showMessage("Berechne …")

        # Stamp every request with a monotonic id so we can discard
        # results from earlier clicks if the user navigated away.
        self._next_request_id += 1
        self._latest_request_id = self._next_request_id

        self.solveRequested.emit(
            self._latest_request_id,
            self._current_target_fid,
            target_var,
            dict(knowns),
            universe_snapshot,
            self._current_geometry or '',
            self.solver,
        )

    def _on_solve_done(self, request_id: int, formula_id: str,
                       target_var: str, result):
        """Runs on the GUI thread when the worker emits done.

        Discards stale results: if the user navigated/picked a new
        target before this solve finished, ``request_id`` will be
        older than ``self._latest_request_id`` and we ignore it.
        """
        if request_id != self._latest_request_id:
            # User has moved on; this result is stale.
            return
        # Likewise, the formula/var context may have shifted by the
        # time we get back. Defensive guard.
        if formula_id != self._current_target_fid or \
                target_var != self._current_target_var:
            return

        self.input_page.compute_btn.setEnabled(True)
        self.input_page.compute_btn.setText("Berechnen")

        if result is None:
            self.status.showMessage(
                "Interner Solver-Fehler (siehe Konsole)")
            return
        if isinstance(result, MissingVarsError):
            reason = result.reason
            # #55: If a geometry context is active, the real cause of
            # "missing variables" is often a geometry mismatch — the
            # universe was filtered so aggressively that the target is
            # unreachable. Append a plain-language hint so the student
            # knows to check the "Aufbau" dropdown, not just the inputs.
            if self._current_geometry:
                from chain_solver.ui.search_panel import GEOMETRY_CHOICES
                geom_label = next(
                    (l for k, l in GEOMETRY_CHOICES
                     if k == self._current_geometry),
                    self._current_geometry,
                )
                reason = (
                    f"{reason}\n\nHinweis: Aufbau-Filter aktiv:\n"
                    f"  {geom_label}\n"
                    "Falls die Formel nicht zum gew. Aufbau passt, "
                    "waehle 'Automatisch erkennen' im Aufbau-Dropdown."
                )
            self.input_page.show_missing(
                result.missing, reason,
                partial_steps=result.partial_steps,
            )
            # Status-bar message reflects failure_mode (Session 3 fix)
            from chain_solver.core.step_record import FailureMode
            mode = getattr(result, 'failure_mode',
                           FailureMode.MISSING_INPUTS)
            if mode == FailureMode.SYSTEM_TOO_LARGE:
                msg = ("Formelkette zu komplex — bitte Zwischenwert "
                       "von Hand berechnen und eingeben")
            elif mode == FailureMode.INTERNAL_ERROR:
                msg = "Interner Solver-Fehler"
            else:
                msg = (f"Eingaben unvollständig — "
                       f"{len(result.missing)} Variable(n) fehlen")
            if self._current_geometry:
                msg += f" · Aufbau: {self._current_geometry}"
            self.status.showMessage(msg)
            return
        if not isinstance(result, list):
            self.status.showMessage(f"Fehler: {result}")
            return

        self.input_page.clear_missing()
        try:
            self.results_page.show_chain(target_var, result)
        except Exception as e:
            print("[chain] results.show_chain raised:",
                  traceback.format_exc())
            self.status.showMessage(f"Fehler beim Anzeigen: {e}")
            return
        self.stack.setCurrentIndex(PAGE_RESULTS)
        self.status.showMessage(
            f"Gelöst in {len(result)} Schritt(en) — "
            f"berechnet: {target_var}")

    def closeEvent(self, ev):
        # Order: shut down the worker FIRST so an in-flight solve
        # that's about to add cache entries gets persisted by the
        # final flush. Reversing the order would lose any work the
        # worker added between flush() and quit().
        try:
            if self._solve_thread and self._solve_thread.isRunning():
                self._solve_thread.quit()
                if not self._solve_thread.wait(1500):
                    # Don't freeze UI shutdown on a stuck solver run.
                    print("[chain] worker did not stop within 1.5s; "
                          "continuing shutdown")
        except Exception as e:
            print("[chain] thread shutdown warning:", e)
        try:
            from chain_solver.core._persistent_cache import flush
            flush()
        except Exception:
            pass
        super().closeEvent(ev)

    def on_back_to_search(self):
        self.stack.setCurrentIndex(PAGE_SEARCH)
        self.status.showMessage("Wähle eine neue Zielgrösse")

    def on_back_to_input(self):
        self.stack.setCurrentIndex(PAGE_INPUT)
