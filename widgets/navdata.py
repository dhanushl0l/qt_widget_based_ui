import math
from typing import Any

import loadded
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QScrollArea, QSizePolicy,
    QVBoxLayout, QWidget,
)

from dashboard import DashboardWidget
from statemanager import StateManager
from theme import current_theme


# ─────────────────────────────────────────────────────────────────────────────
#  Font helpers  — pixel sizes bypass pt-based DPI scaling and QSS overrides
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
#  _FieldRow  — one data row
# ─────────────────────────────────────────────────────────────────────────────

class _FieldRow(QWidget):
    """
    Marine-panel data row  →   LABEL  ·  VALUE  UNIT  [▲]

    Fonts are set in pixel sizes and colours via per-widget setStyleSheet()
    so neither DPI scaling nor the app QSS can shrink/hide them.
    """

    ROW_H   = 38
    LABEL_W = 92
    UNIT_W  = 46
    WARN_W  = 20

    PX_LABEL = 15
    PX_VALUE = 18
    PX_UNIT  = 13
    PX_WARN  = 14

    # hardcoded neutral colours — visible on any dark dashboard background
    C_LABEL = "#9ca3af"   # muted grey
    C_VALUE = "#e2e8f0"   # near-white
    C_UNIT  = "#6b7280"   # dim grey
    C_WARN  = "#f59e0b"   # amber
    C_WARN_VAL = "#f59e0b"

    def __init__(self, label: str, unit: str, warn_fn: Any = None) -> None:
        super().__init__()
        self.setFixedHeight(self.ROW_H)
        self._warn_fn = warn_fn

        l = QHBoxLayout(self)
        l.setContentsMargins(10, 0, 10, 0)
        l.setSpacing(6)

        # label
        self._lbl = QLabel(label)
        self._lbl.setFixedWidth(self.LABEL_W)
        self._lbl.setFont(_font(self.PX_LABEL, bold=True))
        self._lbl.setStyleSheet(_style(self.C_LABEL))

        # elastic spacer
        sp = QWidget()
        sp.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        sp.setAttribute(Qt.WA_TransparentForMouseEvents)

        # value
        self._val = QLabel("—")
        self._val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self._val.setMinimumWidth(80)
        self._val.setFont(_font(self.PX_VALUE, bold=True))
        self._val.setStyleSheet(_style(self.C_VALUE))

        # unit
        self._unt = QLabel(unit)
        self._unt.setFixedWidth(self.UNIT_W)
        self._unt.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self._unt.setFont(_font(self.PX_UNIT))
        self._unt.setStyleSheet(_style(self.C_UNIT))

        # warning glyph
        self._warn = QLabel("▲")
        self._warn.setFixedWidth(self.WARN_W)
        self._warn.setAlignment(Qt.AlignCenter)
        self._warn.setFont(_font(self.PX_WARN, bold=True))
        self._warn.setStyleSheet(_style(self.C_WARN))
        self._warn.setVisible(False)

        l.addWidget(self._lbl)
        l.addWidget(sp)
        l.addWidget(self._val)
        l.addWidget(self._unt)
        l.addWidget(self._warn)

    def setValue(self, text: str, raw: Any = None) -> None:
        self._val.setText(text)
        is_warn = bool(self._warn_fn and raw is not None and self._warn_fn(raw))
        self._warn.setVisible(is_warn)
        c = self.C_WARN_VAL if is_warn else self.C_VALUE
        self._val.setStyleSheet(_style(c))

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        # thin bottom separator
        p = QPainter(self)
        p.setPen(QPen(QColor("#1e2330"), 1))
        p.drawLine(0, self.height() - 1, self.width(), self.height() - 1)


# ─────────────────────────────────────────────────────────────────────────────
#  _CompassMini
# ─────────────────────────────────────────────────────────────────────────────

