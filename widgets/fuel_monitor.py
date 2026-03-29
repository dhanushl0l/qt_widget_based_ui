"""
fuel_monitor.py
Marine-style fuel & energy consumption monitor.

Displays:
  • Visual fuel tank gauge (vertical fill, needle, % readout)
  • Live burn rate (L/100km)  — colour-coded ECO / NORMAL / HEAVY zones
  • Estimated range remaining
  • Rolling 60-sample consumption sparkbar (colour bands by intensity)

Data keys consumed (all optional / gracefully absent):
  fuel_pct        0–100  — fuel level percentage  (default: simulated)
  fuel_liters     float  — absolute litres remaining
  fuel_capacity   float  — tank size in litres      (default: 50.0)
  burn_rate       float  — L/100km instantaneous    (default: derived)
  est_range_km    float  — estimated range in km    (default: derived)

If the telemetry stream does NOT supply fuel keys, the widget simulates
a steadily-depleting tank driven by the incoming `speed` value — so it
looks alive even on the stock simulated data feed.
"""

from __future__ import annotations

import math
from collections import deque

from PySide6.QtCore import QRectF, QTimer, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QVBoxLayout, QWidget

from dashboard import DashboardWidget
from theme import current_theme


# ─────────────────────────────────────────────────────────────────────────────
#  Constants
# ─────────────────────────────────────────────────────────────────────────────

_BURN_HISTORY   = 60        # samples kept for the sparkbar
_ECO_MAX        = 7.0       # L/100km — green zone ceiling
_WARN_MAX       = 12.0      # L/100km — amber zone ceiling (above = red)
_LOW_FUEL_PCT   = 15.0      # % below which the needle glows red
_TANK_DEFAULT   = 50.0      # litres — fallback capacity


# ─────────────────────────────────────────────────────────────────────────────
#  _FuelTank  — the vertical gauge
# ─────────────────────────────────────────────────────────────────────────────

