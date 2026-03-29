"""
particle_gravity.py
Real-time 2D particle gravity well — a Qt painter showpiece.

What this demonstrates that most Qt devs never try:
  • Simulating ~400 particles with verlet integration at 60 fps,
    all rendered as individual QPainter points/ellipses with
    per-particle colour derived from speed (HSV hue shift)
  • Multiple gravity attractors whose strength, position and spin
    are driven live by telemetry (g_force, speed, yaw_rate)
  • Trail history rendered as fading polylines — each particle
    remembers its last N positions and draws them with linearly
    decaying alpha, giving a comet-tail effect entirely in QPainter
  • Particle birth/death lifecycle with spawn ring, so the canvas
    never empties or overflows
  • A subtle QPainter radial gradient "glow" around each attractor
  • All maths is plain Python — no numpy, no scipy, no OpenGL

Data keys:
  g_force   → attractor pull strength   (default 1.0)
  speed     → particle spawn velocity   (default 60)
  yaw_rate  → attractor orbit speed     (default 0)
"""

from __future__ import annotations

import math
import random
from collections import deque
from dataclasses import dataclass, field

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor, QFont, QPainter, QPen, QRadialGradient,
)
from PySide6.QtWidgets import QSizePolicy, QVBoxLayout, QWidget

from dashboard import DashboardWidget
from theme import current_theme


# ─────────────────────────────────────────────────────────────────────────────
#  Tuning knobs
# ─────────────────────────────────────────────────────────────────────────────

_MAX_PARTICLES  = 380
_TRAIL_LEN      = 18       # positions remembered per particle
_SPAWN_RATE     = 6        # new particles per tick
_GRAVITY_BASE   = 4_000    # base attractor strength (pixels³/s²)
_DAMPING        = 0.991    # velocity damping per tick (< 1 = drag)
_DT             = 0.016    # seconds per tick (~60 fps)
_ESCAPE_R       = 1.4      # fraction of half-diagonal beyond which particle dies
_CAPTURE_R      = 8        # pixels from attractor → particle is reborn


# ─────────────────────────────────────────────────────────────────────────────
#  Data structures
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class Attractor:
    x:        float
    y:        float
    strength: float = 1.0
    angle:    float = 0.0     # orbital angle (radians)
    radius:   float = 0.0     # orbit radius around canvas centre
    color:    str   = "#00c8e0"


@dataclass
class Particle:
    x:    float
    y:    float
    vx:   float
    vy:   float
    hue:  float                           # 0-360
    age:  int = 0
    trail: deque = field(default_factory=lambda: deque(maxlen=_TRAIL_LEN))

    def step(self, attractors: list[Attractor], dt: float) -> None:
        """Verlet-style integration with multi-attractor gravity."""
        ax = ay = 0.0
        for att in attractors:
            dx = att.x - self.x
            dy = att.y - self.y
            dist2 = dx * dx + dy * dy + 0.1   # softening to avoid singularity
            dist  = math.sqrt(dist2)
            force = att.strength * _GRAVITY_BASE / dist2
            ax += force * dx / dist
            ay += force * dy / dist

        self.trail.append((self.x, self.y))
        self.vx  = (self.vx + ax * dt) * _DAMPING
        self.vy  = (self.vy + ay * dt) * _DAMPING
        self.x  += self.vx * dt
        self.y  += self.vy * dt
        self.age += 1


def _hue_to_rgb(h: float, s: float = 0.9, v: float = 1.0) -> QColor:
    """Fast HSV→QColor (h in 0-360)."""
    h = h % 360
    i = int(h / 60) % 6
    f = (h / 60) - int(h / 60)
    p = v * (1 - s)
    q = v * (1 - f * s)
    t = v * (1 - (1 - f) * s)
    rgb = [
        (v, t, p), (q, v, p), (p, v, t),
        (p, q, v), (t, p, v), (v, p, q),
    ][i]
    return QColor(int(rgb[0]*255), int(rgb[1]*255), int(rgb[2]*255))


# ─────────────────────────────────────────────────────────────────────────────
#  _GravityCanvas
# ─────────────────────────────────────────────────────────────────────────────

