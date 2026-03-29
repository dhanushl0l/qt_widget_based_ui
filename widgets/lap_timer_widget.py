"""
lap_timer_widget.py
Marine-style lap and sector timer.

Shows: current lap time, last lap, best lap, S1/S2/S3 sector times,
and a delta bar (ahead / behind personal best).
"""

import loadded
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QGridLayout, QLabel, QVBoxLayout, QWidget

from dashboard import DashboardWidget
from theme import current_theme


# ─────────────────────────────────────────────────────────────────────────────
#  Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _fmt_time(ms: float | None) -> str:
    """Format milliseconds as  M:SS.mmm  or  —  if None."""
    if ms is None or ms < 0:
        return "—"
    mins  = int(ms // 60_000)
    secs  = int((ms % 60_000) // 1_000)
    millis = int(ms % 1_000)
    return f"{mins}:{secs:02d}.{millis:03d}"


def _fmt_delta(ms: float | None) -> str:
    if ms is None:
        return "—"
    sign = "+" if ms >= 0 else "−"
    return f"{sign}{abs(ms) / 1000:.3f}"


# ─────────────────────────────────────────────────────────────────────────────
#  _TimingCell  — label + value pair
# ─────────────────────────────────────────────────────────────────────────────

class _TimingCell(QWidget):
    def __init__(self, label: str, mono: bool = True) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(0)

        lbl = QLabel(label)
        lbl.setFont(QFont("Courier New", 8, QFont.Bold))
        lbl.setObjectName("FName")
        lbl.setAlignment(Qt.AlignCenter)

        self._val = QLabel("—")
        self._val.setAlignment(Qt.AlignCenter)
        self._val.setFont(QFont("Courier New", 13 if mono else 11, QFont.Bold))
        self._val.setObjectName("FVal")

        layout.addWidget(lbl)
        layout.addWidget(self._val)

    def setValue(self, text: str, color: str | None = None) -> None:
        self._val.setText(text)
        if color:
            self._val.setStyleSheet(f"color: {color};")
        else:
            self._val.setStyleSheet("")


# ─────────────────────────────────────────────────────────────────────────────
#  _DeltaBar  — ahead/behind personal best
# ─────────────────────────────────────────────────────────────────────────────

class _DeltaBar(QWidget):
    MAX_DELTA = 5_000   # ±5 s full scale

    def __init__(self) -> None:
        super().__init__()
        self._delta = 0.0
        self.setFixedHeight(20)

    def setDelta(self, ms: float) -> None:
        self._delta = ms
        self.update()

    def paintEvent(self, _) -> None:
        th  = current_theme()
        p   = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        cx   = w / 2
        bar_h = 8
        bar_y = (h - bar_h) / 2

        # track
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(th["bg_cell"]))
        p.drawRoundedRect(QRectF(0, bar_y, w, bar_h), 3, 3)

        # centre line
        p.setBrush(QColor(th["border_mid"]))
        p.drawRect(QRectF(cx - 0.5, bar_y - 2, 1, bar_h + 4))

        ratio = max(-1.0, min(self._delta / self.MAX_DELTA, 1.0))
        if ratio <= 0:
            # ahead (green) — bar grows left from centre
            fill_w = abs(ratio) * cx
            color  = QColor(th["ok"])
            p.setBrush(color)
            p.drawRoundedRect(QRectF(cx - fill_w, bar_y, fill_w, bar_h), 3, 3)
        else:
            # behind (red) — bar grows right from centre
            fill_w = ratio * (w - cx)
            color  = QColor("#e03228")
            p.setBrush(color)
            p.drawRoundedRect(QRectF(cx, bar_y, fill_w, bar_h), 3, 3)

        # delta text
        p.setFont(QFont("Courier New", 8, QFont.Bold))
        p.setPen(color)
        p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter,
                   _fmt_delta(self._delta))


# ─────────────────────────────────────────────────────────────────────────────
#  LapTimerWidget
# ─────────────────────────────────────────────────────────────────────────────

class LapTimerWidget(DashboardWidget):
    WIDGET_TYPE   = "Lap Timer"
    DEFAULT_SIZE  = "2x2"
    ALLOWED_SIZES = ["1x2", "2x2", "3x2"]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("LAP TIMING", parent)

    def _setup_content(self, parent: QWidget) -> None:
        l = QVBoxLayout(parent)
        l.setContentsMargins(4, 4, 4, 4)
        l.setSpacing(4)

        # ── current lap (large) ───────────────────────────────────────────────
        self._current = _TimingCell("CURRENT LAP")
        self._current._val.setFont(QFont("Courier New", 18, QFont.Bold))
        l.addWidget(self._current)

        # ── last / best ───────────────────────────────────────────────────────
        pair = QWidget()
        pg = QGridLayout(pair)
        pg.setContentsMargins(0, 0, 0, 0)
        pg.setSpacing(4)
        self._last  = _TimingCell("LAST LAP")
        self._best  = _TimingCell("BEST LAP")
        pg.addWidget(self._last, 0, 0)
        pg.addWidget(self._best, 0, 1)
        l.addWidget(pair)

        # ── sector times ─────────────────────────────────────────────────────
        sectors = QWidget()
        sg = QGridLayout(sectors)
        sg.setContentsMargins(0, 0, 0, 0)
        sg.setSpacing(4)
        self._s1 = _TimingCell("S1")
        self._s2 = _TimingCell("S2")
        self._s3 = _TimingCell("S3")
        sg.addWidget(self._s1, 0, 0)
        sg.addWidget(self._s2, 0, 1)
        sg.addWidget(self._s3, 0, 2)
        l.addWidget(sectors)

        # ── delta bar ─────────────────────────────────────────────────────────
        self._delta_bar = _DeltaBar()
        l.addWidget(self._delta_bar)
        l.addStretch()

    def onData(self, data: dict) -> None:
        th = current_theme()

        self._current.setValue(_fmt_time(data.get("lap_time_ms")))
        self._last.setValue(_fmt_time(data.get("last_lap_ms")))

        best = data.get("best_lap_ms")
        self._best.setValue(
            _fmt_time(best),
            color=th.get("ok") if best is not None else None,
        )

        self._s1.setValue(_fmt_time(data.get("sector1_ms")))
        self._s2.setValue(_fmt_time(data.get("sector2_ms")))
        self._s3.setValue(_fmt_time(data.get("sector3_ms")))

        delta = data.get("delta_ms")
        if delta is not None:
            self._delta_bar.setDelta(delta)