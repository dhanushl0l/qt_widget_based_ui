"""
engine_temp_widget.py
Marine-style engine thermal monitor.

Displays coolant temp, oil temp, and intake air temp as
horizontal bar gauges with zone colouring (cold / normal / hot).
"""

import loadded
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter
from PySide6.QtWidgets import QSizePolicy, QVBoxLayout, QWidget

from dashboard import DashboardWidget
from theme import current_theme


# ─────────────────────────────────────────────────────────────────────────────
#  _TempBar  — one horizontal temperature gauge
# ─────────────────────────────────────────────────────────────────────────────

class _TempBar(QWidget):
    """
    Horizontal bar gauge for a single temperature channel.

    Zones (all configurable):
      cold  < NORM_LO  — blue
      norm  NORM_LO … WARN_HI  — green
      warn  WARN_HI … MAX      — amber
      hot   > MAX              — red (clamped to MAX visually)
    """

    BAR_H = 14   # px — height of the filled bar

    def __init__(self, label: str,
                 unit: str   = "°C",
                 min_v: float = 0.0,
                 max_v: float = 130.0,
                 norm_lo: float = 70.0,
                 warn_hi: float = 105.0) -> None:
        super().__init__()
        self._label   = label
        self._unit    = unit
        self._min     = min_v
        self._max     = max_v
        self._norm_lo = norm_lo
        self._warn_hi = warn_hi
        self._value   = min_v
        self.setFixedHeight(44)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def setValue(self, v: float) -> None:
        self._value = max(self._min, min(float(v), self._max))
        self.update()

    def paintEvent(self, _) -> None:
        th    = current_theme()
        p     = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        w, h  = self.width(), self.height()
        pad_l = 8
        pad_r = 8
        bar_w = w - pad_l - pad_r
        bar_y = h - self.BAR_H - 4

        ratio = (self._value - self._min) / max(self._max - self._min, 1.0)

        # zone colour
        if self._value < self._norm_lo:
            bar_c = QColor("#3B8BD4")          # cold — blue
        elif self._value < self._warn_hi:
            bar_c = QColor(th["ok"])           # normal — green
        elif self._value < self._max:
            bar_c = QColor(th["warn"])         # warm — amber
        else:
            bar_c = QColor("#e03228")          # hot — red

        # track
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(th["bg_cell"]))
        p.drawRoundedRect(QRectF(pad_l, bar_y, bar_w, self.BAR_H), 3, 3)

        # fill
        fill_w = max(6.0, bar_w * ratio)
        p.setBrush(bar_c)
        p.drawRoundedRect(QRectF(pad_l, bar_y, fill_w, self.BAR_H), 3, 3)

        # norm_lo marker
        nx = pad_l + bar_w * (self._norm_lo - self._min) / max(self._max - self._min, 1.0)
        p.setBrush(QColor(th["border_mid"]))
        p.drawRect(QRectF(nx - 0.5, bar_y - 2, 1, self.BAR_H + 4))

        # warn_hi marker
        wx = pad_l + bar_w * (self._warn_hi - self._min) / max(self._max - self._min, 1.0)
        p.setBrush(QColor(th["warn"]))
        p.drawRect(QRectF(wx - 0.5, bar_y - 2, 1, self.BAR_H + 4))

        # label (top-left)
        p.setFont(QFont("Courier New", 9, QFont.Bold))
        p.setPen(QColor(th["text_mid"]))
        p.drawText(QRectF(pad_l, 2, bar_w * 0.6, bar_y - 4),
                   Qt.AlignLeft | Qt.AlignVCenter, self._label)

        # value + unit (top-right)
        val_str = f"{self._value:.1f} {self._unit}"
        p.setFont(QFont("Courier New", 11, QFont.Bold))
        p.setPen(bar_c)
        p.drawText(QRectF(pad_l, 2, bar_w, bar_y - 4),
                   Qt.AlignRight | Qt.AlignVCenter, val_str)


# ─────────────────────────────────────────────────────────────────────────────
#  EngineTempWidget
# ─────────────────────────────────────────────────────────────────────────────

class EngineTempWidget(DashboardWidget):
    WIDGET_TYPE   = "Engine Temp"
    DEFAULT_SIZE  = "2x2"
    ALLOWED_SIZES = ["1x2", "2x1", "2x2", "3x2"]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("ENGINE TEMPS", parent)

    def _setup_content(self, parent: QWidget) -> None:
        l = QVBoxLayout(parent)
        l.setContentsMargins(6, 4, 6, 6)
        l.setSpacing(6)

        st = loadded._state
        def _f(section, key, default):
            return float(st.get(section, key, default=default)) if st else default

        self._coolant = _TempBar(
            "COOLANT", "°C",
            min_v=0, max_v=130,
            norm_lo=_f("engine", "coolant_norm_lo", 75.0),
            warn_hi=_f("engine", "coolant_warn_hi", 105.0),
        )
        self._oil = _TempBar(
            "OIL", "°C",
            min_v=0, max_v=150,
            norm_lo=_f("engine", "oil_norm_lo", 80.0),
            warn_hi=_f("engine", "oil_warn_hi", 125.0),
        )
        self._intake = _TempBar(
            "INTAKE AIR", "°C",
            min_v=-20, max_v=80,
            norm_lo=_f("engine", "intake_norm_lo", 10.0),
            warn_hi=_f("engine", "intake_warn_hi", 55.0),
        )

        l.addWidget(self._coolant)
        l.addWidget(self._oil)
        l.addWidget(self._intake)
        l.addStretch()

    def onData(self, data: dict) -> None:
        if (v := data.get("coolant_temp")) is not None:
            self._coolant.setValue(v)
        if (v := data.get("oil_temp")) is not None:
            self._oil.setValue(v)
        if (v := data.get("intake_temp")) is not None:
            self._intake.setValue(v)