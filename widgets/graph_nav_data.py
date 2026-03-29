import math
from collections import deque
from typing import Any

import loadded
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPainterPath, QLinearGradient
from PySide6.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QSizePolicy,
    QSlider, QVBoxLayout, QWidget,
)

from dashboard import DashboardWidget
from statemanager import StateManager
from theme import current_theme


# ─────────────────────────────────────────────────────────────────────────────
#  Font helpers
# ─────────────────────────────────────────────────────────────────────────────

def _font(px: int, bold: bool = False) -> QFont:
    f = QFont("Courier New")
    f.setPixelSize(px)
    if bold:
        f.setWeight(QFont.Bold)
    return f


def _style(color: str) -> str:
    return f"color: {color}; background: transparent;"


# ─────────────────────────────────────────────────────────────────────────────
#  Field definitions
# ─────────────────────────────────────────────────────────────────────────────

def _build_nav_fields(state: StateManager) -> list[tuple]:
    fog = float(state.get("alerts", "fog_threshold_pct",   default=60.0))
    g   = float(state.get("alerts", "g_force_threshold_g", default=1.8))
    yaw = float(state.get("alerts", "yaw_rate_threshold",  default=35.0))
    return [
        # data_key     label       unit    fmt       warn_fn        y_min   y_max
        ("latitude",   "LAT",      "°N",   "{:.5f}", None,          None,   None),
        ("longitude",  "LON",      "°E",   "{:.5f}", None,          None,   None),
        ("direction",  "HDG",      "°",    "{:.1f}", None,          0.0,    360.0),
        ("fog",        "FOG",      "%",    "{:.1f}", lambda v: v > fog, 0.0, 100.0),
        ("doppler",    "DOPPLER",  "km/h", "{:.1f}", None,          0.0,    200.0),
        ("g_force",    "G-FORCE",  "g",    "{:.2f}", lambda v: v > g,  0.0,   3.0),
        ("yaw_rate",   "YAW",      "°/s",  "{:.1f}", lambda v: abs(v) > yaw, -60.0, 60.0),
    ]


# Graph style constants
GRAPH_LINE      = 0
GRAPH_FILLED    = 1
GRAPH_BAR       = 2
GRAPH_DOTS      = 3
GRAPH_STEP      = 4

GRAPH_STYLES = ["LINE", "FILLED", "BAR", "DOTS", "STEP"]

HISTORY_LEN = 120   # samples kept


# ─────────────────────────────────────────────────────────────────────────────
#  _GraphView  — draws the selected field as a live scrolling graph
# ─────────────────────────────────────────────────────────────────────────────

