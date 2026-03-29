"""
robo_eye_widget.py
Cute animated robo eye dashboard widget.

Animations: idle blink, look around, happy, surprised, sleepy, suspicious, spin.
Reacts to incoming data (high G-force = surprised, high speed = alert).
"""

import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QBrush
from PySide6.QtWidgets import QVBoxLayout, QWidget

from dashboard import DashboardWidget
from theme import current_theme


# ─────────────────────────────────────────────────────────────────────────────
#  Animation states
# ─────────────────────────────────────────────────────────────────────────────

IDLE        = "idle"
BLINK       = "blink"
LOOK_LEFT   = "look_left"
LOOK_RIGHT  = "look_right"
LOOK_UP     = "look_up"
HAPPY       = "happy"
SURPRISED   = "surprised"
SLEEPY      = "sleepy"
SUSPICIOUS  = "suspicious"
SPIN        = "spin"
WINK        = "wink"


# ─────────────────────────────────────────────────────────────────────────────
#  _RoboEye  — the drawing widget
# ─────────────────────────────────────────────────────────────────────────────

class _RoboEye(QWidget):

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(60, 60)

        # ── eye state ─────────────────────────────────────────────────────────
        self._state      = IDLE
        self._tick_count = 0
        self._blink_t    = 0.0      # 0 = open, 1 = closed
        self._pupil_x    = 0.0      # offset from centre, -1..1
        self._pupil_y    = 0.0
        self._lid_top    = 0.0      # 0 = open, 1 = fully closed from top
        self._lid_bot    = 0.0      # 0 = open, 1 = fully closed from bottom
        self._spin_angle = 0.0
        self._happy_t    = 0.0      # 0 = round, 1 = happy arc
        self._squint     = 0.0      # 0 = full open, 1 = half-lidded (suspicious/sleepy)
        self._state_dur  = 0
        self._state_max  = 60
        self._data_speed = 0.0
        self._data_g     = 0.0

        # ── tick timer (60 fps) ───────────────────────────────────────────────
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

        # ── auto-animation scheduler ──────────────────────────────────────────
        self._sched = QTimer(self)
        self._sched.timeout.connect(self._pick_animation)
        self._sched.start(3000)

    # ── public API ────────────────────────────────────────────────────────────

    def set_animation(self, state: str) -> None:
        self._state     = state
        self._state_dur = 0
        self._state_max = {
            IDLE: 120, BLINK: 20, LOOK_LEFT: 80, LOOK_RIGHT: 80,
            LOOK_UP: 80, HAPPY: 90, SURPRISED: 60, SLEEPY: 150,
            SUSPICIOUS: 100, SPIN: 60, WINK: 40,
        }.get(state, 80)

    def feed_data(self, speed: float, g: float) -> None:
        self._data_speed = speed
        self._data_g     = g
        if g > 2.5 and self._state == IDLE:
            self.set_animation(SURPRISED)
        elif speed > 120 and self._state == IDLE:
            self.set_animation(SUSPICIOUS)

    def closeEvent(self, e) -> None:
        self._timer.stop(); self._sched.stop()
        super().closeEvent(e)

    # ── internals ─────────────────────────────────────────────────────────────

    def _pick_animation(self) -> None:
        if self._state not in (IDLE, BLINK):
            return
        pool = [BLINK, BLINK, BLINK, LOOK_LEFT, LOOK_RIGHT, LOOK_UP,
                HAPPY, SLEEPY, SUSPICIOUS, WINK, SPIN]
        self.set_animation(random.choice(pool))

    def _tick(self) -> None:
        self._state_dur += 1
        t = self._state_dur / max(1, self._state_max)
        s = self._state

        # smooth lerp helper
        def lerp(a, b, k=0.18): return a + (b - a) * k

        if s == IDLE:
            self._blink_t  = lerp(self._blink_t,  0.0)
            self._pupil_x  = lerp(self._pupil_x,  0.0)
            self._pupil_y  = lerp(self._pupil_y,  0.0)
            self._lid_top  = lerp(self._lid_top,  0.0)
            self._lid_bot  = lerp(self._lid_bot,  0.0)
            self._happy_t  = lerp(self._happy_t,  0.0)
            self._squint   = lerp(self._squint,   0.0)

        elif s == BLINK:
            mid = 0.5
            if t < mid:
                self._blink_t = lerp(self._blink_t, 1.0, 0.35)
            else:
                self._blink_t = lerp(self._blink_t, 0.0, 0.35)
            if self._state_dur >= self._state_max:
                self.set_animation(IDLE)

        elif s == WINK:
            mid = 0.5
            if t < mid:
                self._blink_t = lerp(self._blink_t, 0.85, 0.30)
            else:
                self._blink_t = lerp(self._blink_t, 0.0, 0.30)
            self._pupil_x = lerp(self._pupil_x, 0.25)
            if self._state_dur >= self._state_max:
                self.set_animation(IDLE)

        elif s == LOOK_LEFT:
            self._pupil_x = lerp(self._pupil_x, -0.55, 0.12)
            self._pupil_y = lerp(self._pupil_y,  0.0,  0.12)
            if self._state_dur >= self._state_max:
                self.set_animation(IDLE)

        elif s == LOOK_RIGHT:
            self._pupil_x = lerp(self._pupil_x,  0.55, 0.12)
            self._pupil_y = lerp(self._pupil_y,  0.0,  0.12)
            if self._state_dur >= self._state_max:
                self.set_animation(IDLE)

        elif s == LOOK_UP:
            self._pupil_x = lerp(self._pupil_x, 0.0,   0.12)
            self._pupil_y = lerp(self._pupil_y, -0.45, 0.12)
            if self._state_dur >= self._state_max:
                self.set_animation(IDLE)

        elif s == HAPPY:
            self._happy_t = lerp(self._happy_t, 1.0, 0.12)
            self._pupil_y = lerp(self._pupil_y, 0.15, 0.12)
            self._squint  = lerp(self._squint,  0.0,  0.12)
            if self._state_dur >= self._state_max:
                self.set_animation(IDLE)

        elif s == SURPRISED:
            self._blink_t  = lerp(self._blink_t, 0.0,   0.30)
            self._pupil_x  = lerp(self._pupil_x, 0.0,   0.30)
            self._pupil_y  = lerp(self._pupil_y, 0.0,   0.30)
            self._lid_top  = lerp(self._lid_top, -0.25, 0.20)  # raise top lid
            self._squint   = lerp(self._squint,  0.0,   0.20)
            if self._state_dur >= self._state_max:
                self.set_animation(IDLE)

        elif s == SLEEPY:
            self._squint  = lerp(self._squint,  0.65, 0.06)
            self._pupil_y = lerp(self._pupil_y, 0.2,  0.06)
            self._happy_t = lerp(self._happy_t, 0.0,  0.06)
            if self._state_dur >= self._state_max:
                self.set_animation(IDLE)

        elif s == SUSPICIOUS:
            # one lid drops, pupil slides
            self._squint  = lerp(self._squint,  0.5,  0.10)
            self._pupil_x = lerp(self._pupil_x, -0.3, 0.10)
            self._pupil_y = lerp(self._pupil_y,  0.1, 0.10)
            if self._state_dur >= self._state_max:
                self.set_animation(IDLE)

        elif s == SPIN:
            self._spin_angle = (self._spin_angle + 8) % 360
            if self._state_dur >= self._state_max:
                self._spin_angle = 0
                self.set_animation(IDLE)

        self.update()

    # ── paint ─────────────────────────────────────────────────────────────────

    def paintEvent(self, _) -> None:
        th = current_theme()
        p  = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        w, h   = self.width(), self.height()
        cx, cy = w / 2, h / 2
        R      = min(w, h) / 2 - 10        # outer eye radius
        if R < 16:
            return

        pr  = R * 0.38                      # pupil radius
        gl  = R * 0.13                      # glint radius

        accent      = QColor(th.get("accent",      "#00c8e0"))
        accent_dim  = QColor(th.get("accent_dim",  "#004860"))
        bg_deep     = QColor(th.get("bg_deep",     "#06080f"))
        bg_cell     = QColor(th.get("bg_cell",     "#0a0c1a"))
        border_mid  = QColor(th.get("border_mid",  "#1e2440"))
        text_bright = QColor(th.get("text_bright", "#c8deff"))

        # pupil offset in pixels
        max_travel = R * 0.32
        px = cx + self._pupil_x * max_travel
        py = cy + self._pupil_y * max_travel

        # blink: fraction of eye height that is closed
        eye_half_h = R * (1.0 - self._squint * 0.55)
        closed_y   = cy - eye_half_h + (eye_half_h * 2) * self._blink_t

        # ── outer ring / bezel ────────────────────────────────────────────────
        p.setPen(QPen(border_mid, 2.5))
        p.setBrush(bg_deep)
        p.drawEllipse(QPointF(cx, cy), R + 5, R + 5)

        # ── accent ring ───────────────────────────────────────────────────────
        ring_pen = QPen(accent, 2)
        ring_pen.setCosmetic(True)
        p.setPen(ring_pen)
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(cx, cy), R + 2, R + 2)

        # ── iris (sclera fill) ────────────────────────────────────────────────
        p.setPen(Qt.NoPen)
        p.setBrush(bg_cell)
        p.drawEllipse(QPointF(cx, cy), R, R)

        # ── happy mode: iris becomes an arc instead of full circle ────────────
        # We draw over the bottom with bg_deep to simulate squishing into a smile
        if self._happy_t > 0.01:
            cut_h = R * self._happy_t * 0.55
            p.setBrush(bg_deep)
            p.setPen(Qt.NoPen)
            p.drawRect(QRectF(cx - R - 4, cy + R - cut_h, (R + 4) * 2, cut_h + 8))
            # redraw bottom of bezel ring
            p.setPen(QPen(border_mid, 2.5))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(cx - R - 5, cy - R - 5, (R + 5) * 2, (R + 5) * 2),
                      180 * 16, 180 * 16)

        # ── spin: rotate pupil position around iris ───────────────────────────
        if self._state == SPIN:
            ang  = math.radians(self._spin_angle)
            px   = cx + math.cos(ang) * R * 0.45
            py   = cy + math.sin(ang) * R * 0.45

        # ── pupil ─────────────────────────────────────────────────────────────
        p.setBrush(QColor(th.get("accent_dim", "#004860")))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(px, py), pr, pr)

        # pupil inner dot
        p.setBrush(accent)
        inner_r = pr * 0.55
        p.drawEllipse(QPointF(px, py), inner_r, inner_r)

        # ── glint (specular highlight) ────────────────────────────────────────
        glint_c = QColor(text_bright); glint_c.setAlpha(200)
        p.setBrush(glint_c)
        p.drawEllipse(QPointF(px - pr * 0.28, py - pr * 0.30), gl, gl)

        # ── surprised: extra dilated pupil ring ───────────────────────────────
        if self._state == SURPRISED and self._state_dur < self._state_max:
            ring_c = QColor(accent); ring_c.setAlpha(80)
            p.setPen(QPen(ring_c, 2))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(px, py), pr * 1.5, pr * 1.5)

        # ── blink lid (top closes down) ───────────────────────────────────────
        if self._blink_t > 0.02 or self._squint > 0.02:
            lid_close = self._blink_t
            squint_close = self._squint * 0.55
            combined = max(lid_close, squint_close)
            lid_y = cy - R + (R * 2) * combined
            p.setBrush(bg_deep)
            p.setPen(Qt.NoPen)
            p.drawRect(QRectF(cx - R - 4, cy - R - 4, (R + 4) * 2, lid_y - (cy - R) + 4))

        # ── surprised: top lid raises (negative lid_top) ──────────────────────
        if self._lid_top < -0.01:
            raise_amt = abs(self._lid_top) * R * 0.4
            p.setBrush(bg_deep)
            p.setPen(Qt.NoPen)
            p.drawRect(QRectF(cx - R - 4, cy - R - 4 - raise_amt,
                              (R + 4) * 2, raise_amt + 2))

        # ── clip everything outside the iris circle ───────────────────────────
        # (re-draw bezel on top to clean up lid overflows)
        p.setPen(QPen(border_mid, 2.5))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(cx, cy), R + 5, R + 5)
        p.setPen(ring_pen)
        p.drawEllipse(QPointF(cx, cy), R + 2, R + 2)


# ─────────────────────────────────────────────────────────────────────────────
#  RoboEyeWidget  — dashboard wrapper
# ─────────────────────────────────────────────────────────────────────────────

class RoboEyeWidget(DashboardWidget):
    WIDGET_TYPE   = "Robo Eye"
    DEFAULT_SIZE  = "2x2"
    ALLOWED_SIZES = ["1x1", "2x2", "3x2", "1x2","4x4"]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("ROBO EYE", parent)

    def _setup_content(self, parent: QWidget) -> None:
        outer = QVBoxLayout(parent)
        outer.setContentsMargins(4, 4, 4, 4)
        outer.setSpacing(0)

        self._eye = _RoboEye()
        outer.addWidget(self._eye, 1)

    def onData(self, data: dict) -> None:
        self._eye.feed_data(
            speed=float(data.get("speed",   0)),
            g    =float(data.get("g_force", 0)),
        )