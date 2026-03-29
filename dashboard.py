
import math
from typing import Any
from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from config import SIZE_CYCLE, SIZES


class DashboardWidget(QFrame):
    removed        = Signal(object)
    resize_clicked = Signal(object)
    drag_started   = Signal(object, QPoint)

    WIDGET_TYPE:   str       = "Base"
    DEFAULT_SIZE:  str       = "2x2"
    ALLOWED_SIZES: list[str] = SIZE_CYCLE

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.title    = title
        self._sz_key  = self.DEFAULT_SIZE
        self._locked  = False
        self.setObjectName("DashboardWidget")
        self._build_chrome()

    def _build_chrome(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self._bar = QWidget()
        self._bar.setFixedHeight(28)
        self._bar.setObjectName("TitleBar")
        bl = QHBoxLayout(self._bar)
        bl.setContentsMargins(8, 0, 4, 0)
        bl.setSpacing(4)

        self._grip      = QLabel("⠿");       self._grip.setObjectName("GripDots")
        self._title_lbl = QLabel(self.title); self._title_lbl.setObjectName("TitleLabel")
        bl.addWidget(self._grip)
        bl.addWidget(self._title_lbl)
        bl.addStretch()

        self._sz_badge = QPushButton(self._sz_key)
        self._sz_badge.setFixedSize(42, 22)
        self._sz_badge.setObjectName("SzBadge")
        self._sz_badge.clicked.connect(lambda: self.resize_clicked.emit(self))
        bl.addWidget(self._sz_badge)

        # Live dot kept in DOM but hidden via stylesheet (max-width: 0)
        self._live_dot = QLabel("●")
        self._live_dot.setObjectName("LiveDot")
        bl.addWidget(self._live_dot)

        self._close_btn = QPushButton("✕")
        self._close_btn.setFixedSize(24, 24)
        self._close_btn.setObjectName("CloseBtn")
        self._close_btn.clicked.connect(lambda: self.removed.emit(self))
        bl.addWidget(self._close_btn)

        outer.addWidget(self._bar)

        div = QFrame()
        div.setFrameShape(QFrame.HLine)
        div.setObjectName("WDivider")
        outer.addWidget(div)

        self._content = QWidget()
        self._content.setObjectName("WContent")
        self._content.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        outer.addWidget(self._content, 1)
        self._setup_content(self._content)

    def apply_size_key(self, key: str) -> None:
        self._sz_key = key
        self._sz_badge.setText(key)

    def apply_pixel_size(self, w: int, h: int) -> None:
        self.setFixedSize(w, h)

    def get_grid_size(self) -> tuple[int, int]:
        return SIZES[self._sz_key]

    # No-op: live dot is always hidden via stylesheet
    def set_live(self, active: bool) -> None:
        pass

    def set_locked(self, locked: bool) -> None:
        self._locked = locked
        self._grip.setVisible(not locked)
        self._sz_badge.setEnabled(not locked)
        self._sz_badge.setVisible(not locked)
        self._close_btn.setEnabled(not locked)
        self._close_btn.setVisible(not locked)

    def _setup_content(self, parent: QWidget) -> None:
        pass

    def onData(self, data: dict) -> None:
        pass

    def mousePressEvent(self, e: QMouseEvent) -> None:
        if not self._locked and e.button() == Qt.LeftButton:
            if self._bar.geometry().contains(e.position().toPoint()):
                self.drag_started.emit(self, e.globalPosition().toPoint())
                e.accept()
                return
        super().mousePressEvent(e)