"""Settings page — theme picker + significant-digits slider.

Reuses ``src.desktop.theme.THEMES`` and ``src.gui.losungsweg.set_sig_digits``
so the chain solver app shares look and rounding semantics with the
existing main app.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame,
    QSpinBox, QGridLayout, QSizePolicy,
)

from src.desktop.theme import THEMES, DEFAULT_THEME


class SettingsView(QWidget):
    """Emits ``themeChosen(theme_id)`` and ``sigDigitsChanged(n)``."""

    themeChosen = pyqtSignal(str)
    sigDigitsChanged = pyqtSignal(int)
    backRequested = pyqtSignal()

    def __init__(self, current_theme: str = DEFAULT_THEME,
                 current_sig: int = 3, parent=None):
        super().__init__(parent)
        self._theme_buttons: dict[str, QPushButton] = {}
        self._current_theme = current_theme

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(16)

        head = QHBoxLayout()
        self.back_btn = QPushButton("← Zurück")
        self.back_btn.setObjectName("Ghost")
        self.back_btn.clicked.connect(self.backRequested.emit)
        head.addWidget(self.back_btn)
        head.addStretch(1)
        root.addLayout(head)

        title = QLabel("Einstellungen")
        title.setObjectName("Hero")
        root.addWidget(title)

        # --- Theme picker ---
        theme_card = QFrame()
        theme_card.setObjectName("Card")
        tl = QVBoxLayout(theme_card)
        tl.setContentsMargins(18, 14, 18, 14)
        tl.setSpacing(10)
        tl.addWidget(self._section_label("FARBSCHEMA"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        for i, (tid, palette) in enumerate(THEMES.items()):
            btn = QPushButton(palette['name'])
            btn.setObjectName("Ghost")
            btn.setCheckable(True)
            btn.setMinimumWidth(150)
            btn.setStyleSheet(
                f"QPushButton {{ background:{palette['BG_PANEL']}; "
                f"color:{palette['TEXT']}; "
                f"border:2px solid {palette['BORDER']}; "
                f"border-radius:6px; padding:8px 12px; }}"
                f"QPushButton:checked {{ "
                f"border:2px solid {palette['ACCENT']}; "
                f"background:{palette['ACCENT_BG']}; "
                f"color:{palette['ACCENT']}; font-weight:700; }}")
            btn.clicked.connect(
                lambda _checked, t=tid: self._on_theme_clicked(t))
            self._theme_buttons[tid] = btn
            grid.addWidget(btn, i // 3, i % 3)
        tl.addLayout(grid)
        root.addWidget(theme_card)
        self._update_theme_buttons()

        # --- Significant digits ---
        sig_card = QFrame()
        sig_card.setObjectName("Card")
        sl = QVBoxLayout(sig_card)
        sl.setContentsMargins(18, 14, 18, 14)
        sl.setSpacing(10)
        sl.addWidget(self._section_label("SIGNIFIKANTE STELLEN"))
        sig_row = QHBoxLayout()
        sig_row.addWidget(QLabel("Anzahl signifikanter Stellen:"))
        self.sig_spin = QSpinBox()
        self.sig_spin.setRange(1, 8)
        self.sig_spin.setValue(current_sig)
        self.sig_spin.valueChanged.connect(self.sigDigitsChanged.emit)
        sig_row.addWidget(self.sig_spin)
        sig_row.addStretch(1)
        sl.addLayout(sig_row)
        sl.addWidget(QLabel(
            "Wirkt sich auf alle künftigen Berechnungen und auf den "
            "im Lösungsweg angezeigten Endwert aus."))
        root.addWidget(sig_card)

        root.addStretch(1)

    def _section_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setObjectName("SectionLabel")
        return lbl

    def _on_theme_clicked(self, theme_id: str):
        self._current_theme = theme_id
        self._update_theme_buttons()
        self.themeChosen.emit(theme_id)

    def _update_theme_buttons(self):
        for tid, btn in self._theme_buttons.items():
            btn.setChecked(tid == self._current_theme)

    def set_active_theme(self, theme_id: str):
        self._current_theme = theme_id
        self._update_theme_buttons()