class _GravityCanvas(QWidget):

    def __init__(self) -> None:
        super().__init__()
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(100, 100)

        self._particles: list[Particle] = []
        self._t            = 0.0
        self._g_force      = 1.0
        self._speed        = 60.0
        self._yaw          = 0.0

        # Two attractors that orbit the canvas centre
        self._attractors: list[Attractor] = [
            Attractor(0, 0, strength=1.0, angle=0.0,        radius=0.22, color="#00c8e0"),
            Attractor(0, 0, strength=0.6, angle=math.pi,    radius=0.14, color="#ff9040"),
        ]

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

    # ── public ────────────────────────────────────────────────────────────────

    def feed(self, g: float, speed: float, yaw: float) -> None:
        self._g_force = max(0.1, float(g))
        self._speed   = max(5.0, float(speed))
        self._yaw     = float(yaw)

    def closeEvent(self, e) -> None:
        self._timer.stop()
        super().closeEvent(e)

    # ── simulation ────────────────────────────────────────────────────────────

    def _tick(self) -> None:
        self._t += _DT
        W, H = self.width(), self.height()
        if W < 10 or H < 10:
            return

        cx, cy   = W / 2, H / 2
        half_dia = math.sqrt(cx*cx + cy*cy)

        # Update attractor positions (orbit around centre)
        orbit_speed = 0.4 + abs(self._yaw) / 120.0   # yaw speeds up the orbit
        for att in self._attractors:
            att.angle    += orbit_speed * _DT
            att.strength  = self._g_force
            r             = att.radius * min(W, H)
            att.x         = cx + math.cos(att.angle) * r
            att.y         = cy + math.sin(att.angle) * r

        # Spawn new particles on a ring around the canvas centre
        spawn_v = self._speed * 0.5
        hue_base = (self._t * 30) % 360
        for _ in range(_SPAWN_RATE):
            if len(self._particles) >= _MAX_PARTICLES:
                break
            angle  = random.uniform(0, math.tau)
            radius = random.uniform(0.3, 0.48) * min(W, H)
            px     = cx + math.cos(angle) * radius
            py     = cy + math.sin(angle) * radius
            # Tangential velocity so particles naturally orbit before being pulled
            tang   = angle + math.pi / 2
            speed_r = random.uniform(0.5, 1.5) * spawn_v
            vx     = math.cos(tang) * speed_r + random.gauss(0, 8)
            vy     = math.sin(tang) * speed_r + random.gauss(0, 8)
            hue    = (hue_base + random.gauss(0, 25)) % 360
            self._particles.append(Particle(px, py, vx, vy, hue))

        # Step all particles, collect dead ones
        alive = []
        for pt in self._particles:
            pt.step(self._attractors, _DT)
            # kill if escaped or captured
            dx = pt.x - cx; dy = pt.y - cy
            if math.sqrt(dx*dx + dy*dy) > half_dia * _ESCAPE_R:
                continue
            captured = any(
                math.sqrt((pt.x - a.x)**2 + (pt.y - a.y)**2) < _CAPTURE_R
                for a in self._attractors
            )
            if captured:
                continue
            alive.append(pt)
        self._particles = alive

        self.update()

    # ── paint ─────────────────────────────────────────────────────────────────

    def paintEvent(self, _) -> None:
        th = current_theme()
        p  = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        W, H = self.width(), self.height()
        p.fillRect(self.rect(), QColor(th["bg_deep"]))

        # Attractor glows
        for att in self._attractors:
            glow_r = 55 + att.strength * 18
            grad   = QRadialGradient(att.x, att.y, glow_r)
            gc     = QColor(att.color); gc.setAlpha(60)
            gc2    = QColor(att.color); gc2.setAlpha(0)
            grad.setColorAt(0, gc)
            grad.setColorAt(1, gc2)
            p.setPen(Qt.NoPen)
            p.setBrush(grad)
            p.drawEllipse(QPointF(att.x, att.y), glow_r, glow_r)

            # Attractor core dot
            p.setBrush(QColor(att.color))
            p.drawEllipse(QPointF(att.x, att.y), 4, 4)

        # Particles + trails
        for pt in self._particles:
            base_col = _hue_to_rgb(pt.hue)

            # Trail — fading polyline
            trail = list(pt.trail)
            n     = len(trail)
            for i in range(1, n):
                alpha = int(180 * (i / n) ** 1.8)
                tc    = QColor(base_col); tc.setAlpha(alpha)
                width = 0.8 + 1.2 * (i / n)
                p.setPen(QPen(tc, width, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(trail[i-1][0], trail[i-1][1]),
                           QPointF(trail[i][0],   trail[i][1]))

            # Head dot
            head_col = QColor(base_col); head_col.setAlpha(230)
            p.setPen(Qt.NoPen)
            p.setBrush(head_col)
            p.drawEllipse(QPointF(pt.x, pt.y), 1.8, 1.8)

        # HUD — particle count + live values
        p.setFont(QFont("Courier New", max(7, int(min(W, H) * 0.04)), QFont.Bold))
        hud_col = QColor(th["text_dim"]); hud_col.setAlpha(160)
        p.setPen(hud_col)
        lines = [
            f"PARTICLES  {len(self._particles)}",
            f"G-FORCE    {self._g_force:.2f}",
            f"SPEED      {self._speed:.0f}",
            f"YAW        {self._yaw:.1f}",
        ]
        lh = max(11, int(min(W, H) * 0.048))
        for i, line in enumerate(lines):
            p.drawText(QRectF(8, 6 + i * lh, W - 12, lh), Qt.AlignLeft, line)

        p.end()


# ─────────────────────────────────────────────────────────────────────────────
#  Dashboard wrapper
# ─────────────────────────────────────────────────────────────────────────────

class ParticleGravityWidget(DashboardWidget):
    WIDGET_TYPE   = "Gravity Well"
    DEFAULT_SIZE  = "3x3"
    ALLOWED_SIZES = ["2x2", "3x2", "3x3", "4x3", "4x4", "5x4", "5x5"]

    def __init__(self, parent=None) -> None:
        super().__init__("GRAVITY WELL", parent)

    def _setup_content(self, parent: QWidget) -> None:
        l = QVBoxLayout(parent)
        l.setContentsMargins(0, 0, 0, 0)
        self._canvas = _GravityCanvas()
        l.addWidget(self._canvas)

    def onData(self, data: dict) -> None:
        self._canvas.feed(
            g     = data.get("g_force",  1.0),
            speed = data.get("speed",    60.0),
            yaw   = data.get("yaw_rate", 0.0),
        )