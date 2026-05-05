"""Background QObject that runs the chain solver off the GUI thread.

Without this, every Berechnen click freezes the main window for as
long as the solve takes (up to many seconds on cold caches). The
audit identified this as the #1 perceived "crash" — Qt marks the
window as Not Responding and the user thinks the app died.

Usage: emit ``compute(payload)`` to enqueue work; receive ``done``
on the main thread with the result.
"""
from __future__ import annotations

import sys
import traceback

from PyQt6.QtCore import QObject, QThread, pyqtSignal, pyqtSlot

from chain_solver.core.chain_solver import solve_chain
from chain_solver.core.step_record import MissingVarsError


class SolveWorker(QObject):
    """Lives on a worker QThread. Receives ``compute`` (formula_id,
    target_var, knowns, universe, solver) and emits ``done(result_or_error)``.
    """

    done = pyqtSignal(int, str, str, object)
    # request_id, formula_id, target_var, result_or_error

    @pyqtSlot(int, str, str, dict, object, str, object)
    def run(self, request_id: int, formula_id: str, target_var: str,
            knowns: dict, universe: object, geometry: str,
            solver) -> None:
        # Defensive copies — universe/knowns may be mutated on the
        # main thread while we're iterating here.
        try:
            knowns = dict(knowns)
        except Exception:
            pass
        try:
            universe = set(universe)
        except Exception:
            pass
        result = None
        try:
            result = solve_chain(
                formula_id, target_var, knowns,
                universe, solver, verbose=False,
                geometry=geometry or None,
            )
        except Exception as e:
            tb = traceback.format_exc()
            print("[solve_worker] uncaught:", tb, file=sys.stderr)
            try:
                result = MissingVarsError(
                    target_var=target_var,
                    reason=f"Interner Solver-Fehler: {e}",
                )
            except Exception:
                result = None
        # #52: Guard against emitting into a torn-down receiver.
        # isRunning() alone is insufficient — it's True even while the
        # thread is processing quit(). isInterruptionRequested() is set by
        # Qt when quit() is called on the thread, before wait() completes,
        # so checking both gives reliable protection during shutdown.
        try:
            t = self.thread()
            if t is not None and t.isRunning() \
                    and not t.isInterruptionRequested():
                self.done.emit(request_id, formula_id, target_var, result)
        except Exception:
            pass


def make_worker_thread(parent=None) -> tuple[QThread, SolveWorker]:
    """Create and start a QThread with a ``SolveWorker`` living on it.
    Caller is responsible for calling ``thread.quit()`` at shutdown.
    """
    thread = QThread(parent)
    worker = SolveWorker()
    worker.moveToThread(thread)
    thread.start()
    return thread, worker
