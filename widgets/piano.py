"""
piano_widget.py
Playable piano keyboard dashboard widget.

• 2 octaves of keys (C3–B4), white + black keys drawn via QPainter
• Click or keyboard shortcuts to play notes
• Sound synthesis via QSoundEffect-free approach: generates sine wave
  PCM via QAudioSink (PySide6 multimedia)
• Theme-aware: accent color highlights active keys
• Shows note name + octave on press
• Sustain pedal toggle button
"""

import math
import struct

from PySide6.QtCore import (
    QBuffer, QByteArray, QIODevice, QTimer, Qt,
)
from PySide6.QtGui import (
    QColor, QFont, QFontMetrics, QKeyEvent, QMouseEvent, QPainter,
    QPainterPath, QPen,
)
from PySide6.QtMultimedia import QAudio, QAudioFormat, QAudioSink
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QSizePolicy,
    QVBoxLayout, QWidget,
)

from dashboard import DashboardWidget
from theme import current_theme


# ─────────────────────────────────────────────────────────────────────────────
#  Note definitions  (2 octaves: C3 → B4)
# ─────────────────────────────────────────────────────────────────────────────

_NOTES = [
    ("C",  3, False), ("C#", 3, True),  ("D",  3, False), ("D#", 3, True),
    ("E",  3, False), ("F",  3, False), ("F#", 3, True),  ("G",  3, False),
    ("G#", 3, True),  ("A",  3, False), ("A#", 3, True),  ("B",  3, False),
    ("C",  4, False), ("C#", 4, True),  ("D",  4, False), ("D#", 4, True),
    ("E",  4, False), ("F",  4, False), ("F#", 4, True),  ("G",  4, False),
    ("G#", 4, True),  ("A",  4, False), ("A#", 4, True),  ("B",  4, False),
]

# keyboard shortcuts for white keys (left hand + right hand rows)
_KEY_MAP = {
    Qt.Key_A: 0,  Qt.Key_S: 2,  Qt.Key_D: 4,  Qt.Key_F: 5,
    Qt.Key_G: 7,  Qt.Key_H: 9,  Qt.Key_J: 11, Qt.Key_K: 12,
    Qt.Key_L: 14,
    Qt.Key_W: 1,  Qt.Key_E: 3,  Qt.Key_T: 6,  Qt.Key_Y: 8,
    Qt.Key_U: 10, Qt.Key_O: 13, Qt.Key_P: 15,
}

_SAMPLE_RATE = 22050
_CHANNELS    = 1
_SAMPLE_BITS = 16


def _note_freq(name: str, octave: int) -> float:
    semitone = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4,
                "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9,
                "A#": 10, "B": 11}[name]
    midi = (octave + 1) * 12 + semitone
    return 440.0 * (2 ** ((midi - 69) / 12.0))


def _make_sine(freq: float, duration_ms: int,
               attack_ms: int = 12, release_ms: int = 80) -> QByteArray:
    """Generate a mono 16-bit PCM sine wave with attack/release envelope."""
    n_samples = int(_SAMPLE_RATE * duration_ms / 1000)
    attack_n  = int(_SAMPLE_RATE * attack_ms  / 1000)
    release_n = int(_SAMPLE_RATE * release_ms / 1000)
    buf = QByteArray()
    omega = 2 * math.pi * freq / _SAMPLE_RATE
    for i in range(n_samples):
        env = 1.0
        if i < attack_n:
            env = i / attack_n
        elif i > n_samples - release_n:
            env = (n_samples - i) / release_n
        sample = int(env * 0.45 * 32767 * math.sin(omega * i))
        buf.append(struct.pack("<h", sample))
    return buf


# ─────────────────────────────────────────────────────────────────────────────
#  _PianoKeys  — the drawable/clickable keyboard
# ─────────────────────────────────────────────────────────────────────────────

