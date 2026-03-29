"""
tacho_widget.py
Marine-style tachometer + gear indicator.

• Same arc/dial geometry as SpeedoDial for visual consistency.
• RPM arc — green / amber / red zone with configurable limits.
• Large centre gear numeral.
• Shift light: top-arc segment glows when RPM > shift_rpm.
"""

import math

import loadded
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QVBoxLayout, QWidget

from dashboard import DashboardWidget
from theme import current_theme


# ─────────────────────────────────────────────────────────────────────────────
#  _TachoDial
# ─────────────────────────────────────────────────────────────────────────────

class _TachoDial(QWidget):
    ARC_S  = 225
    ARC_SW = -270

    def __init__(self,
                 max_rpm:   float = 8000.0,
                 warn_rpm:  float = 6500.0,
                 shift_rpm: float = 7500.0,
                 smoothing: float = 0.20) -> None:
        super().__init__()
        self.MAX_RPM   = max_rpm
        self.WARN_RPM  = warn_rpm
        self.SHIFT_RPM = shift_rpm
        self._rpm      = 0.0
        self._disp_rpm = 0.0
        self._gear     = 0          # 0 = neutral
        self._smoothing = smoothing
        self.setMinimumSize(40, 40)

        from PySide6.QtCore import QTimer
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

    def setData(self, rpm: float, gear: int) -> None:
        self._rpm  = max(0.0, min(float(rpm), self.MAX_RPM))
        self._gear = gear
        self.update()

    def _tick(self) -> None:
        diff = self._rpm - self._disp_rpm
        if abs(diff) > 5:
            self._disp_rpm += diff * self._smoothing
            self.update()

    def closeEvent(self, e) -> None:
        self._timer.stop()
        super().closeEvent(e)

    def paintEvent(self, _) -> None:
        th    = current_theme()
        p     = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        w, h  = self.width(), self.height()
        cx    = w / 2
        cy    = h / 2 - h * 0.04
        R     = min(w, h) / 2 - max(8, int(min(w, h) * 0.08))
        if R < 20:
            return

        ratio      = min(self._disp_rpm / self.MAX_RPM, 1.0)
        warn_ratio = self.WARN_RPM  / self.MAX_RPM
        shft_ratio = self.SHIFT_RPM / self.MAX_RPM
        stroke     = max(5, int(R * 0.11))
        rect       = QRectF(cx - R, cy - R, R * 2, R * 2)

        # ── bezel ─────────────────────────────────────────────────────────────
        bpen = QPen(QColor(th["border_mid"]), 1.5)
        bpen.setCosmetic(True)
        p.setPen(bpen)
        p.setBrush(Qt.NoBrush)
        br = R + 6
        p.drawEllipse(QRectF(cx - br, cy - br, br * 2, br * 2))

        # ── shift-light arc (full track, dim) ─────────────────────────────────
        p.setPen(QPen(QColor(th["border_mid"]), stroke, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(rect, self.ARC_S * 16, self.ARC_SW * 16)

        # ── value arc: green → amber → red ────────────────────────────────────
        if ratio < warn_ratio:
            arc_c = QColor(th["ok"])
        elif ratio < shft_ratio:
            arc_c = QColor(th["warn"])
        else:
            arc_c = QColor("#e03228")

        p.setPen(QPen(arc_c, stroke, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(rect, self.ARC_S * 16, int(self.ARC_SW * 16 * ratio))

        # ── shift light flash (bright outer ring segment near top) ────────────
        if self._disp_rpm >= self.SHIFT_RPM:
            p.setPen(QPen(QColor("#ff2200"), max(3, stroke // 2),
                          Qt.SolidLine, Qt.RoundCap))
            shift_start = self.ARC_S + int(self.ARC_SW * shft_ratio)
            shift_span  = int(self.ARC_SW * (1.0 - shft_ratio))
            sr = R + stroke // 2 + 2
            sr_rect = QRectF(cx - sr, cy - sr, sr * 2, sr * 2)
            p.drawArc(sr_rect, shift_start * 16, shift_span * 16)

        # ── tick marks ────────────────────────────────────────────────────────
        ticks = 9  # every 1000 rpm for 8000 max
        p.setPen(QPen(QColor(th["text_dim"]), 1.2))
        for i in range(ticks):
            a    = math.radians(self.ARC_S + self.ARC_SW * i / (ticks - 1))
            cos_ = math.cos(a); sin_ = math.sin(a)
            p.drawLine(
                QPointF(cx + (R - 7) * cos_, cy - (R - 7) * sin_),
                QPointF(cx + (R - 1) * cos_, cy - (R - 1) * sin_),
            )

        # ── warn threshold mark ───────────────────────────────────────────────
        wa    = math.radians(self.ARC_S + self.ARC_SW * warn_ratio)
        cos_w = math.cos(wa); sin_w = math.sin(wa)
        p.setPen(QPen(QColor(th["warn"]), 2.0, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(
            QPointF(cx + (R - stroke - 2) * cos_w, cy - (R - stroke - 2) * sin_w),
            QPointF(cx + (R + 5)          * cos_w, cy - (R + 5)          * sin_w),
        )

        # ── needle ────────────────────────────────────────────────────────────
        na  = math.radians(self.ARC_S + self.ARC_SW * ratio)
        tip = R - 18
        p.setPen(QPen(arc_c, 2.2, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(cx, cy),
                   QPointF(cx + tip * math.cos(na), cy - tip * math.sin(na)))

        for r2, col in [(9, th["bg_widget"]), (4, th.get("needle", th["ok"]))]:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(col))
            p.drawEllipse(QPointF(cx, cy), r2, r2)

        # ── gear numeral (large, centre) ──────────────────────────────────────
        gear_str = "N" if self._gear == 0 else str(self._gear)
        fs_g = max(10, int(R * 0.38))
        font_g = QFont("Courier New", fs_g, QFont.Bold)
        while fs_g > 10 and QFontMetricsF(font_g).horizontalAdvance(gear_str) > R * 0.55:
            fs_g -= 1
            font_g = QFont("Courier New", fs_g, QFont.Bold)
        p.setFont(font_g)
        p.setPen(QColor(th["text_bright"]))
        p.drawText(QRectF(cx - R * 0.4, cy - R * 0.3, R * 0.8, R * 0.55),
                   Qt.AlignCenter, gear_str)

        # ── rpm readout ───────────────────────────────────────────────────────
        box_w = R * 0.85
        box_h = R * 0.26
        box_y = cy + R * 0.28
        rpm_str = f"{int(self._disp_rpm):,}".replace(",", " ")

        fs_v = max(8, int(R * 0.26))
        font_v = QFont("Courier New", fs_v, QFont.Bold)
        while fs_v > 8 and QFontMetricsF(font_v).horizontalAdvance(rpm_str) > box_w - 16:
            fs_v -= 1
            font_v = QFont("Courier New", fs_v, QFont.Bold)

        p.setPen(Qt.NoPen)
        p.setBrush(QColor(th["bg_cell"]))
        p.drawRoundedRect(QRectF(cx - box_w / 2, box_y, box_w, box_h + 4), 4, 4)

        p.setFont(font_v)
        p.setPen(QColor(th["text_bright"]))
        p.drawText(QRectF(cx - box_w / 2, box_y, box_w, box_h + 4),
                   Qt.AlignCenter, rpm_str)

        fs_u = max(7, int(R * 0.11))
        p.setFont(QFont("Courier New", fs_u))
        p.setPen(QColor(th["text_mid"]))
        p.drawText(
            QRectF(cx - box_w / 2, box_y + box_h + 6, box_w, fs_u + 6),
            Qt.AlignCenter, "RPM",
        )

        fs_lbl = max(6, int(R * 0.09))
        p.setFont(QFont("Courier New", fs_lbl))
        p.setPen(QColor(th["text_dim"]))
        p.drawText(
            QRectF(cx - box_w / 2, box_y + box_h + 6 + fs_u + 8, box_w, fs_lbl + 4),
            Qt.AlignCenter, "TACHO",
        )


# ─────────────────────────────────────────────────────────────────────────────
#  TachoWidget
# ─────────────────────────────────────────────────────────────────────────────

class TyreWidgetNew(DashboardWidget):
    WIDGET_TYPE   = "Tacho"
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

        self._dial = _TachoDial(
            max_rpm   = _f("max_rpm",   8000.0),
            warn_rpm  = _f("warn_rpm",  6500.0),
            shift_rpm = _f("shift_rpm", 7500.0),
            smoothing = _f("smoothing_factor", 0.20),
        )
        l.addWidget(self._dial)

    def onData(self, data: dict) -> None:
        self._dial.setData(
            rpm  = data.get("rpm",  0),
            gear = int(data.get("gear", 0)),
        )