class _CompassMini(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._heading = 0.0
        self.setFixedHeight(76)

    def setHeading(self, deg: float) -> None:
        self._heading = deg % 360
        self.update()

    def paintEvent(self, _) -> None:
        th = current_theme()
        p  = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        R    = min(h / 2, 32) - 3
        cx   = R + 12
        cy   = h / 2

        # bezel fill + ring
        p.setPen(QPen(QColor(th["border_mid"]), 1.2))
        p.setBrush(QColor(th["bg_deep"]))
        p.drawEllipse(QPointF(cx, cy), R, R)

        # cardinal labels
        for deg, lbl in [(0, "N"), (90, "E"), (180, "S"), (270, "W")]:
            a  = math.radians(deg - self._heading - 90)
            tx = cx + (R - 11) * math.cos(a)
            ty = cy + (R - 11) * math.sin(a)
            p.setPen(QColor("#f59e0b") if lbl == "N" else QColor("#9ca3af"))
            p.setFont(_font(11, bold=True))
            p.drawText(QRectF(tx - 7, ty - 7, 14, 14), Qt.AlignCenter, lbl)

        # needle: green = fwd, amber = aft
        a  = math.radians(-90)
        pl = R - 5
        p.setPen(QPen(QColor(th["ok"]),   2.5, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(cx, cy),
                   QPointF(cx + pl * math.cos(a), cy + pl * math.sin(a)))
        p.setPen(QPen(QColor(th["warn"]), 2.5, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(cx, cy),
                   QPointF(cx + pl * math.cos(a + math.pi),
                           cy + pl * math.sin(a + math.pi)))

        # pivot
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#9ca3af"))
        p.drawEllipse(QPointF(cx, cy), 3, 3)

        # heading value
        text_x = cx + R + 14
        p.setFont(_font(22, bold=True))
        p.setPen(QColor(th.get("accent", "#60a5fa")))
        p.drawText(
            QRectF(text_x, cy - 18, w - text_x - 4, 36),
            Qt.AlignVCenter | Qt.AlignLeft,
            f"{self._heading:.1f}°",
        )

        # "HDG" sub-label
        p.setFont(_font(11))
        p.setPen(QColor("#6b7280"))
        p.drawText(
            QRectF(text_x, cy + 12, w - text_x - 4, 16),
            Qt.AlignVCenter | Qt.AlignLeft,
            "HDG",
        )


# ─────────────────────────────────────────────────────────────────────────────
#  Field definitions
# ─────────────────────────────────────────────────────────────────────────────

def _build_nav_fields(state: StateManager) -> list[tuple]:
    fog = float(state.get("alerts", "fog_threshold_pct",   default=60.0))
    g   = float(state.get("alerts", "g_force_threshold_g", default=1.8))
    yaw = float(state.get("alerts", "yaw_rate_threshold",  default=35.0))
    return [
        # data_key     label       unit    fmt       warn_fn
        ("latitude",   "LAT",      "°N",   "{:.5f}", None),
        ("longitude",  "LON",      "°E",   "{:.5f}", None),
        ("direction",  "HDG",      "°",    "{:.1f}", None),
        ("fog",        "FOG",      "%",    "{:.1f}", lambda v: v > fog),
        ("doppler",    "DOPPLER",  "km/h", "{:.1f}", None),
        ("g_force",    "G-FORCE",  "g",    "{:.2f}", lambda v: v > g),
        ("yaw_rate",   "YAW",      "°/s",  "{:.1f}", lambda v: abs(v) > yaw),
    ]


# ─────────────────────────────────────────────────────────────────────────────
#  NavDataWidget
# ─────────────────────────────────────────────────────────────────────────────

class NavDataWidget(DashboardWidget):
    WIDGET_TYPE   = "Nav Data"
    DEFAULT_SIZE  = "2x2"
    ALLOWED_SIZES = ["1x2", "2x1", "2x2", "3x2"]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("CORNERING DATA", parent)

    def _setup_content(self, parent: QWidget) -> None:
        outer = QVBoxLayout(parent)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ── scrollable rows ───────────────────────────────────────────────────
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
        )

        inner = QWidget()
        inner.setStyleSheet("background: transparent;")
        row_layout = QVBoxLayout(inner)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(0)

        self._rows: dict[str, tuple] = {}
        fields = _build_nav_fields(loadded._state) if loadded._state else []
        for key, label, unit, fmt, warn_fn in fields:
            row = _FieldRow(label, unit, warn_fn)
            row_layout.addWidget(row)
            self._rows[key] = (row, fmt)

        row_layout.addStretch()
        scroll.setWidget(inner)
        outer.addWidget(scroll, stretch=1)

        # ── separator ─────────────────────────────────────────────────────────
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setFixedHeight(1)
        sep.setStyleSheet("background: #1e2330; border: none;")
        outer.addWidget(sep)

        # ── compass pinned at bottom ──────────────────────────────────────────
        self._compass = _CompassMini()
        outer.addWidget(self._compass)

    def onData(self, data: dict) -> None:
        for key, (row, fmt) in self._rows.items():
            v = data.get(key)
            if v is not None:
                row.setValue(fmt.format(v), v)
        self._compass.setHeading(data.get("direction", 0))