class _FuelTank(QWidget):
    """
    Vertical tank with:
      • filled level band (green → amber → red as level drops)
      • needle on the right edge pointing to the current level
      • large % readout inside
      • F / ¾ / ½ / ¼ / E tick labels
    """

    def __init__(self) -> None:
        super().__init__()
        self._pct      = 100.0
        self._smoothed = 100.0
        self.setMinimumSize(80, 100)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

    def setPct(self, pct: float) -> None:
        self._pct = max(0.0, min(100.0, float(pct)))

    def _tick(self) -> None:
        diff = self._pct - self._smoothed
        if abs(diff) > 0.05:
            self._smoothed += diff * 0.08
            self.update()

    def closeEvent(self, e) -> None:
        self._timer.stop()
        super().closeEvent(e)

    def paintEvent(self, _) -> None:
        th = current_theme()
        p  = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        W, H = self.width(), self.height()
        pad  = 6
        lbl_w = 26          # space for E/F tick labels on the left
        ndl_w = 14          # space for needle on the right

        tx = pad + lbl_w
        ty = pad + 8        # extra top so the F label doesn't clip
        tw = W - tx - ndl_w - pad
        th_ = H - ty - pad - 8  # extra bottom for E label

        if tw < 20 or th_ < 40:
            return

        pct = max(0.0, min(100.0, self._smoothed))
        fill_h = th_ * pct / 100.0

        # ── tank outline ─────────────────────────────────────────────────────
        tank_rect = QRectF(tx, ty, tw, th_)
        p.setPen(QPen(QColor(th["border_mid"]), 1.2))
        p.setBrush(QColor(th["bg_cell"]))
        p.drawRoundedRect(tank_rect, 8, 8)

        # ── fuel fill ─────────────────────────────────────────────────────────
        if fill_h > 2:
            fy = ty + th_ - fill_h
            # colour: green when > 25 %, amber 10-25 %, red < 10 %
            if pct > 25:
                fill_col = QColor(th.get("ok", "#00c0a0"))
            elif pct > 10:
                fill_col = QColor(th.get("warn", "#e06030"))
            else:
                fill_col = QColor("#e03228")

            fill_col.setAlpha(90)
            p.setPen(Qt.NoPen)
            p.setBrush(fill_col)
            # clip to tank interior
            p.save()
            p.setClipRect(QRectF(tx + 1, ty + 1, tw - 2, th_ - 2))
            p.drawRoundedRect(QRectF(tx, fy, tw, fill_h + 8), 8, 8)
            p.restore()

            # surface line
            fill_col.setAlpha(220)
            p.setPen(QPen(fill_col, 1.5))
            p.drawLine(
                QRectF(tx + 2, fy, tw - 4, 0).topLeft(),
                QRectF(tx + 2, fy, tw - 4, 0).topRight(),
            )

        # ── ticks & labels ───────────────────────────────────────────────────
        ticks = [("F", 100), ("¾", 75), ("½", 50), ("¼", 25), ("E", 0)]
        for lbl, lvl in ticks:
            gy = ty + th_ * (1 - lvl / 100.0)
            if lvl <= 25:
                col = QColor("#e03228")
            elif lvl >= 75:
                col = QColor(th.get("ok", "#00c0a0"))
            else:
                col = QColor(th.get("text_dim", "#6888b8"))
            p.setPen(QPen(col, 1.2))
            p.drawLine(
                QRectF(tx - 5, gy, 5, 0).topLeft(),
                QRectF(tx - 5, gy, 5, 0).topRight(),
            )
            p.setFont(QFont("Courier New", max(7, int(H * 0.04)), QFont.Bold))
            p.setPen(col)
            p.drawText(
                QRectF(pad, gy - 8, lbl_w - 4, 16),
                Qt.AlignRight | Qt.AlignVCenter,
                lbl,
            )

        # ── needle ────────────────────────────────────────────────────────────
        ny = ty + th_ * (1 - pct / 100.0)
        needle_col = QColor("#e03228") if pct < _LOW_FUEL_PCT else QColor(th.get("warn", "#e06030"))
        p.setPen(QPen(needle_col, 1.5))
        p.drawLine(
            QRectF(tx + tw, ny, 6, 0).topLeft(),
            QRectF(tx + tw, ny, 6, 0).topRight(),
        )
        # triangle tip
        p.setPen(Qt.NoPen)
        p.setBrush(needle_col)
        p.drawPolygon([
            QRectF(tx + tw + 5, ny - 4, 0, 0).topLeft(),
            QRectF(tx + tw + 5, ny + 4, 0, 0).topLeft(),
            QRectF(tx + tw + ndl_w - 2, ny,  0, 0).topLeft(),
        ])

        # ── percentage readout ────────────────────────────────────────────────
        val_str = f"{pct:.0f}%"
        fs = max(12, int(min(tw, th_) * 0.22))
        font_v = QFont("Courier New", fs, QFont.Bold)
        while fs > 10 and QFontMetricsF(font_v).horizontalAdvance(val_str) > tw - 16:
            fs -= 1
            font_v = QFont("Courier New", fs, QFont.Bold)

        if pct > 25:
            val_col = QColor(th.get("ok", "#00c0a0"))
        elif pct > 10:
            val_col = QColor(th.get("warn", "#e06030"))
        else:
            val_col = QColor("#e03228")

        p.setFont(font_v)
        p.setPen(val_col)
        p.drawText(
            QRectF(tx, ty + th_ * 0.25, tw, th_ * 0.35),
            Qt.AlignCenter, val_str,
        )

        fs_lbl = max(7, int(fs * 0.42))
        p.setFont(QFont("Courier New", fs_lbl))
        p.setPen(QColor(th.get("text_dim", "#6888b8")))
        p.drawText(
            QRectF(tx, ty + th_ * 0.25 + th_ * 0.35 + 2, tw, fs_lbl + 6),
            Qt.AlignCenter, "FUEL",
        )


# ─────────────────────────────────────────────────────────────────────────────
#  _InfoRow  — burn rate / range stat rows
# ─────────────────────────────────────────────────────────────────────────────

