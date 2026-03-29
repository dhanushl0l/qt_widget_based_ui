"""
tyre_widget.py
Marine-style tyre status panel.

Shows all four corners in a car-plan layout:
  FL  FR
  RL  RR

Each corner displays:
  • tyre temp  (colour-coded cold/optimal/hot)
  • tyre pressure (kPa, warn if out of range)
  • a small vertical temp bar
"""

import loadded
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QGridLayout, QSizePolicy, QVBoxLayout, QWidget

from dashboard import DashboardWidget
from theme import current_theme


# ─────────────────────────────────────────────────────────────────────────────
#  _TyreCorner  — single corner widget
# ─────────────────────────────────────────────────────────────────────────────

class _TyreCorner(QWidget):
    """
    Draws one tyre corner as a rounded rect with:
      label (FL/FR/RL/RR) top-centre
      temp  middle-large
      pressure  bottom-small
      thin colour bar on left edge (temp zone indicator)
    """

    # Temperature zones (°C)
    COLD_HI   = 70.0
    OPT_HI    = 100.0
    WARN_HI   = 115.0
    MAX_T     = 130.0
    MIN_T     = 20.0

    # Pressure limits (kPa)
    PRES_LO   = 190.0
    PRES_HI   = 240.0

    def __init__(self, corner: str) -> None:
        super().__init__()
        self._corner = corner
        self._temp   = 0.0
        self._pres   = 0.0
        self.setMinimumSize(60, 70)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def setData(self, temp: float, pres: float) -> None:
        self._temp = float(temp)
        self._pres = float(pres)
        self.update()

    def _temp_color(self, th: dict) -> QColor:
        t = self._temp
        if t < self.COLD_HI:
            return QColor("#3B8BD4")
        if t < self.OPT_HI:
            return QColor(th["ok"])
        if t < self.WARN_HI:
            return QColor(th["warn"])
        return QColor("#e03228")

    def paintEvent(self, _) -> None:
        th   = current_theme()
        p    = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        tc   = self._temp_color(th)
        pres_warn = not (self.PRES_LO <= self._pres <= self.PRES_HI)
        pc   = QColor(th["warn"]) if pres_warn else QColor(th["text_dim"])

        # ── outer box ─────────────────────────────────────────────────────────
        p.setPen(QPen(tc, 1.5))
        p.setBrush(QColor(th["bg_cell"]))
        p.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 6, 6)

        # ── temp zone bar (left edge) ─────────────────────────────────────────
        bar_h   = h - 16
        ratio   = max(0.0, min((self._temp - self.MIN_T) /
                               (self.MAX_T  - self.MIN_T), 1.0))
        fill_h  = bar_h * ratio
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(th["bg_deep"]))
        p.drawRoundedRect(QRectF(4, 8, 4, bar_h), 2, 2)
        p.setBrush(tc)
        p.drawRoundedRect(QRectF(4, 8 + bar_h - fill_h, 4, fill_h), 2, 2)

        # ── corner label ──────────────────────────────────────────────────────
        p.setFont(QFont("Courier New", 8, QFont.Bold))
        p.setPen(QColor(th["text_mid"]))
        p.drawText(QRectF(10, 2, w - 12, 14), Qt.AlignCenter, self._corner)

        # ── temperature ───────────────────────────────────────────────────────
        p.setFont(QFont("Courier New", 14, QFont.Bold))
        p.setPen(tc)
        p.drawText(QRectF(10, 14, w - 12, h * 0.45),
                   Qt.AlignCenter, f"{self._temp:.0f}°")

        # ── pressure ──────────────────────────────────────────────────────────
        p.setFont(QFont("Courier New", 9, QFont.Bold))
        p.setPen(pc)
        p.drawText(QRectF(10, h * 0.58, w - 12, h * 0.38),
                   Qt.AlignCenter, f"{self._pres:.0f} kPa")


# ─────────────────────────────────────────────────────────────────────────────
#  TyreWidget
# ─────────────────────────────────────────────────────────────────────────────

class TyreWidget(DashboardWidget):
    WIDGET_TYPE   = "Tyres"
    DEFAULT_SIZE  = "2x2"
    ALLOWED_SIZES = ["2x2", "2x1", "3x2"]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("TYRE STATUS", parent)

    def _setup_content(self, parent: QWidget) -> None:
        g = QGridLayout(parent)
        g.setContentsMargins(6, 4, 6, 6)
        g.setSpacing(6)

        self._fl = _TyreCorner("FL")
        self._fr = _TyreCorner("FR")
        self._rl = _TyreCorner("RL")
        self._rr = _TyreCorner("RR")

        g.addWidget(self._fl, 0, 0)
        g.addWidget(self._fr, 0, 1)
        g.addWidget(self._rl, 1, 0)
        g.addWidget(self._rr, 1, 1)

    def onData(self, data: dict) -> None:
        for corner, widget in (
            ("fl", self._fl), ("fr", self._fr),
            ("rl", self._rl), ("rr", self._rr),
        ):
            t = data.get(f"tyre_temp_{corner}")
            pr = data.get(f"tyre_pres_{corner}")
            if t is not None and pr is not None:
                widget.setData(t, pr)