class _PianoKeys(QWidget):
    WHITE_NOTES = [n for n in _NOTES if not n[2]]
    BLACK_NOTES = [n for n in _NOTES if n[2]]

    # map note index → white key index for positioning black keys
    _BLACK_POS = {1: 0, 3: 1, 6: 3, 8: 4, 10: 5,
                  13: 7, 15: 8, 18: 10, 20: 11, 22: 12}

    def __init__(self) -> None:
        super().__init__()
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(200, 60)
        self.setFocusPolicy(Qt.StrongFocus)

        self._active: set[int] = set()      # indices into _NOTES
        self._sustain           = False
        self._sustained: set[int] = set()

        # audio
        fmt = QAudioFormat()
        fmt.setSampleRate(_SAMPLE_RATE)
        fmt.setChannelCount(_CHANNELS)
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        self._sinks:   dict[int, QAudioSink] = {}
        self._buffers: dict[int, QBuffer]    = {}
        self._fmt = fmt

        # release timer
        self._rel_timer = QTimer(self)
        self._rel_timer.timeout.connect(self._cleanup_finished)
        self._rel_timer.start(200)

        # callbacks
        self.on_note_on:  object = None
        self.on_note_off: object = None

    # ── public ────────────────────────────────────────────────────────────────

    def set_sustain(self, on: bool) -> None:
        self._sustain = on
        if not on:
            # release all sustained keys not currently held
            for idx in list(self._sustained - self._active):
                self._stop_note(idx)
            self._sustained.clear()
        self.update()

    # ── audio ─────────────────────────────────────────────────────────────────

    def _play_note(self, idx: int) -> None:
        if idx in self._active:
            return
        self._active.add(idx)
        if self._sustain:
            self._sustained.add(idx)

        name, octave, _ = _NOTES[idx]
        freq   = _note_freq(name, octave)
        dur    = 1200 if self._sustain else 600
        pcm    = _make_sine(freq, dur)

        buf = QBuffer()
        buf.setData(pcm)
        buf.open(QIODevice.ReadOnly)

        sink = QAudioSink(self._fmt)
        sink.start(buf)

        self._sinks[idx]   = sink
        self._buffers[idx] = buf

        if self.on_note_on:
            self.on_note_on(name, octave)
        self.update()

    def _stop_note(self, idx: int) -> None:
        self._active.discard(idx)
        if idx in self._sinks:
            self._sinks[idx].stop()
            del self._sinks[idx]
        if idx in self._buffers:
            self._buffers[idx].close()
            del self._buffers[idx]
        name, octave, _ = _NOTES[idx]
        if self.on_note_off:
            self.on_note_off(name, octave)
        self.update()

    def _cleanup_finished(self) -> None:
        for idx in list(self._sinks):
            sink = self._sinks.get(idx)
            # Use QAudio.State.IdleState instead of trying to get it from the sink instance
            if sink and sink.state() == QAudio.State.IdleState:
                if idx not in self._sustained:
                    self._stop_note(idx)

    # ── geometry ──────────────────────────────────────────────────────────────

    def _white_count(self) -> int:
        return sum(1 for _, _, b in _NOTES if not b)

    def _key_rects(self):
        """Returns list of (idx, QRectF, is_black)."""
        w, h   = self.width(), self.height()
        nw     = self._white_count()
        kw     = w / nw
        kh     = h
        bw     = kw * 0.58
        bh     = kh * 0.60
        rects  = []
        wi     = 0
        for idx, (name, octave, is_black) in enumerate(_NOTES):
            if not is_black:
                x = wi * kw
                from PySide6.QtCore import QRectF
                rects.append((idx, QRectF(x, 0, kw - 1, kh - 1), False))
                wi += 1
            else:
                bpos = self._BLACK_POS.get(idx)
                if bpos is not None:
                    x = (bpos + 1) * kw - bw / 2
                    from PySide6.QtCore import QRectF
                    rects.append((idx, QRectF(x, 0, bw, bh), True))
        return rects

    def _hit_test(self, x: float, y: float) -> int | None:
        """Returns note index hit, preferring black keys."""
        rects = self._key_rects()
        # black keys on top
        for idx, rect, is_black in reversed(rects):
            if is_black and rect.contains(x, y):
                return idx
        for idx, rect, is_black in rects:
            if not is_black and rect.contains(x, y):
                return idx
        return None

    # ── paint ─────────────────────────────────────────────────────────────────

    def paintEvent(self, _) -> None:
        th  = current_theme()
        p   = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        accent     = QColor(th.get("accent",      "#00c8e0"))
        accent_dim = QColor(th.get("accent_dim",  "#004860"))
        bg_deep    = QColor(th.get("bg_deep",     "#06080f"))
        border_mid = QColor(th.get("border_mid",  "#1e2440"))
        ok_col     = QColor(th.get("ok",          "#00c0a0"))
        warn_col   = QColor(th.get("warn",        "#e06030"))

        white_key  = QColor("#e8eef4")
        white_act  = accent
        black_key  = QColor("#111520")
        black_act  = accent_dim

        rects = self._key_rects()

        # draw white keys first, then black on top
        for layer in (False, True):
            for idx, rect, is_black in rects:
                if is_black != layer:
                    continue
                active = idx in self._active or idx in self._sustained

                if is_black:
                    fill = black_act if active else black_key
                    p.setBrush(fill)
                    p.setPen(QPen(border_mid, 0.8))
                    path = QPainterPath()
                    path.addRoundedRect(rect, 3, 3)
                    p.drawPath(path)
                    if active:
                        p.setPen(QPen(accent, 1.5))
                        p.setBrush(Qt.NoBrush)
                        p.drawPath(path)
                else:
                    fill = white_act if active else white_key
                    p.setBrush(fill)
                    p.setPen(QPen(border_mid, 0.8))
                    path = QPainterPath()
                    path.addRoundedRect(rect.adjusted(0, 0, 0, -2), 2, 2)
                    p.drawPath(path)
                    if active:
                        p.setPen(QPen(accent, 1.5))
                        p.setBrush(Qt.NoBrush)
                        p.drawPath(path)

                    # note label on white key bottom
                    name, octave, _ = _NOTES[idx]
                    if name == "C":
                        fs = max(6, int(rect.width() * 0.38))
                        p.setFont(QFont("Courier New", fs, QFont.Bold))
                        p.setPen(QColor(th.get("text_dim", "#2a3460"))
                                 if not active else bg_deep)
                        lbl_rect = rect.adjusted(0, rect.height() * 0.72, 0, -3)
                        p.drawText(lbl_rect, Qt.AlignHCenter | Qt.AlignVCenter,
                                   f"C{octave}")

    # ── mouse ─────────────────────────────────────────────────────────────────

    def mousePressEvent(self, e: QMouseEvent) -> None:
        if e.button() == Qt.LeftButton:
            idx = self._hit_test(e.position().x(), e.position().y())
            if idx is not None:
                self._play_note(idx)

    def mouseReleaseEvent(self, e: QMouseEvent) -> None:
        if e.button() == Qt.LeftButton:
            for idx in list(self._active):
                if idx not in self._sustained:
                    self._stop_note(idx)

    # ── keyboard ──────────────────────────────────────────────────────────────

    def keyPressEvent(self, e: QKeyEvent) -> None:
        if e.isAutoRepeat():
            return
        idx = _KEY_MAP.get(e.key())
        if idx is not None:
            self._play_note(idx)

    def keyReleaseEvent(self, e: QKeyEvent) -> None:
        if e.isAutoRepeat():
            return
        idx = _KEY_MAP.get(e.key())
        if idx is not None and idx not in self._sustained:
            self._stop_note(idx)

    def closeEvent(self, e) -> None:
        self._rel_timer.stop()
        for sink in self._sinks.values():
            sink.stop()
        super().closeEvent(e)


