"""Lokale Pfad-Auflösung für den standalone Chain Solver.

Hintergrund
-----------
Bisher importierte ``main.py`` und mehrere Engine-Module ihre
Konstanten aus ``src.paths`` — diese Datei lebt aber in der
Schwester-App ``Magnetismus_Rechner``. Wenn der Chain Solver als
eigenständiger Ordner ausgecheckt wird (so wie hier), fehlt das
``src``-Paket und der Import schlug mit ``ModuleNotFoundError: src``
fehl, lange bevor das GUI starten konnte.

Diese Datei ersetzt den ``src.paths``-Import durch lokale
Konstanten:

* ``ICON_PATH`` / ``ICON_PNG_PATH`` — zeigen auf die im eigenen
  ``assets/`` Ordner liegenden Icons (``make_chain_icon.py`` erzeugt
  sie). Funktioniert sowohl im Dev-Modus als auch als
  PyInstaller-EXE.
* ``USER_DATA_ROOT`` — beschreibbares Per-User-Verzeichnis für Logs
  und den Persistent-Cache. Wir nutzen denselben Pfad wie die
  Schwester-App (``~/.magnetismus_rechner``), damit ein paralleler
  Start die gleichen Caches benutzen darf.
* ``RESOURCE_ROOT`` — read-only Bundle-Wurzel; im PyInstaller-Build
  ist das ``sys._MEIPASS``, in Dev-Mode der Projekt-Ordner.
* ``FORMULAS_JSON`` — Pfad zur geteilten Formel-Datenbank. Wenn die
  lokale Kopie fehlt, wird auf
  ``../Magnetismus_Rechner/output/formulas/formulas.json`` zurück­
  gegriffen (siehe README, Abschnitt *Installation*).
"""
from __future__ import annotations

import sys
from pathlib import Path


def _is_frozen() -> bool:
    return getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS')


def resource_root() -> Path:
    """Wurzel der gebündelten read-only Daten."""
    if _is_frozen():
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    # paths.py liegt direkt im Chain-Solver-Ordner.
    return Path(__file__).resolve().parent


def user_data_root() -> Path:
    """Per-User Schreib-Verzeichnis (Cache, Logs).

    Bewusst identisch zum Schwesterprogramm — beide Apps dürfen sich
    den Cache teilen, ohne dass eines das andere sperrt.
    """
    root = Path.home() / '.magnetismus_rechner'
    root.mkdir(parents=True, exist_ok=True)
    return root


# ---------------------------------------------------------------------------
# Pre-resolved Konstanten
# ---------------------------------------------------------------------------
RESOURCE_ROOT = resource_root()
USER_DATA_ROOT = user_data_root()

# Lokale Icons — vom ``make_chain_icon.py`` Skript erzeugt.
ICON_PATH = RESOURCE_ROOT / 'assets' / 'icon.ico'
ICON_PNG_PATH = RESOURCE_ROOT / 'assets' / 'icon.png'

# Formel-Datenbank: zuerst lokal, sonst aus dem Schwester-Ordner.
_LOCAL_FORMULAS = RESOURCE_ROOT / 'output' / 'formulas' / 'formulas.json'
_SIBLING_FORMULAS = (
    RESOURCE_ROOT.parent / 'Magnetismus_Rechner'
    / 'output' / 'formulas' / 'formulas.json'
)
FORMULAS_JSON = (
    _LOCAL_FORMULAS if _LOCAL_FORMULAS.exists() else _SIBLING_FORMULAS
)

VISUALIZATIONS_DIR = RESOURCE_ROOT / 'output' / 'visualizations'
THEMED_CACHE_DIR = USER_DATA_ROOT / 'themed_visualizations'


def ensure_dirs() -> None:
    """Erzeugt beschreibbare Verzeichnisse falls noch nicht vorhanden."""
    THEMED_CACHE_DIR.mkdir(parents=True, exist_ok=True)
