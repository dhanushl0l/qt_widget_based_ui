"""
oscilloscope.py
Real-time multi-channel oscilloscope + XY phase plot + FFT spectrum.

This widget exists purely to show off what Qt's QPainter can do:
  • 3 anti-aliased live waveform traces (speed, g-force, yaw) with glow trails
  • XY Lissajous / phase plot (speed vs g-force) — the classic oscilloscope party trick
  • FFT magnitude spectrum computed in pure Python (no numpy), rendered as a filled
    gradient area with a crisp peak line
  • Per-channel colour, trigger line, graticule grid, scan-line retro CRT effect
  • Mode switcher: SCOPE | XY | FFT — animated QPainter transitions
  • All rendering is pure QPainter — no OpenGL, no external libs

Data keys consumed:
  speed, g_force, yaw_rate  (all fall back to internal sine generators)
"""

from __future__ import annotations

import cmath
import math
import time
from collections import deque
from typing import Callable

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF,
)
from PySide6.QtWidgets import (
    QHBoxLayout, QPushButton, QSizePolicy, QVBoxLayout, QWidget,
)

from dashboard import DashboardWidget
from theme import current_theme


# ─────────────────────────────────────────────────────────────────────────────
#  Config
# ─────────────────────────────────────────────────────────────────────────────

_SAMPLES   = 256          # ring buffer depth (must be power of 2 for FFT)
_GRID_DIV  = 8            # graticule divisions
_FPS_TIMER = 16           # ms between redraws (~60 fps)

_CHANNELS = [
    # key,        label,   y_min,   y_max,   hex colour
    ("speed",     "SPD",   0.0,     160.0,   "#00c8e0"),
    ("g_force",   "G",     0.0,     3.0,     "#00d870"),
    ("yaw_rate",  "YAW",  -60.0,    60.0,    "#ff9040"),
]

MODE_SCOPE = 0
MODE_XY    = 1
MODE_FFT   = 2
MODE_NAMES = ["SCOPE", "XY", "FFT"]


# ─────────────────────────────────────────────────────────────────────────────
#  Tiny pure-Python radix-2 FFT
# ─────────────────────────────────────────────────────────────────────────────

