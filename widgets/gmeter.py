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

class _GMeter(QWidget):
    """
    Marine-style lateral G-force meter.

    • Scale: 0 – 3.0 g.
    • Red zone starts at 2.0 g (last third of arc).
    • A permanent red threshold mark is always drawn at 2.0 g so the driver
      can see the cornering limit at a glance — consistent with motorsport /
      marine instrument conventions.
    • No speed readout, no progress bar.
    """

    MAX     = 3.0
    WARN_AT = 2.0   # g value where red zone begins
    ARC_S   = 225
    ARC_SW  = -270
    TICKS   = 7     # 0  0.5  1  1.5  2  2.5  3

    def __init__(self, smoothing: float = 0.14) -> None:
        super().__init__()
        self._g         = 0.0
        self._disp      = 0.0
        self._smoothing = smoothing
        self.setMinimumSize(40, 40)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

    # ── public API ────────────────────────────────────────────────────────────

    def setG(self, g: float) -> None:
        self._g = max(0.0, min(float(g), self.MAX))
        self.update()

    # ── internals ─────────────────────────────────────────────────────────────

    def _tick(self) -> None:
        diff = self._g - self._disp
        if abs(diff) > 0.005:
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
        cy    = h / 2 - h * 0.04
        R     = min(w, h) / 2 - max(8, int(min(w, h) * 0.08))
        if R < 20:
            return

        ratio       = min(self._disp / self.MAX, 1.0)
        warn_ratio  = self.WARN_AT / self.MAX          # 0.667
        stroke      = max(5, int(R * 0.11))
        rect        = QRectF(cx - R, cy - R, R * 2, R * 2)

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

        # ── safe-zone value arc (0 → WARN_AT, or wherever needle is) ─────────
        safe_ratio = min(ratio, warn_ratio)
        t          = safe_ratio / warn_ratio if warn_ratio > 0 else 0.0
        ok_color   = QColor(th["ok"]) if t < 0.6 else QColor(th["warn"])

        p.setPen(QPen(ok_color, stroke, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(rect, self.ARC_S * 16, int(self.ARC_SW * 16 * safe_ratio))

        # ── danger-zone overlay (only when needle is past WARN_AT) ────────────
        if ratio > warn_ratio:
            over_ratio  = (ratio - warn_ratio) / (1.0 - warn_ratio)
            warn_start  = self.ARC_S + int(self.ARC_SW * warn_ratio)
            danger_span = int((self.ARC_SW - int(self.ARC_SW * warn_ratio)) * over_ratio)
            p.setPen(QPen(QColor("#e03228"), stroke, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(rect, warn_start * 16, danger_span * 16)

        # ── permanent red threshold mark at WARN_AT ───────────────────────────
        wa     = math.radians(self.ARC_S + self.ARC_SW * warn_ratio)
        cos_w  = math.cos(wa)
        sin_w  = math.sin(wa)
        p.setPen(QPen(QColor("#e03228"), 2.0, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(
            QPointF(cx + (R - stroke - 2) * cos_w, cy - (R - stroke - 2) * sin_w),
            QPointF(cx + (R + 5)          * cos_w, cy - (R + 5)          * sin_w),
        )

        # ── tick marks ────────────────────────────────────────────────────────
        p.setPen(QPen(QColor(th["text_dim"]), 1.2))
        for i in range(self.TICKS):
            a   = math.radians(self.ARC_S + self.ARC_SW * i / (self.TICKS - 1))
            cos_, sin_ = math.cos(a), math.sin(a)
            p.drawLine(
                QPointF(cx + (R - 7) * cos_, cy - (R - 7) * sin_),
                QPointF(cx + (R - 1) * cos_, cy - (R - 1) * sin_),
            )

        # ── needle ────────────────────────────────────────────────────────────
        if ratio <= warn_ratio:
            needle_c = ok_color
        else:
            needle_c = QColor("#e03228")

        na  = math.radians(self.ARC_S + self.ARC_SW * ratio)
        tip = R - 18
        p.setPen(QPen(needle_c, 2.2, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(cx, cy),
                   QPointF(cx + tip * math.cos(na), cy - tip * math.sin(na)))

        # pivot hub
        for r2, col in [(9, th["bg_widget"]), (4, th.get("needle", th["ok"]))]:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(col))
            p.drawEllipse(QPointF(cx, cy), r2, r2)

        # ── readout ───────────────────────────────────────────────────────────
        self._draw_readout(p, cx, cy, R, f"{self._disp:.2f}", "G-FORCE", "LATERAL", th)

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

class GForceWidget(DashboardWidget):
    WIDGET_TYPE   = "GForce"
    DEFAULT_SIZE  = "2x2"
    ALLOWED_SIZES = ["1x1", "1x2", "2x2", "3x2"]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("G-FORCE", parent)

    def _setup_content(self, parent: QWidget) -> None:
        l = QVBoxLayout(parent)
        l.setContentsMargins(4, 4, 4, 8)
        sm = (
            loadded._state.get("telemetry", "smoothing_factor", default=0.14)
            if loadded._state
            else 0.14
        )
        self._dial = _GMeter(smoothing=float(sm))
        l.addWidget(self._dial)

    def onData(self, data: dict) -> None:
        self._dial.setG(data.get("g_force", 0))