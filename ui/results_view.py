"""Results view — one card per ChainStep, each card showing the
formula's Lösungsweg (reusing ``src.gui.losungsweg.build_losungsweg``)
and its visualization PNG.
"""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QScrollArea,
    QPushButton, QSizePolicy,
)

from src.calculator.solver import Solver
from src.gui.losungsweg import build_losungsweg, format_eng_with_unit
from src.desktop.latex_render import render_latex

from chain_solver.core.step_record import ChainStep


class ResultsView(QWidget):
    """Shows a stack of step cards plus the final answer."""

    backRequested = pyqtSignal()
    newQueryRequested = pyqtSignal()

    def __init__(self, solver: Solver | None = None, parent=None):
        super().__init__(parent)
        self.solver = solver or Solver()
        self._latex_color = '#202030'

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)

        head = QHBoxLayout()
        self.back_btn = QPushButton("← Zur Eingabe")
        self.back_btn.setObjectName("Ghost")
        self.back_btn.clicked.connect(self.backRequested.emit)
        head.addWidget(self.back_btn)
        head.addStretch(1)
        self.new_btn = QPushButton("Neue Suche")
        self.new_btn.setObjectName("Ghost")
        self.new_btn.clicked.connect(self.newQueryRequested.emit)
        head.addWidget(self.new_btn)
        root.addLayout(head)

        self.title_lbl = QLabel("Lösung")
        self.title_lbl.setObjectName("Hero")
        root.addWidget(self.title_lbl)

        # Final result card
        self.result_card = QFrame()
        self.result_card.setObjectName("ResultCard")
        rc = QVBoxLayout(self.result_card)
        rc.setContentsMargins(18, 14, 18, 14)
        rc.setSpacing(6)
        rc_head = QLabel("ERGEBNIS")
        rc_head.setObjectName("ResultHeading")
        rc.addWidget(rc_head)
        self.result_value = QLabel("—")
        self.result_value.setObjectName("ResultValue")
        rc.addWidget(self.result_value)
        root.addWidget(self.result_card)

        # Scrollable steps area
        self.scroll = QScrollArea()
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setWidgetResizable(True)
        self._steps_container = QWidget()
        self._steps_container.setObjectName("Content")
        self._steps_layout = QVBoxLayout(self._steps_container)
        self._steps_layout.setContentsMargins(0, 0, 0, 0)
        self._steps_layout.setSpacing(14)
        self.scroll.setWidget(self._steps_container)
        self.scroll.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        root.addWidget(self.scroll, 1)

    def set_latex_color(self, hex_color: str):
        self._latex_color = hex_color

    def show_chain(self, target_var: str, steps: list[ChainStep]):
        self._clear_steps()
        if not steps:
            self.result_value.setText("Keine Schritte nötig")
            return

        # Final result
        last = steps[-1]
        last_info = self.solver.formulas.get(last.formula_id, {})
        var_meta = last_info.get('variables', {}).get(
            last.solved_var, {}) if last_info else {}
        # __system__ has no info; look up the target var's unit from any
        # formula that declares it.
        if last.formula_id == '__system__':
            for info in self.solver.formulas.values():
                vm = info.get('variables', {}).get(last.solved_var)
                if vm:
                    var_meta = vm
                    break
        sym = var_meta.get('symbol', last.solved_var)
        unit = var_meta.get('unit', '')
        self.result_value.setText(
            f"{sym} = {format_eng_with_unit(last.value, unit)}")

        for i, step in enumerate(steps, start=1):
            self._steps_layout.addWidget(self._build_step_card(i, step))
        self._steps_layout.addStretch(1)

    def _build_step_card(self, n: int, step: ChainStep) -> QFrame:
        card = QFrame()
        card.setObjectName("StepCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(8)

        info = self.solver.formulas.get(step.formula_id, {})
        if step.formula_id == '__system__':
            head_txt = (f"Schritt {n} — Lösung als gekoppeltes "
                        f"Gleichungssystem ({step.solved_var})")
        else:
            name = info.get('name_de', step.formula_id)
            sym = info.get('variables', {}).get(
                step.solved_var, {}).get('symbol', step.solved_var)
            head_txt = f"Schritt {n} — {name} (gesucht: {sym})"
        head = QLabel(head_txt)
        head.setObjectName("StepHeading")
        lay.addWidget(head)

        if step.formula_id != '__system__':
            try:
                # Reuse the existing 4-step Lösungsweg renderer.
                losung_steps = build_losungsweg(
                    info, step.knowns_before,
                    {**step.knowns_before, step.solved_var: step.value},
                    step.solved_var)
            except Exception as e:
                print(f"[results] build_losungsweg failed for "
                      f"{step.formula_id}: {e}")
                losung_steps = []
            for sub in losung_steps:
                title = QLabel(sub.get('title', ''))
                title.setObjectName("stepTitle")
                lay.addWidget(title)
                tex = sub.get('latex') or ''
                pix_lbl = QLabel()
                pix_lbl.setObjectName("stepPix")
                pix_lbl.setAlignment(Qt.AlignmentFlag.AlignLeft)
                pix_lbl.setWordWrap(True)
                if tex:
                    pix = render_latex(
                        tex, fontsize=16,
                        color=self._latex_color, dpi=170)
                    if not pix.isNull():
                        pix_lbl.setPixmap(pix)
                    else:
                        pix_lbl.setText(sub.get('text', tex))
                else:
                    pix_lbl.setText(sub.get('text', ''))
                pix_lbl.setTextInteractionFlags(
                    Qt.TextInteractionFlag.TextSelectableByMouse)
                lay.addWidget(pix_lbl)

            viz = info.get('visualization_file')
            if viz:
                viz_path = Path(__file__).resolve().parent.parent.parent
                p = viz_path / viz
                if p.exists():
                    img = QLabel()
                    img.setObjectName("VizImage")
                    img.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    pix = QPixmap(str(p))
                    if not pix.isNull():
                        if pix.width() > 520:
                            pix = pix.scaledToWidth(
                                520, Qt.TransformationMode.SmoothTransformation)
                        img.setPixmap(pix)
                        lay.addWidget(img)
        else:
            # System step — just show the resulting value.
            txt = QLabel(
                f"{step.solved_var} = {step.value:g}\n\n"
                "Eingaben wurden simultan in alle relevanten "
                "Gleichungen eingesetzt und das System wurde gelöst.")
            txt.setStyleSheet("font-family: monospace; padding: 8px;")
            lay.addWidget(txt)

        return card

    def show_error(self, missing: list[str], reason: str):
        self._clear_steps()
        self.result_value.setText("Eingaben unvollständig")
        msg = QLabel(
            f"<b>Fehlende Werte:</b> {', '.join(missing) if missing else '—'}\n\n"
            f"{reason}")
        msg.setWordWrap(True)
        msg.setTextFormat(Qt.TextFormat.RichText)
        msg.setStyleSheet(
            "color:#a0540a; padding:14px; "
            "background:#fbf1dc; border:1px solid #a0540a; "
            "border-radius:6px;")
        self._steps_layout.addWidget(msg)
        self._steps_layout.addStretch(1)

    def _clear_steps(self):
        # See input_form._clear_rows — deleteLater() prevents orphan
        # accumulation across compute clicks.
        while self._steps_layout.count():
            item = self._steps_layout.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
                w.deleteLater()