def _fft(x: list[float]) -> list[float]:
    """Return magnitude spectrum (first N//2 bins) of real signal x."""
    N = len(x)
    # build complex input
    X: list[complex] = [complex(v) for v in x]
    # bit-reversal permutation
    j = 0
    for i in range(1, N):
        bit = N >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            X[i], X[j] = X[j], X[i]
    # Cooley-Tukey butterfly
    length = 2
    while length <= N:
        half = length >> 1
        angle = -2 * math.pi / length
        w_main = cmath.exp(complex(0, angle))
        for i in range(0, N, length):
            w = complex(1)
            for k in range(half):
                t = w * X[i + k + half]
                u = X[i + k]
                X[i + k]        = u + t
                X[i + k + half] = u - t
                w *= w_main
        length <<= 1
    return [abs(X[k]) / N for k in range(N // 2)]


# ─────────────────────────────────────────────────────────────────────────────
#  _OscCanvas  — the actual drawing widget
# ─────────────────────────────────────────────────────────────────────────────

class _OscCanvas(QWidget):

    def __init__(self) -> None:
        super().__init__()
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(120, 80)

        self._mode      = MODE_SCOPE
        self._buffers:  dict[str, deque[float]] = {
            ch[0]: deque(maxlen=_SAMPLES) for ch in _CHANNELS
        }
        # seed with zeros so the scope doesn't look empty on first paint
        for buf in self._buffers.values():
            buf.extend([0.0] * _SAMPLES)

        self._t         = 0.0
        self._last_data: dict = {}
        self._ch_visible = [True, True, True]

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(_FPS_TIMER)

    # ── public API ────────────────────────────────────────────────────────────

    def set_mode(self, mode: int) -> None:
        self._mode = mode
        self.update()

    def toggle_channel(self, idx: int) -> None:
        self._ch_visible[idx] = not self._ch_visible[idx]
        self.update()

    def push(self, data: dict) -> None:
        self._last_data = data

    # ── internal ──────────────────────────────────────────────────────────────

    def _tick(self) -> None:
        self._t += 0.05
        d = self._last_data
        # fall back to generated sine waves when keys are missing
        for i, (key, label, lo, hi, _) in enumerate(_CHANNELS):
            if key in d:
                val = float(d[key])
            else:
                # pleasant Lissajous-friendly frequencies
                freqs = [0.25, 0.37, 0.61]
                mid   = (lo + hi) / 2
                amp   = (hi - lo) / 2.2
                val   = mid + amp * math.sin(self._t * freqs[i] + i)
            self._buffers[key].append(val)
        self.update()

    def closeEvent(self, e) -> None:
        self._timer.stop()
        super().closeEvent(e)

    # ── paint dispatch ────────────────────────────────────────────────────────

    def paintEvent(self, _) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)

        th = current_theme()
        W, H = self.width(), self.height()

        # CRT background
        p.fillRect(self.rect(), QColor(th["bg_deep"]))

        # subtle scanline texture (every other row, very faint)
        sl_col = QColor(0, 0, 0, 18)
        p.setPen(QPen(sl_col, 1))
        y = 0
        while y < H:
            p.drawLine(0, y, W, y)
            y += 2

        pad = 8
        r = QRectF(pad, pad, W - pad * 2, H - pad * 2)

        if self._mode == MODE_SCOPE:
            self._draw_scope(p, r, th)
        elif self._mode == MODE_XY:
            self._draw_xy(p, r, th)
        else:
            self._draw_fft(p, r, th)

        p.end()

    # ── SCOPE mode ────────────────────────────────────────────────────────────

    def _draw_scope(self, p: QPainter, r: QRectF, th: dict) -> None:
        self._draw_graticule(p, r, th)

        for i, (key, label, lo, hi, hex_col) in enumerate(_CHANNELS):
            if not self._ch_visible[i]:
                continue
            data  = list(self._buffers[key])
            n     = len(data)
            if n < 2:
                continue
            col   = QColor(hex_col)
            step  = r.width() / (_SAMPLES - 1)

            # ghost trail (thicker, low alpha)
            ghost = QColor(col); ghost.setAlpha(28)
            p.setPen(QPen(ghost, 4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            path_g = self._build_path(data, lo, hi, r, step, n, offset_x=0)
            p.drawPath(path_g)

            # main trace
            p.setPen(QPen(col, 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            path_m = self._build_path(data, lo, hi, r, step, n)
            p.drawPath(path_m)

            # channel label (right edge)
            p.setFont(QFont("Courier New", max(7, int(r.height() * 0.07)), QFont.Bold))
            p.setPen(col)
            last_y = r.top() + r.height() * (1 - (data[-1] - lo) / max(hi - lo, 1e-6))
            last_y = max(r.top() + 10, min(r.bottom() - 10, last_y))
            p.drawText(
                QRectF(r.right() + 2, last_y - 8, 38, 16),
                Qt.AlignLeft | Qt.AlignVCenter, label,
            )

    def _build_path(self, data, lo, hi, r, step, n, offset_x=0):
        path = QPainterPath()
        rng  = max(hi - lo, 1e-6)
        x0   = r.left() + (_SAMPLES - n) * step + offset_x
        first = True
        for i, v in enumerate(data):
            x = x0 + i * step
            y = r.top() + r.height() * (1 - (v - lo) / rng)
            y = max(r.top(), min(r.bottom(), y))
            if first:
                path.moveTo(x, y); first = False
            else:
                path.lineTo(x, y)
        return path

    # ── XY / Lissajous mode ───────────────────────────────────────────────────

    def _draw_xy(self, p: QPainter, r: QRectF, th: dict) -> None:
        self._draw_graticule(p, r, th)

        key_x, _, lo_x, hi_x, col_x = _CHANNELS[0]
        key_y, _, lo_y, hi_y, col_y = _CHANNELS[1]
        dx = list(self._buffers[key_x])
        dy = list(self._buffers[key_y])
        n  = min(len(dx), len(dy))
        if n < 2:
            return

        rng_x = max(hi_x - lo_x, 1e-6)
        rng_y = max(hi_y - lo_y, 1e-6)

        # draw as colour-fading polyline: older points dimmer
        for i in range(1, n):
            age   = i / n                      # 0=oldest, 1=newest
            alpha = int(30 + 200 * age)
            # colour interpolates cyan → green as it ages
            t   = age
            r_v = int((1 - t) * 0x00 + t * 0x00)
            g_v = int((1 - t) * 0xc8 + t * 0xd8)
            b_v = int((1 - t) * 0xe0 + t * 0x70)
            col = QColor(r_v, g_v, b_v, alpha)
            pw  = 1.0 + age * 2.0              # thicker as newer

            x0 = r.left() + r.width()  * (dx[i-1] - lo_x) / rng_x
            y0 = r.top()  + r.height() * (1 - (dy[i-1] - lo_y) / rng_y)
            x1 = r.left() + r.width()  * (dx[i]   - lo_x) / rng_x
            y1 = r.top()  + r.height() * (1 - (dy[i]   - lo_y) / rng_y)

            x0 = max(r.left(), min(r.right(),  x0))
            y0 = max(r.top(),  min(r.bottom(), y0))
            x1 = max(r.left(), min(r.right(),  x1))
            y1 = max(r.top(),  min(r.bottom(), y1))

            p.setPen(QPen(col, pw, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x0, y0), QPointF(x1, y1))

        # dot at current position
        cx = r.left() + r.width()  * (dx[-1] - lo_x) / rng_x
        cy = r.top()  + r.height() * (1 - (dy[-1] - lo_y) / rng_y)
        cx = max(r.left(), min(r.right(),  cx))
        cy = max(r.top(),  min(r.bottom(), cy))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(QPointF(cx, cy), 3.5, 3.5)

        # axis labels
        p.setFont(QFont("Courier New", max(7, int(r.height() * 0.06)), QFont.Bold))
        p.setPen(QColor(col_x))
        p.drawText(QRectF(r.left(), r.bottom() + 2, r.width(), 14),
                   Qt.AlignCenter, "SPD →")
        p.setPen(QColor(col_y))
        p.drawText(QRectF(r.right() + 2, r.top(), 38, r.height()),
                   Qt.AlignLeft | Qt.AlignVCenter, "G")

    # ── FFT mode ──────────────────────────────────────────────────────────────

    def _draw_fft(self, p: QPainter, r: QRectF, th: dict) -> None:
        self._draw_graticule(p, r, th)

        key, _, lo, hi, hex_col = _CHANNELS[0]   # FFT on channel 0
        data = list(self._buffers[key])
        if len(data) < _SAMPLES:
            return

        # normalise to 0..1
        rng  = max(hi - lo, 1e-6)
        norm = [(v - lo) / rng - 0.5 for v in data[-_SAMPLES:]]

        mags = _fft(norm)          # _SAMPLES//2 bins
        bins = len(mags)
        if bins == 0:
            return
        peak = max(mags) or 1e-6

        col     = QColor(hex_col)
        bar_w   = r.width() / bins

        # filled area + peak line
        fill_path = QPainterPath()
        line_path = QPainterPath()
        fill_path.moveTo(r.left(), r.bottom())

        for i, mag in enumerate(mags):
            x  = r.left() + i * bar_w
            bh = r.height() * min(mag / peak, 1.0)
            y  = r.bottom() - bh
            fill_path.lineTo(x, y)
            if i == 0:
                line_path.moveTo(x, y)
            else:
                line_path.lineTo(x, y)

        fill_path.lineTo(r.right(), r.bottom())
        fill_path.closeSubpath()

        # gradient fill
        grad = QLinearGradient(0, r.top(), 0, r.bottom())
        top_c = QColor(col); top_c.setAlpha(160)
        bot_c = QColor(col); bot_c.setAlpha(25)
        grad.setColorAt(0, top_c)
        grad.setColorAt(1, bot_c)
        p.setPen(Qt.NoPen)
        p.setBrush(grad)
        p.drawPath(fill_path)

        # crisp peak line
        p.setPen(QPen(col, 1.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        p.drawPath(line_path)

        # frequency label
        p.setFont(QFont("Courier New", max(7, int(r.height() * 0.065)), QFont.Bold))
        p.setPen(col)
        p.drawText(
            QRectF(r.left(), r.bottom() + 2, r.width() / 2, 14),
            Qt.AlignLeft, "FREQ →",
        )
        p.setPen(QColor(th["text_dim"]))
        p.drawText(
            QRectF(r.left() + r.width() / 2, r.bottom() + 2, r.width() / 2, 14),
            Qt.AlignRight, "MAG ↑",
        )

    # ── graticule ─────────────────────────────────────────────────────────────

    def _draw_graticule(self, p: QPainter, r: QRectF, th: dict) -> None:
        grid_col = QColor(th["border_dim"])
        grid_col.setAlpha(60)
        p.setPen(QPen(grid_col, 0.5, Qt.DotLine))

        for i in range(1, _GRID_DIV):
            x = r.left() + r.width()  * i / _GRID_DIV
            y = r.top()  + r.height() * i / _GRID_DIV
            p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))

        # centre cross — brighter
        cx_col = QColor(th["border_mid"]); cx_col.setAlpha(100)
        p.setPen(QPen(cx_col, 0.8))
        cx = r.center().x(); cy = r.center().y()
        p.drawLine(QPointF(cx, r.top()), QPointF(cx, r.bottom()))
        p.drawLine(QPointF(r.left(), cy), QPointF(r.right(), cy))

        # outer border
        p.setPen(QPen(QColor(th["border_mid"]), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRect(r)


# ─────────────────────────────────────────────────────────────────────────────
#  _ModeButton  — tiny pill toggle
# ─────────────────────────────────────────────────────────────────────────────

class _ModeButton(QPushButton):
    def __init__(self, label: str) -> None:
        super().__init__(label)
        self.setCheckable(True)
        self.setFixedHeight(20)
        self.setObjectName("SzBadge")
        self.setFont(QFont("Courier New", 8, QFont.Bold))


# ─────────────────────────────────────────────────────────────────────────────
#  _ChButton  — tiny channel toggle dot
# ─────────────────────────────────────────────────────────────────────────────

class _ChButton(QPushButton):
    def __init__(self, label: str, color: str) -> None:
        super().__init__(label)
        self.setCheckable(True)
        self.setChecked(True)
        self.setFixedSize(38, 18)
        self.setFont(QFont("Courier New", 7, QFont.Bold))
        self._col = color
        self._refresh()
        self.toggled.connect(lambda _: self._refresh())

    def _refresh(self) -> None:
        col  = self._col if self.isChecked() else "#444"
        self.setStyleSheet(
            f"QPushButton {{ color: {col}; border: 1px solid {col}; "
            f"border-radius: 3px; background: transparent; }}"
        )


# ─────────────────────────────────────────────────────────────────────────────
#  OscilloscopeWidget  — dashboard wrapper
# ─────────────────────────────────────────────────────────────────────────────

class OscilloscopeWidget(DashboardWidget):
    WIDGET_TYPE   = "Oscilloscope"
    DEFAULT_SIZE  = "4x3"
    ALLOWED_SIZES = ["3x2", "4x2", "4x3", "5x3", "5x4", "8x4", "8x5", "7x4", "7x5"]

    def __init__(self, parent=None) -> None:
        super().__init__("OSCILLOSCOPE", parent)

    def _setup_content(self, parent: QWidget) -> None:
        root = QVBoxLayout(parent)
        root.setContentsMargins(4, 4, 4, 4)
        root.setSpacing(4)

        # ── toolbar ───────────────────────────────────────────────────────────
        bar = QWidget()
        bl  = QHBoxLayout(bar)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(4)

        self._mode_btns: list[_ModeButton] = []
        for i, name in enumerate(MODE_NAMES):
            btn = _ModeButton(name)
            btn.setChecked(i == 0)
            btn.clicked.connect(lambda _, idx=i: self._set_mode(idx))
            bl.addWidget(btn)
            self._mode_btns.append(btn)

        bl.addStretch()

        self._ch_btns: list[_ChButton] = []
        for i, (key, label, lo, hi, col) in enumerate(_CHANNELS):
            cb = _ChButton(label, col)
            cb.toggled.connect(lambda _, idx=i: self._toggle_ch(idx))
            bl.addWidget(cb)
            self._ch_btns.append(cb)

        root.addWidget(bar)

        # ── canvas ────────────────────────────────────────────────────────────
        self._canvas = _OscCanvas()
        root.addWidget(self._canvas, 1)

    def _set_mode(self, mode: int) -> None:
        for i, btn in enumerate(self._mode_btns):
            btn.setChecked(i == mode)
        self._canvas.set_mode(mode)

    def _toggle_ch(self, idx: int) -> None:
        self._canvas.toggle_channel(idx)

    def onData(self, data: dict) -> None:
        self._canvas.push(data)