class _InfoRow(QWidget):
    def __init__(self, label: str, unit: str) -> None:
        super().__init__()
        self.setFixedHeight(48)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._label = label
        self._unit  = unit
        self._value: float | None = None
        self._badge: str | None   = None
        self._badge_col           = "#3B6D11"

    def setValue(self, v: float, badge: str | None = None, badge_col: str = "#3B6D11") -> None:
        self._value     = v
        self._badge     = badge
        self._badge_col = badge_col
        self.update()

    def paintEvent(self, _) -> None:
        th = current_theme()
        p  = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()

        p.setPen(Qt.NoPen)
        p.setBrush(QColor(th["bg_cell"]))
        p.drawRoundedRect(QRectF(0, 2, W, H - 4), 6, 6)

        pad = 10
        p.setFont(QFont("Courier New", 8, QFont.Bold))
        p.setPen(QColor(th["text_dim"]))
        p.drawText(QRectF(pad, 6, W, 14), Qt.AlignLeft, self._label)

        if self._value is not None:
            val_str = f"{self._value:.1f}"
            p.setFont(QFont("Courier New", 16, QFont.Bold))
            p.setPen(QColor(th["text_bright"]))
            p.drawText(QRectF(pad, 20, W * 0.55, 22), Qt.AlignLeft | Qt.AlignVCenter, val_str)

            p.setFont(QFont("Courier New", 9))
            p.setPen(QColor(th["text_mid"]))
            fm = QFontMetricsF(QFont("Courier New", 16, QFont.Bold))
            unit_x = pad + fm.horizontalAdvance(val_str) + 6
            p.drawText(QRectF(unit_x, 22, W, 18), Qt.AlignLeft | Qt.AlignVCenter, self._unit)

        if self._badge:
            bc = QColor(self._badge_col)
            bc.setAlpha(70)
            bw = 44; bh = 18
            bx = W - bw - 8; by = (H - bh) // 2
            p.setPen(Qt.NoPen)
            p.setBrush(bc)
            p.drawRoundedRect(QRectF(bx, by, bw, bh), 4, 4)
            p.setFont(QFont("Courier New", 8, QFont.Bold))
            p.setPen(QColor(self._badge_col))
            p.drawText(QRectF(bx, by, bw, bh), Qt.AlignCenter, self._badge)


# ─────────────────────────────────────────────────────────────────────────────
#  _SparkBar  — rolling consumption bar chart
# ─────────────────────────────────────────────────────────────────────────────