class _GraphView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setMinimumHeight(120)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self._history: deque[float] = deque(maxlen=HISTORY_LEN)
        self._label   = ""
        self._unit    = ""
        self._fmt     = "{:.2f}"
        self._warn_fn = None
        self._y_min: float | None = None
        self._y_max: float | None = None
        self._style   = GRAPH_LINE
        self._current = 0.0

    # ── public API ────────────────────────────────────────────────────────────

    def configure(self, label: str, unit: str, fmt: str,
                  warn_fn, y_min: float | None, y_max: float | None) -> None:
        self._label   = label
        self._unit    = unit
        self._fmt     = fmt
        self._warn_fn = warn_fn
        self._y_min   = y_min
        self._y_max   = y_max
        self._history.clear()
        self.update()

    def push(self, value: float) -> None:
        self._current = value
        self._history.append(value)
        self.update()

    def set_style(self, style: int) -> None:
        self._style = style
        self.update()

    # ── helpers ───────────────────────────────────────────────────────────────

    def _data_range(self) -> tuple[float, float]:
        if not self._history:
            lo = self._y_min if self._y_min is not None else 0.0
            hi = self._y_max if self._y_max is not None else 1.0
            return lo, hi
        lo = self._y_min if self._y_min is not None else min(self._history)
        hi = self._y_max if self._y_max is not None else max(self._history)
        if abs(hi - lo) < 1e-6:
            hi = lo + 1.0
        return lo, hi

    def _to_y(self, value: float, lo: float, hi: float,
              top: float, bottom: float) -> float:
        ratio = (value - lo) / (hi - lo)
        return bottom - ratio * (bottom - top)

    # ── paint ─────────────────────────────────────────────────────────────────

    def paintEvent(self, _) -> None:
        th  = current_theme()
        p   = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        W, H  = self.width(), self.height()
        pad_l = 48
        pad_r = 8
        pad_t = 10
        pad_b = 28

        lo, hi    = self._data_range()
        is_warn   = bool(self._warn_fn and self._warn_fn(self._current))
        accent    = QColor(th.get("warn") if is_warn else th.get("accent", "#00c8e0"))
        dim       = QColor(th.get("border_dim",  "#141828"))
        mid       = QColor(th.get("border_mid",  "#1e2440"))
        bg        = QColor(th.get("bg_cell",     "#0a0c1a"))
        txt_dim   = QColor(th.get("text_dim",    "#2a3460"))
        txt_mid   = QColor(th.get("text_mid",    "#6888b8"))
        txt_bright= QColor(th.get("text_bright", "#c8deff"))

        graph_l = pad_l
        graph_r = W - pad_r
        graph_t = pad_t
        graph_b = H - pad_b
        gw      = graph_r - graph_l
        gh      = graph_b - graph_t

        if gw < 4 or gh < 4:
            return

        # ── background ────────────────────────────────────────────────────────
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(QRectF(graph_l, graph_t, gw, gh), 4, 4)

        # ── horizontal grid lines (4 lines) ───────────────────────────────────
        p.setPen(QPen(mid, 0.5, Qt.DashLine))
        for i in range(1, 4):
            gy = graph_t + gh * i / 4
            p.drawLine(QPointF(graph_l, gy), QPointF(graph_r, gy))

        # ── Y-axis labels ─────────────────────────────────────────────────────
        p.setFont(_font(9))
        p.setPen(txt_dim)
        for i in range(5):
            val = lo + (hi - lo) * i / 4
            gy  = graph_t + gh * (1 - i / 4)
            p.drawText(
                QRectF(0, gy - 8, pad_l - 4, 16),
                Qt.AlignRight | Qt.AlignVCenter,
                f"{val:.1f}",
            )

        # ── plot data ─────────────────────────────────────────────────────────
        data = list(self._history)
        n    = len(data)

        if n >= 2:
            step_x = gw / (HISTORY_LEN - 1)

            def px(i: int) -> float:
                return graph_l + (HISTORY_LEN - n + i) * step_x

            def py(v: float) -> float:
                return self._to_y(v, lo, hi, graph_t, graph_b)

            if self._style == GRAPH_BAR:
                bar_w = max(1.0, step_x - 1)
                for i, v in enumerate(data):
                    x  = px(i)
                    y  = py(v)
                    bh = graph_b - y
                    if bh > 0:
                        c = QColor(accent); c.setAlpha(180)
                        p.setPen(Qt.NoPen)
                        p.setBrush(c)
                        p.drawRect(QRectF(x - bar_w / 2, y, bar_w, bh))

            elif self._style == GRAPH_DOTS:
                p.setPen(Qt.NoPen)
                p.setBrush(accent)
                for i, v in enumerate(data):
                    p.drawEllipse(QPointF(px(i), py(v)), 2.5, 2.5)

            elif self._style == GRAPH_STEP:
                pen = QPen(accent, 1.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
                p.setPen(pen)
                p.setBrush(Qt.NoBrush)
                path = QPainterPath()
                path.moveTo(px(0), py(data[0]))
                for i in range(1, n):
                    path.lineTo(px(i), py(data[i - 1]))
                    path.lineTo(px(i), py(data[i]))
                p.drawPath(path)

            elif self._style == GRAPH_FILLED:
                # filled area under curve
                fill_path = QPainterPath()
                fill_path.moveTo(px(0), graph_b)
                fill_path.lineTo(px(0), py(data[0]))
                for i in range(1, n):
                    fill_path.lineTo(px(i), py(data[i]))
                fill_path.lineTo(px(n - 1), graph_b)
                fill_path.closeSubpath()

                grad = QLinearGradient(0, graph_t, 0, graph_b)
                c_top = QColor(accent); c_top.setAlpha(120)
                c_bot = QColor(accent); c_bot.setAlpha(10)
                grad.setColorAt(0, c_top)
                grad.setColorAt(1, c_bot)
                p.setPen(Qt.NoPen)
                p.setBrush(grad)
                p.drawPath(fill_path)

                # line on top
                line_path = QPainterPath()
                line_path.moveTo(px(0), py(data[0]))
                for i in range(1, n):
                    line_path.lineTo(px(i), py(data[i]))
                p.setPen(QPen(accent, 1.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.setBrush(Qt.NoBrush)
                p.drawPath(line_path)

            else:  # GRAPH_LINE (default)
                path = QPainterPath()
                path.moveTo(px(0), py(data[0]))
                for i in range(1, n):
                    path.lineTo(px(i), py(data[i]))
                p.setPen(QPen(accent, 1.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.setBrush(Qt.NoBrush)
                p.drawPath(path)

                # glowing dot at latest point
                lx, ly = px(n - 1), py(data[-1])
                glow = QColor(accent); glow.setAlpha(40)
                p.setPen(Qt.NoPen)
                p.setBrush(glow)
                p.drawEllipse(QPointF(lx, ly), 7, 7)
                p.setBrush(accent)
                p.drawEllipse(QPointF(lx, ly), 3, 3)

        # ── border ────────────────────────────────────────────────────────────
        p.setPen(QPen(mid, 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(graph_l, graph_t, gw, gh), 4, 4)

        # ── current value (bottom centre) ─────────────────────────────────────
        val_str  = self._fmt.format(self._current)
        warn_col = QColor(th.get("warn", "#e06030"))
        val_col  = warn_col if is_warn else txt_bright

        p.setFont(_font(18, bold=True))
        p.setPen(val_col)
        p.drawText(
            QRectF(graph_l, graph_b + 4, gw * 0.55, pad_b - 4),
            Qt.AlignLeft | Qt.AlignVCenter,
            val_str,
        )

        # unit
        p.setFont(_font(10))
        p.setPen(txt_dim)
        p.drawText(
            QRectF(graph_l + gw * 0.55, graph_b + 4, gw * 0.25, pad_b - 4),
            Qt.AlignLeft | Qt.AlignVCenter,
            self._unit,
        )

        # warn triangle
        if is_warn:
            p.setFont(_font(12, bold=True))
            p.setPen(warn_col)
            p.drawText(
                QRectF(graph_r - 20, graph_b + 4, 20, pad_b - 4),
                Qt.AlignCenter,
                "▲",
            )


# ─────────────────────────────────────────────────────────────────────────────
#  NavDataWidget
# ─────────────────────────────────────────────────────────────────────────────

class NavDataWidgetGraph(DashboardWidget):
    WIDGET_TYPE   = "Nav Data Graph"
    DEFAULT_SIZE  = "2x2"
    ALLOWED_SIZES = ["1x2", "2x1", "2x2", "3x2"]

    # maps dropdown index → field tuple index
    _FIELD_KEYS: list[str] = []

    def __init__(self, parent: QWidget | None = None) -> None:
        self._fields: list[tuple] = []
        self._active_idx = 0
        super().__init__("CORNERING DATA", parent)

    def _setup_content(self, parent: QWidget) -> None:
        self._fields = _build_nav_fields(loadded._state) if loadded._state else []

        outer = QVBoxLayout(parent)
        outer.setContentsMargins(6, 4, 6, 4)
        outer.setSpacing(4)

        # ── top controls row ──────────────────────────────────────────────────
        ctrl = QWidget()
        cl   = QHBoxLayout(ctrl)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(6)

        # dropdown — field selector
        self._dd = QComboBox()
        self._dd.setObjectName("SzBadge")
        for key, label, unit, *_ in self._fields:
            self._dd.addItem(f"{label}  [{unit}]")
        self._dd.currentIndexChanged.connect(self._on_field_change)
        cl.addWidget(self._dd, 1)

        # style label
        lbl_style = QLabel("STYLE")
        lbl_style.setFont(_font(8, bold=True))
        lbl_style.setStyleSheet("color: #2a3460; background: transparent;")
        cl.addWidget(lbl_style)

        # slider — graph style
        self._slider = QSlider(Qt.Horizontal)
        self._slider.setMinimum(0)
        self._slider.setMaximum(len(GRAPH_STYLES) - 1)
        self._slider.setValue(0)
        self._slider.setFixedWidth(80)
        self._slider.setToolTip("Graph style")
        self._slider.valueChanged.connect(self._on_style_change)
        cl.addWidget(self._slider)

        # style name badge
        self._style_lbl = QLabel(GRAPH_STYLES[0])
        self._style_lbl.setFont(_font(8, bold=True))
        self._style_lbl.setFixedWidth(38)
        self._style_lbl.setAlignment(Qt.AlignCenter)
        self._style_lbl.setStyleSheet("color: #00c8e0; background: transparent;")
        cl.addWidget(self._style_lbl)

        outer.addWidget(ctrl)

        # ── graph ─────────────────────────────────────────────────────────────
        self._graph = _GraphView()
        outer.addWidget(self._graph, 1)

        # initialise graph with first field
        self._apply_field(0)

    # ── slots ─────────────────────────────────────────────────────────────────

    def _on_field_change(self, idx: int) -> None:
        self._active_idx = idx
        self._apply_field(idx)

    def _on_style_change(self, val: int) -> None:
        self._graph.set_style(val)
        self._style_lbl.setText(GRAPH_STYLES[val])

    def _apply_field(self, idx: int) -> None:
        if not self._fields or idx >= len(self._fields):
            return
        key, label, unit, fmt, warn_fn, y_min, y_max = self._fields[idx]
        self._graph.configure(label, unit, fmt, warn_fn, y_min, y_max)

    # ── data ──────────────────────────────────────────────────────────────────

    def onData(self, data: dict) -> None:
        if not self._fields:
            return
        key = self._fields[self._active_idx][0]
        v   = data.get(key)
        if v is not None:
            self._graph.push(float(v))