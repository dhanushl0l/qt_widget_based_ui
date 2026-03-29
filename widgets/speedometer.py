import math
import loadded
from PySide6.QtCore import QPointF, QRectF, QTimer, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QVBoxLayout, QWidget

from dashboard import DashboardWidget
from theme import current_theme


# ─────────────────────────────────────────────────────────────────────────────
#  Internal dial widget
# ─────────────────────────────────────────────────────────────────────────────

class _SpeedoDial(QWidget):
    """
    Marine-style speedometer dial.

    • 270° arc track with colour-coded value arc (green → amber → red).
    • Major/Minor tick marks with numerical readouts.
    • Pivot hub, monospaced readout box.
    • Text is font-measured so it never clips at any widget size.
    """

    MAX    = 160.0
    ARC_S  = 225    # arc start angle (Qt: CCW from 3-o'clock, degrees)
    ARC_SW = -270   # arc sweep (negative = clockwise)
    TICKS  = 17     # 17 ticks total = major every 20, minor every 10 (0 to 160)

    def __init__(self, smoothing: float = 0.18) -> None:
        super().__init__()
        self._speed     = 0.0
        self._disp      = 0.0
        self._smoothing = smoothing
        self.setMinimumSize(40, 40)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

    # ── public API ────────────────────────────────────────────────────────────

    def setSpeed(self, v: float) -> None:
        self._speed = max(0.0, min(float(v), self.MAX))
        self.update()

    # ── internals ─────────────────────────────────────────────────────────────

    def _tick(self) -> None:
        diff = self._speed - self._disp
        if abs(diff) > 0.08:
            self._disp += diff * self._smoothing
            self.update()

    def closeEvent(self, e) -> None:
        self._timer.stop()
        super().closeEvent(e)

    def paintEvent(self, _) -> None:
        th = current_theme()
        p  = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        w, h  = self.width(), self.height()
        cx    = w / 2
        # shift centre up slightly so readout text has room below
        cy    = h / 2 - h * 0.04
        R     = min(w, h) / 2 - max(8, int(min(w, h) * 0.08))
        if R < 20:
            return

        ratio  = min(self._disp / self.MAX, 1.0)
        stroke = max(5, int(R * 0.11))
        rect   = QRectF(cx - R, cy - R, R * 2, R * 2)

        # ── bezel ring ────────────────────────────────────────────────────────
        bpen = QPen(QColor(th["border_mid"]), 1.5)
        bpen.setCosmetic(True)
        p.setPen(bpen)
        p.setBrush(Qt.NoBrush)
        br = R + 6
        p.drawEllipse(QRectF(cx - br, cy - br, br * 2, br * 2))

        # ── background arc track ──────────────────────────────────────────────
        p.setPen(QPen(QColor(th["border_mid"]), stroke, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(rect, self.ARC_S * 16, self.ARC_SW * 16)

        # ── value arc ─────────────────────────────────────────────────────────
        if ratio < 0.45:
            arc_c = QColor(th["ok"])
        elif ratio < 0.75:
            arc_c = QColor(th["warn"])
        else:
            arc_c = QColor("#e03228")

        p.setPen(QPen(arc_c, stroke, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(rect, self.ARC_S * 16, int(self.ARC_SW * 16 * ratio))

        # ── tick marks and labels ─────────────────────────────────────────────
        # Setup font for the numbers around the dial
        tick_font_size = max(6, int(R * 0.10))
        p.setFont(QFont("Courier New", tick_font_size, QFont.Bold))

        for i in range(self.TICKS):
            a   = math.radians(self.ARC_S + self.ARC_SW * i / (self.TICKS - 1))
            cos_, sin_ = math.cos(a), math.sin(a)
            
            # Even indices (0, 2, 4...) are major ticks (0, 20, 40...)
            # Odd indices (1, 3, 5...) are minor ticks (10, 30, 50...)
            is_major = (i % 2 == 0)
            
            tick_length = 10 if is_major else 5
            tick_thick  = 2.0 if is_major else 1.0
            
            # Draw the tick line
            p.setPen(QPen(QColor(th.get("text_bright", "#FFFFFF")), tick_thick, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(
                QPointF(cx + (R - tick_length) * cos_, cy - (R - tick_length) * sin_),
                QPointF(cx + (R - 1) * cos_, cy - (R - 1) * sin_),
            )

            # Draw the number text for major ticks
            if is_major:
                val = int((i / (self.TICKS - 1)) * self.MAX)
                # Offset the text slightly inward from the tick mark
                text_r = R - tick_length - max(8, int(R * 0.12))
                tx = cx + text_r * cos_
                ty = cy - text_r * sin_
                
                p.setPen(QColor(th.get("text_dim", "#AAAAAA")))
                
                # Create a small bounding box centered on tx, ty to draw the text perfectly centered
                box_size = tick_font_size * 3
                text_rect = QRectF(tx - box_size/2, ty - box_size/2, box_size, box_size)
                p.drawText(text_rect, Qt.AlignCenter, str(val))

        # ── needle ────────────────────────────────────────────────────────────
        na  = math.radians(self.ARC_S + self.ARC_SW * ratio)
        tip = R - 18
        p.setPen(QPen(arc_c, 2.2, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(cx, cy),
                   QPointF(cx + tip * math.cos(na), cy - tip * math.sin(na)))

        # pivot hub
        for r2, col in [(9, th["bg_widget"]), (4, th.get("needle", th["ok"]))]:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(col))
            p.drawEllipse(QPointF(cx, cy), r2, r2)

        # ── readout ───────────────────────────────────────────────────────────
        self._draw_readout(p, cx, cy, R, f"{self._disp:.0f}", "KM/H", "SPEED", th)

    @staticmethod
    def _draw_readout(p: QPainter, cx: float, cy: float, R: float,
                      value: str, unit: str, label: str, th: dict) -> None:
        """
        Three-line readout that scales with R and never overflows:
          large value  →  small unit  →  tiny instrument label
        """
        box_w = R * 0.85
        box_h = R * 0.28
        box_y = cy + R * 0.28

        # shrink value font until it fits
        fs = max(8, int(R * 0.30))
        font_v = QFont("Courier New", fs, QFont.Bold)
        while fs > 8 and QFontMetricsF(font_v).horizontalAdvance(value) > box_w - 16:
            fs -= 1
            font_v = QFont("Courier New", fs, QFont.Bold)

        # value box background
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(th["bg_cell"]))
        p.drawRoundedRect(QRectF(cx - box_w / 2, box_y, box_w, box_h + 4), 4, 4)

        # value
        p.setFont(font_v)
        p.setPen(QColor(th["text_bright"]))
        p.drawText(QRectF(cx - box_w / 2, box_y, box_w, box_h + 4),
                   Qt.AlignCenter, value)

        # unit
        fs_u = max(7, int(R * 0.12))
        p.setFont(QFont("Courier New", fs_u))
        p.setPen(QColor(th["text_mid"]))
        p.drawText(QRectF(cx - box_w / 2, box_y + box_h + 6, box_w, fs_u + 6),
                   Qt.AlignCenter, unit)

        # instrument label
        fs_lbl = max(6, int(R * 0.09))
        p.setFont(QFont("Courier New", fs_lbl))
        p.setPen(QColor(th["text_dim"]))
        p.drawText(
            QRectF(cx - box_w / 2, box_y + box_h + 6 + fs_u + 8, box_w, fs_lbl + 4),
            Qt.AlignCenter, label,
        )


# ─────────────────────────────────────────────────────────────────────────────
#  Dashboard widget wrapper
# ─────────────────────────────────────────────────────────────────────────────

class SpeedometerWidget(DashboardWidget):
    WIDGET_TYPE   = "Speedometer"
    DEFAULT_SIZE  = "2x2"
    ALLOWED_SIZES = ["1x1", "1x2", "2x2", "3x2"]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("SPEED", parent)

    def _setup_content(self, parent: QWidget) -> None:
        l = QVBoxLayout(parent)
        l.setContentsMargins(4, 4, 4, 8)
        sm = (
            loadded._state.get("telemetry", "smoothing_factor", default=0.18)
            if loadded._state
            else 0.18
        )
        self._dial = _SpeedoDial(smoothing=float(sm))
        l.addWidget(self._dial)

    def onData(self, data: dict) -> None:
        self._dial.setSpeed(data.get("speed", 0))