class _SparkBar(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._history: deque[float] = deque(maxlen=_BURN_HISTORY)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumHeight(50)

    def push(self, burn: float) -> None:
        self._history.append(max(0.0, float(burn)))
        self.update()

    def paintEvent(self, _) -> None:
        th = current_theme()
        p  = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()

        p.setPen(Qt.NoPen)
        p.setBrush(QColor(th["bg_cell"]))
        p.drawRoundedRect(QRectF(0, 0, W, H), 4, 4)

        pad_l = 6; pad_r = 6; pad_t = 14; pad_b = 4
        gw = W - pad_l - pad_r
        gh = H - pad_t - pad_b

        # label
        p.setFont(QFont("Courier New", 7))
        p.setPen(QColor(th["text_dim"]))
        p.drawText(QRectF(pad_l, 2, gw, 10), Qt.AlignLeft, "CONSUMPTION  (L/100km)")

        data = list(self._history)
        n = len(data)
        if n == 0:
            return

        hi   = max(max(data), _WARN_MAX + 2)
        bar_w = max(1.0, gw / _BURN_HISTORY - 1)
        step  = gw / _BURN_HISTORY

        for i, v in enumerate(data):
            offset = (_BURN_HISTORY - n + i)
            x  = pad_l + offset * step
            bh = max(1.0, gh * v / hi)
            y  = pad_t + gh - bh

            if v <= _ECO_MAX:
                col = QColor(th.get("ok", "#00c0a0"))
            elif v <= _WARN_MAX:
                col = QColor(th.get("warn", "#e06030"))
            else:
                col = QColor("#e03228")
            col.setAlpha(190)
            p.setPen(Qt.NoPen)
            p.setBrush(col)
            p.drawRoundedRect(QRectF(x, y, max(bar_w, 2), bh), 2, 2)

        # baseline
        p.setPen(QPen(QColor(th["border_mid"]), 0.5))
        p.drawLine(
            QRectF(pad_l, pad_t + gh, gw, 0).topLeft(),
            QRectF(pad_l, pad_t + gh, gw, 0).topRight(),
        )


# ─────────────────────────────────────────────────────────────────────────────
#  FuelMonitorWidget  — dashboard wrapper
# ─────────────────────────────────────────────────────────────────────────────

class FuelMonitorWidget(DashboardWidget):
    WIDGET_TYPE   = "Fuel Monitor"
    DEFAULT_SIZE  = "2x2"
    ALLOWED_SIZES = ["2x2", "3x2", "3x3", "4x3"]

    def __init__(self, parent=None) -> None:
        # internal simulation state (used when real fuel data is absent)
        self._sim_pct:    float = 85.0
        self._sim_t:      float = 0.0
        self._capacity:   float = _TANK_DEFAULT
        super().__init__("FUEL MONITOR", parent)

    def _setup_content(self, parent: QWidget) -> None:
        from PySide6.QtWidgets import QHBoxLayout

        root = QHBoxLayout(parent)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(8)

        # Left: fuel tank gauge
        self._tank = _FuelTank()
        root.addWidget(self._tank, 2)

        # Right: stats + sparkbar
        right_col = QWidget()
        rl = QVBoxLayout(right_col)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(6)

        self._burn_row  = _InfoRow("BURN RATE",   "L/100km")
        self._range_row = _InfoRow("EST. RANGE",  "km")
        self._spark     = _SparkBar()

        rl.addWidget(self._burn_row)
        rl.addWidget(self._range_row)
        rl.addWidget(self._spark, 1)

        root.addWidget(right_col, 3)

    # ── data ──────────────────────────────────────────────────────────────────

    def onData(self, data: dict) -> None:
        self._sim_t += 0.05

        # Fuel level ──────────────────────────────────────────────────────────
        if "fuel_pct" in data:
            pct = float(data["fuel_pct"])
        elif "fuel_liters" in data:
            cap = float(data.get("fuel_capacity", self._capacity))
            pct = float(data["fuel_liters"]) / max(1, cap) * 100.0
        else:
            # Simulate: drain slowly based on speed
            speed  = float(data.get("speed", 60))
            drain  = (speed / 160.0) * 0.008   # % per tick at full speed
            self._sim_pct = max(0.0, self._sim_pct - drain)
            pct = self._sim_pct

        self._tank.setPct(pct)

        # Burn rate ───────────────────────────────────────────────────────────
        if "burn_rate" in data:
            burn = float(data["burn_rate"])
        else:
            speed  = float(data.get("speed", 60))
            g      = float(data.get("g_force", 0.5))
            # simple model: base ~6 L/100km + speed penalty + lateral g penalty
            burn   = max(0.0, 6.0 + (speed / 80.0) * 3.5 + g * 1.8
                         + math.sin(self._sim_t * 0.3) * 0.4)

        if burn <= _ECO_MAX:
            badge, badge_col = "ECO",    "#1D9E75"
        elif burn <= _WARN_MAX:
            badge, badge_col = "NORMAL", "#BA7517"
        else:
            badge, badge_col = "HEAVY",  "#A32D2D"

        self._burn_row.setValue(burn, badge=badge, badge_col=badge_col)
        self._spark.push(burn)

        # Range ───────────────────────────────────────────────────────────────
        if "est_range_km" in data:
            km = float(data["est_range_km"])
        else:
            cap        = float(data.get("fuel_capacity", self._capacity))
            liters_rem = cap * pct / 100.0
            if burn > 0.1:
                km = (liters_rem / burn) * 100.0
            else:
                km = 9999.0
            km = min(km, 9999.0)

        self._range_row.setValue(km, badge=None)