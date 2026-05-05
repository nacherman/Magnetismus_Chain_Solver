"""Entry point — `python main.py` (oder `python chain_solver/main.py`
falls dieser Ordner als Subprojekt von Magnetismus_Rechner liegt).

PyInstaller / multiprocessing notes (Session 3 fix)
---------------------------------------------------
Without ``multiprocessing.freeze_support()``, every subprocess spawned
by ``ProcessPoolExecutor`` (used by ``_persistent_cache.warmup_parallel``)
re-executes the bundled .exe from scratch — opening a new GUI window
each time. Result: exponential window-opening fork bomb. Calling
``freeze_support()`` MUST happen as the very first thing in the
``__main__`` block (before any imports that might trigger multiprocessing
state setup) so PyInstaller's bootloader can detect a child-process
invocation and exit cleanly instead of running ``main()`` again.

``setup_logging()`` likewise must NOT be at module import time — it
would re-run in every subprocess, generating the noisy
"logging initialized" spam seen in the v1 build's log file.

Standalone-Layout (Session 4)
-----------------------------
Dieser Ordner kann jetzt entweder als Subprojekt von
``Magnetismus_Rechner/`` ODER als eigenständiger Schwesterordner
neben ``Magnetismus_Rechner/`` liegen. ``paths.py`` (lokal) liefert
die Icon- und User-Data-Pfade. Für die fachlichen Imports
(``src.calculator.*``, ``src.gui.*``, ``src.desktop.*``) wird der
benachbarte ``Magnetismus_Rechner``-Ordner zur Laufzeit auf
``sys.path`` gelegt — die Schwester-App bleibt damit Quelle der
Solver-/Formel-Engine, dieser Ordner ist nur das Chain-Layer drüber.
"""
from __future__ import annotations

import multiprocessing
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# sys.path-Bootstrap
# ---------------------------------------------------------------------------
# Wir wollen sowohl ``chain_solver.*`` (dieses Paket) als auch
# ``src.*`` (Magnetismus_Rechner) importieren können. Beide Layouts
# unterstützen:
#
#   Layout A — als Subprojekt:
#       Magnetismus_Rechner/
#       ├── src/
#       └── chain_solver/   ← HIER
#           └── main.py
#
#   Layout B — als Schwesterordner:
#       Rechner_Git/
#       ├── Magnetismus_Rechner/
#       │   └── src/
#       └── Magnetismus_Chain_Solver/   ← HIER
#           └── main.py
#
# In Layout A ist ``parent`` schon das Magnetismus_Rechner-Root und
# enthält ``src/``. In Layout B liegt der Schwesterordner unter
# ``parent / 'Magnetismus_Rechner'``.
HERE = Path(__file__).resolve().parent
PARENT = HERE.parent

# Damit ``chain_solver.*``-Imports resolven (Layout A) bzw. dass das
# Verzeichnis selbst auf dem Pfad ist, falls jemand `python main.py`
# direkt aufruft.
for candidate in (PARENT, HERE):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

# Magnetismus_Rechner-Schwesterordner (Layout B) — falls vorhanden,
# auf den Pfad legen, damit ``from src.calculator.solver import …``
# weiter funktioniert.
_SIBLING = PARENT / 'Magnetismus_Rechner'
if _SIBLING.exists() and str(_SIBLING) not in sys.path:
    sys.path.insert(0, str(_SIBLING))

# Alias-Bootstrap (Layout B):
# Der Standalone-Ordner heisst auf dem Dateisystem
# ``Magnetismus_Chain_Solver`` — alle internen Imports verwenden aber
# das logische Paket ``chain_solver``. Wir registrieren den aktuellen
# Ordner einmalig als ``chain_solver`` in ``sys.modules``, damit
# ``from chain_solver.core.X import Y`` aus jeder Untermodul-Ebene
# funktioniert (Layout A bekommt diesen Eintrag automatisch via
# Verzeichnisname und ueberschreibt nichts).
if 'chain_solver' not in sys.modules and HERE.name != 'chain_solver':
    import importlib.util as _ilu  # noqa: E402
    _spec = _ilu.spec_from_file_location(
        'chain_solver',
        HERE / '__init__.py',
        submodule_search_locations=[str(HERE)],
    )
    if _spec and _spec.loader:
        _mod = _ilu.module_from_spec(_spec)
        sys.modules['chain_solver'] = _mod
        _spec.loader.exec_module(_mod)

from PyQt6.QtCore import Qt  # noqa: E402
from PyQt6.QtGui import QFont, QIcon  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from chain_solver.core._logging_setup import setup_logging  # noqa: E402
from chain_solver.ui.main_window import ChainSolverWindow  # noqa: E402
from chain_solver.paths import ICON_PATH, ICON_PNG_PATH  # noqa: E402


def main():
    setup_logging()

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("Magnetismus Chain Solver")
    app.setApplicationDisplayName("Magnetismus Chain Solver")
    # Use a path-safe organization name (no spaces / ampersands) —
    # Qt uses this string for QSettings paths, e.g. on Windows this
    # becomes HKCU\Software\<OrgName>\... where spaces and special
    # characters can cause subtle issues with some installer tools.
    app.setOrganizationName("MagnetismusChainSolver")
    app.setStyle("Fusion")

    icon = QIcon()
    if ICON_PATH.exists():
        icon.addFile(str(ICON_PATH))
    if ICON_PNG_PATH.exists():
        icon.addFile(str(ICON_PNG_PATH))
    if not icon.isNull():
        app.setWindowIcon(icon)

    app.setFont(QFont("Inter", 10))

    win = ChainSolverWindow()
    if not icon.isNull():
        win.setWindowIcon(icon)
    win.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    # CRITICAL: must be the FIRST call inside __main__ for PyInstaller
    # bundles. Without it, every ProcessPoolExecutor worker re-runs the
    # entire main() function (and re-opens the GUI). See module docstring.
    multiprocessing.freeze_support()
    main()
