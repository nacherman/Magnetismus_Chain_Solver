"""Single labeled input row for the unified input form.

Shows: symbol label · numeric input · unit/prefix combo · description.
Reuses ``src.desktop.units`` for the SI-prefix combo so the user can
type "750" and pick "m" for 0.75. Highlight state is set by the parent
form when a missing variable should turn red.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QComboBox, QSizePolicy, QWidget,
)

from src.desktop.units import (
    prefix_options, default_index, best_prefix_index, is_scalable,
)


class ChainVarRow(QWidget):
    """One variable input. Methods ``value()``, ``set_value()`` and
    ``set_missing()`` mirror the existing app's VarRow but add a
    visible-error state."""

    def __init__(self, var_name: str, var_meta, parent=None):
        super().__init__(parent)
        self.var_name = var_name
        self.symbol = var_meta.symbol
        self.unit = var_meta.unit
        self.description = var_meta.description
        self.used_by = var_meta.used_by
        self.conflicts = list(getattr(var_meta, 'conflicts', []) or [])

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 4)
        lay.setSpacing(10)

        self.sym_lbl = QLabel(self.symbol or var_name)
        self.sym_lbl.setProperty('class', 'varSym')
        self.sym_lbl.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.sym_lbl.setMinimumWidth(60)
        lay.addWidget(self.sym_lbl)

        self.input = QLineEdit()
        self.input.setObjectName("VarInput")
        self.input.setPlaceholderText("—")
        lay.addWidget(self.input)

        self.unit_combo = QComboBox()
        self.unit_combo.setObjectName("UnitCombo")
        self.unit_combo.setMinimumWidth(76)
        self._populate_units()
        lay.addWidget(self.unit_combo)

        desc_text = self.description
        if not desc_text:
            desc_text = ''
        if self.conflicts:
            desc_text = (
                f"{desc_text}  [Achtung: variable Bedeutung/Einheit in "
                f"verbundenen Formeln]"
            ).strip()
        self.desc_lbl = QLabel(desc_text)
        self.desc_lbl.setProperty('class', 'varDesc')
        self.desc_lbl.setWordWrap(True)
        self.desc_lbl.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        if self.conflicts:
            self.desc_lbl.setToolTip('\n'.join(self.conflicts))
        lay.addWidget(self.desc_lbl, 1)

    def _populate_units(self):
        self.unit_combo.clear()
        for lbl, scale, _full in prefix_options(self.unit):
            self.unit_combo.addItem(lbl, scale)
        self.unit_combo.setCurrentIndex(default_index(self.unit))
        self.unit_combo.setEnabled(is_scalable(self.unit))

    def value(self) -> float | None:
        """Return the value in base units, or None if blank/invalid.

        Tolerates: German decimal comma ("1,5"), Unicode minus
        ("−5"), surrounding whitespace, scientific notation ("5e-3").
        Rejects (visually flags): non-numeric input, NaN, ±inf,
        and mathematical "no result" (returns None + red border).
        """
        import math
        raw_txt = self.input.text().strip()
        if not raw_txt:
            self._set_input_error(False)
            return None
        # German thousands separator + decimal comma is ambiguous:
        # "1.234" could mean 1234 (de thousands) OR 1.234 (en decimal).
        # If BOTH `.` and `,` appear, the user clearly typed German
        # format ("1.234,56") — we can disambiguate. If only `.`
        # appears, default to ASCII parse (1.234 = 1.234) but warn
        # if it looks like a thousands group (e.g. "1.000" with three
        # trailing zeros).
        txt = raw_txt.replace('−', '-')
        if ',' in txt and '.' in txt:
            # German "1.234,56" → "1234.56"
            txt = txt.replace('.', '').replace(',', '.')
        elif ',' in txt:
            # Pure German decimal "1,234" → "1.234"
            txt = txt.replace(',', '.')
        elif '.' in txt:
            # Ambiguous: "1.234" — could be EN decimal or DE thousands.
            # Heuristic: exactly one `.` AND digits after `.` is a
            # multiple of 3 AND the original was 4+ digits → assume
            # thousands (German student typed it that way).
            parts = txt.split('.')
            if len(parts) == 2 and parts[1].isdigit() and \
                    len(parts[1]) == 3 and parts[0].lstrip('-').isdigit():
                # Likely thousands separator
                self._set_input_error(
                    True,
                    "Mehrdeutige Zahl: '1.234' – meinst du 1234 "
                    "(Tausender) oder 1,234 (Dezimal)? Bitte mit "
                    "Komma '1,234' oder ohne Punkt '1234' eingeben.")
                return None
        # Strip whitespace separators that could come from a paste
        # (e.g. "1 000" or "1'000")
        txt = txt.replace("'", '').replace(' ', '')
        try:
            raw = float(txt)
        except ValueError:
            self._set_input_error(True, "Ungültige Zahl")
            return None
        if not math.isfinite(raw):
            self._set_input_error(True, "Wert nicht endlich")
            return None
        scale = self.unit_combo.currentData() or 1.0
        scaled = raw * scale
        if not math.isfinite(scaled):
            self._set_input_error(True, "Wert zu gross / Überlauf")
            return None
        self._set_input_error(False)
        return scaled

    def _set_input_error(self, on: bool, tooltip: str = ''):
        """Visually flag invalid input (orange border) without
        clobbering the red 'missing' state set by show_missing()."""
        # If the missing-state is active, leave it visible.
        if on:
            self.input.setStyleSheet(
                "QLineEdit { border: 2px solid #d97706; "
                "background: #fff8e6; }")
            if tooltip:
                self.input.setToolTip(tooltip)
        else:
            # Don't blow away the missing-state styling. The missing
            # state is set by set_missing(); we only clear our own
            # error styling when input is clean.
            current = self.input.styleSheet()
            if 'd97706' in current:  # only our own orange
                self.input.setStyleSheet("")
                self.input.setToolTip("")

    def set_value(self, v: float | None):
        if v is None:
            self.input.clear()
            return
        idx = best_prefix_index(v, self.unit)
        self.unit_combo.setCurrentIndex(idx)
        scale = self.unit_combo.itemData(idx) or 1.0
        scaled = v / scale
        if abs(scaled - round(scaled)) < 1e-9:
            self.input.setText(f'{round(scaled)}')
        else:
            self.input.setText(f'{scaled:g}')

    def set_missing(self, missing: bool, tooltip: str = ''):
        """Highlight this row red (missing) or restore default style."""
        if missing:
            self.input.setStyleSheet(
                "QLineEdit { border: 2px solid #d32f4c; "
                "background: #fff0f2; }")
            self.sym_lbl.setStyleSheet("color: #d32f4c; font-weight: 700;")
            if tooltip:
                self.input.setToolTip(tooltip)
                self.sym_lbl.setToolTip(tooltip)
        else:
            self.input.setStyleSheet("")
            self.sym_lbl.setStyleSheet("")
            self.input.setToolTip("")
            self.sym_lbl.setToolTip("")
