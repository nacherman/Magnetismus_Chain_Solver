"""Optional logging setup for the chain solver.

Why this exists
---------------
In a packaged PyInstaller .exe, ``stdout`` and ``stderr`` go to a
black hole — ``print()`` from the solver core is invisible to the
user (and to us when they report a bug). Most of the solver's
existing diagnostic output is via ``print()``, which is fine in
dev mode but useless in production.

This module sets up a rotating file handler that mirrors INFO+
messages from any logger named ``chain_solver.*`` to a log file in
``USER_DATA_ROOT/logs/chain_solver.log`` (typically
``~/.magnetismus_rechner/logs/chain_solver.log`` on Windows).

Usage
-----
Called once from ``chain_solver/main.py`` at startup. New code can
use ``logging.getLogger(__name__)`` and the messages will be both
visible in dev (if the user runs from a terminal) AND captured in
the log file. Existing ``print()`` calls are unaffected — this is
strictly additive.

It is safe to call ``setup_logging()`` multiple times; the second
call is a no-op (handlers are not duplicated).
"""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from chain_solver.paths import USER_DATA_ROOT


_INSTALLED = False


def setup_logging(level: int = logging.INFO) -> None:
    """Install a file handler on the ``chain_solver`` root logger.

    Idempotent. The first call wires up the handler; subsequent
    calls return immediately.
    """
    global _INSTALLED
    if _INSTALLED:
        return

    log_dir = USER_DATA_ROOT / 'logs'
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / 'chain_solver.log'

    logger = logging.getLogger('chain_solver')
    logger.setLevel(level)

    # Rotating: keep the last 3 × 256 KB of logs.
    handler = RotatingFileHandler(
        log_path, maxBytes=256 * 1024, backupCount=3,
        encoding='utf-8',
    )
    handler.setFormatter(logging.Formatter(
        fmt='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
    ))
    logger.addHandler(handler)
    # Don't propagate to root — keep messages from leaking into Qt's
    # default handler which may print to the (invisible) stderr.
    logger.propagate = False

    _INSTALLED = True
    logger.info("chain_solver logging initialized at %s", log_path)