# ─────────────────────────────────────────────────────────────────────────────
#  PianoWidget  — dashboard wrapper
# ─────────────────────────────────────────────────────────────────────────────

class PianoWidget(DashboardWidget):
    WIDGET_TYPE   = "Piano"
    DEFAULT_SIZE  = "4x2"
    ALLOWED_SIZES = ["3x1", "4x2", "5x3", "3x2", "4x3", "8x4", "7x4"]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("PIANO", parent)

    def _setup_content(self, parent: QWidget) -> None:
        outer = QVBoxLayout(parent)
        outer.setContentsMargins(4, 4, 4, 4)
        outer.setSpacing(4)

        # ── info bar ──────────────────────────────────────────────────────────
        info_row = QWidget()
        il = QHBoxLayout(info_row)
        il.setContentsMargins(0, 0, 0, 0)
        il.setSpacing(8)

        self._note_lbl = QLabel("—")
        self._note_lbl.setObjectName("FVal")
        self._note_lbl.setFont(QFont("Courier New", 13, QFont.Bold))
        self._note_lbl.setMinimumWidth(60)
        il.addWidget(self._note_lbl)

        self._kbd_hint = QLabel("A–L = white keys  ·  W E T Y U O P = black keys")
        self._kbd_hint.setObjectName("FName")
        self._kbd_hint.setFont(QFont("Courier New", 7))
        il.addWidget(self._kbd_hint, 1)

        # sustain button
        self._sus_btn = QPushButton("SUSTAIN  OFF")
        self._sus_btn.setObjectName("SzBadge")
        self._sus_btn.setCheckable(True)
        self._sus_btn.setFixedHeight(22)
        self._sus_btn.clicked.connect(self._toggle_sustain)
        il.addWidget(self._sus_btn)

        outer.addWidget(info_row)

        # ── keyboard ──────────────────────────────────────────────────────────
        self._keys = _PianoKeys()
        self._keys.on_note_on  = self._on_note_on
        self._keys.on_note_off = self._on_note_off
        outer.addWidget(self._keys, 1)

    def _toggle_sustain(self, checked: bool) -> None:
        self._keys.set_sustain(checked)
        self._sus_btn.setText("SUSTAIN  ON" if checked else "SUSTAIN  OFF")

    def _on_note_on(self, name: str, octave: int) -> None:
        self._note_lbl.setText(f"{name}{octave}")

    def _on_note_off(self, name: str, octave: int) -> None:
        if not self._keys._active and not self._keys._sustained:
            self._note_lbl.setText("—")

    def onData(self, data: dict) -> None:
        pass   # piano doesn't consume telemetry