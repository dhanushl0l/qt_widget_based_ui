import math
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QVBoxLayout, QWidget

from dashboard import DashboardWidget
from theme import current_theme


def _font(px: int, bold: bool = False) -> QFont:
    f = QFont("Courier New")
    f.setPixelSize(px)
    if bold:
        f.setWeight(QFont.Bold)
    return f


class _MarineCompassDial(QWidget):
    """
    Modern Marine 'Rotating Card' Compass.
    The compass rose rotates under a fixed forward marker (lubber line).
    """
    def __init__(self, smoothing: float = 0.15) -> None:
        super().__init__()
        self._target_heading = 0.0
        self._disp_heading   = 0.0
        self._smoothing      = smoothing
        self.setMinimumSize(120, 120)

        # Timer for smooth rotation animation
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

    def setHeading(self, deg: float) -> None:
        self._target_heading = float(deg) % 360
        self.update()

    def _tick(self) -> None:
        # Calculate shortest angular distance (wrap around 360)
        diff = (self._target_heading - self._disp_heading) % 360
        if diff > 180:
            diff -= 360
            
        if abs(diff) > 0.1:
            self._disp_heading = (self._disp_heading + diff * self._smoothing) % 360
            self.update()

    def closeEvent(self, e) -> None:
        self._timer.stop()
        super().closeEvent(e)

    def paintEvent(self, _) -> None:
        th = current_theme()
        p  = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        R = min(w, h) / 2 - 16
        if R < 20:
            return

        # ── Outer Bezel ───────────────────────────────────────────────────────
        p.setPen(QPen(QColor(th.get("border_dim", "#141828")), 2))
        p.setBrush(QColor(th.get("bg_deep", "#06080f")))
        p.drawEllipse(QPointF(cx, cy), R + 6, R + 6)
        
        # Inner track ring
        p.setPen(QPen(QColor(th.get("border_mid", "#1e2440")), 4))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(cx, cy), R, R)

        # ── Rotating Card (Ticks & Labels) ────────────────────────────────────
        tick_color_major = QColor(th.get("text_bright", "#c8deff"))
        tick_color_minor = QColor(th.get("text_dim", "#2a3460"))
        
        for deg in range(0, 360, 5):
            # Calculate angle rotated by the current heading (-disp_heading offsets the card)
            a = math.radians(deg - self._disp_heading - 90)
            cos_a, sin_a = math.cos(a), math.sin(a)

            is_cardinal = (deg % 90 == 0)
            is_major    = (deg % 30 == 0)

            # Determine tick length and thickness
            if is_cardinal:
                tick_len, thick, color = 14, 3, tick_color_major
            elif is_major:
                tick_len, thick, color = 10, 2, tick_color_major
            else:
                tick_len, thick, color = 6, 1.5, tick_color_minor

            # Draw tick
            p.setPen(QPen(color, thick, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(
                QPointF(cx + (R - tick_len) * cos_a, cy + (R - tick_len) * sin_a),
                QPointF(cx + R * cos_a, cy + R * sin_a)
            )

            # Draw labels for 30° increments
            if is_major:
                lbl = ""
                if deg == 0:   lbl = "N"
                elif deg == 90:  lbl = "E"
                elif deg == 180: lbl = "S"
                elif deg == 270: lbl = "W"
                else:          lbl = f"{deg:03d}"

                text_r = R - (26 if is_cardinal else 22)
                tx = cx + text_r * cos_a
                ty = cy + text_r * sin_a

                # Cardinal directions get accent colors (N is Warn/Orange, others are Accent/Cyan)
                if is_cardinal:
                    tc = QColor(th.get("warn", "#f59e0b")) if lbl == "N" else QColor(th.get("accent", "#00c8e0"))
                    p.setFont(_font(max(10, int(R*0.16)), bold=True))
                else:
                    tc = QColor(th.get("text_mid", "#6888b8"))
                    p.setFont(_font(max(8, int(R*0.10))))

                p.setPen(tc)
                box_size = 30
                p.drawText(
                    QRectF(tx - box_size/2, ty - box_size/2, box_size, box_size),
                    Qt.AlignCenter, lbl
                )

        # ── Fixed Center Hub & Digital Readout ────────────────────────────────
        hub_r = R * 0.45
        p.setPen(QPen(QColor(th.get("border_mid", "#1e2440")), 2))
        p.setBrush(QColor(th.get("bg_cell", "#0a0c1a")))
        p.drawEllipse(QPointF(cx, cy), hub_r, hub_r)

        # Exact heading text
        p.setPen(QColor(th.get("text_bright", "#ffffff")))
        fs_val = max(12, int(hub_r * 0.55))
        p.setFont(_font(fs_val, bold=True))
        p.drawText(
            QRectF(cx - hub_r, cy - hub_r * 0.4, hub_r * 2, hub_r),
            Qt.AlignCenter, f"{self._disp_heading:05.1f}°"
        )
        
        # "HDG" label
        p.setPen(QColor(th.get("text_dim", "#6b7280")))
        fs_lbl = max(8, int(hub_r * 0.25))
        p.setFont(_font(fs_lbl))
        p.drawText(
            QRectF(cx - hub_r, cy + hub_r * 0.2, hub_r * 2, hub_r * 0.5),
            Qt.AlignCenter, "HDG"
        )

        # ── Fixed Lubber Line (Top Forward Marker) ────────────────────────────
        # Draws an orange triangle pointing inwards at the 12 o'clock position
        lubber_color = QColor(th.get("warn", "#f59e0b"))
        p.setPen(Qt.NoPen)
        p.setBrush(lubber_color)
        
        poly = QPolygonF([
            QPointF(cx, cy - R + 2),       # Bottom point (inner)
            QPointF(cx - 7, cy - R - 10),  # Top left
            QPointF(cx + 7, cy - R - 10)   # Top right
        ])
        p.drawPolygon(poly)
        
        # Line connecting lubber to the center hub
        p.setPen(QPen(lubber_color, 1.5, Qt.DashLine))
        p.drawLine(QPointF(cx, cy - R + 6), QPointF(cx, cy - hub_r - 2))


# ─────────────────────────────────────────────────────────────────────────────
#  Dashboard Widget Wrapper
# ─────────────────────────────────────────────────────────────────────────────

class CompassWidget(DashboardWidget):
    WIDGET_TYPE   = "Compass"
    DEFAULT_SIZE  = "2x2"
    ALLOWED_SIZES = ["1x1", "1x2", "2x2", "3x2", "3x3"]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("HEADING", parent)

    def _setup_content(self, parent: QWidget) -> None:
        layout = QVBoxLayout(parent)
        layout.setContentsMargins(4, 4, 4, 8)
        self._dial = _MarineCompassDial(smoothing=0.15)
        layout.addWidget(self._dial)

    def onData(self, data: dict) -> None:
        # Extracts 'direction' from the incoming telemetry stream
        val = data.get("direction")
        if val is not None:
            self._dial.setHeading(val)