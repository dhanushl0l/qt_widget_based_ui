"""
tacho_widget.py
Marine-style tachometer + gear indicator.

• Same structure and flow as the original.
• The dial is replaced with a GIF player (assets/demo.gif).
• RPM / gear data is still received via onData but not rendered
  (GIF plays autonomously).
"""

import math
from pathlib import Path

import loadded
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QMovie, QPainter, QPen
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from dashboard import DashboardWidget
from theme import current_theme


# ─────────────────────────────────────────────────────────────────────────────
#  _GifPlayer  — replaces _TachoDial
# ─────────────────────────────────────────────────────────────────────────────

_GIF_PATH = Path(__file__).parent.parent / "assets" / "cat.gif"


class _GifPlayer(QLabel):
    def __init__(self,
                 max_rpm:   float = 8000.0,
                 warn_rpm:  float = 6500.0,
                 shift_rpm: float = 7500.0,
                 smoothing: float = 0.20) -> None:
        super().__init__()

        # Keep the same constructor signature as _TachoDial so the
        # wrapper below doesn't need to change at all
        self.MAX_RPM   = max_rpm
        self.WARN_RPM  = warn_rpm
        self.SHIFT_RPM = shift_rpm
        self._rpm      = 0.0
        self._disp_rpm = 0.0
        self._gear     = 0
        self._smoothing = smoothing

        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(40, 40)

        self._movie = QMovie(str(_GIF_PATH))
        if self._movie.isValid():
            self.setMovie(self._movie)
            self._movie.start()
        else:
            self.setText("demo.gif\nnot found")

        # Smoothing timer kept for API compatibility
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

    # ── public API — same as _TachoDial ──────────────────────────────────────

    def setData(self, rpm: float, gear: int) -> None:
        self._rpm  = max(0.0, min(float(rpm), self.MAX_RPM))
        self._gear = gear

    def _tick(self) -> None:
        diff = self._rpm - self._disp_rpm
        if abs(diff) > 5:
            self._disp_rpm += diff * self._smoothing

    # ── Qt events ─────────────────────────────────────────────────────────────

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        if self._movie.isValid():
            self._movie.setScaledSize(self.size())

    def closeEvent(self, e) -> None:
        self._timer.stop()
        self._movie.stop()
        super().closeEvent(e)


# ─────────────────────────────────────────────────────────────────────────────
#  TyreWidgetNew  — unchanged wrapper
# ─────────────────────────────────────────────────────────────────────────────

class CatGif(DashboardWidget):
    WIDGET_TYPE   = "CatGif"
    DEFAULT_SIZE  = "2x2"
    ALLOWED_SIZES = ["1x1", "1x2", "2x2", "3x2"]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("RPM", parent)

    def _setup_content(self, parent: QWidget) -> None:
        l = QVBoxLayout(parent)
        l.setContentsMargins(4, 4, 4, 8)

        st = loadded._state
        def _f(key, default):
            return float(st.get("engine", key, default=default)) if st else default

        self._dial = _GifPlayer(
            max_rpm   = _f("max_rpm",        8000.0),
            warn_rpm  = _f("warn_rpm",        6500.0),
            shift_rpm = _f("shift_rpm",       7500.0),
            smoothing = _f("smoothing_factor", 0.20),
        )
        l.addWidget(self._dial)

    def onData(self, data: dict) -> None:
        self._dial.setData(
            rpm  = data.get("rpm",  0),
            gear = int(data.get("gear", 0)),
        )