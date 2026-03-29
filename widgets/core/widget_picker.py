import math
from PySide6.QtCore import QEasingCurve, QMimeData, QPoint, QPropertyAnimation, Qt, Signal
from PySide6.QtGui import QDrag, QMouseEvent
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QLabel, QScrollArea, QVBoxLayout, QWidget
)

from lib import WIDGET_ICONS, WIDGET_REGISTRY

class _PickerCard(QFrame):
    clicked_type = Signal(str)

    def __init__(self, wtype: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._wtype = wtype
        self.setObjectName("PickerCard")
        self.setFixedSize(116, 70)
        self.setCursor(Qt.OpenHandCursor)
        l = QVBoxLayout(self); l.setContentsMargins(6, 5, 6, 4); l.setSpacing(2)
        icon_lbl = QLabel(WIDGET_ICONS.get(wtype, "◻")); icon_lbl.setObjectName("CardIcon"); icon_lbl.setAlignment(Qt.AlignCenter)
        name_lbl = QLabel(wtype);                         name_lbl.setObjectName("CardName"); name_lbl.setAlignment(Qt.AlignCenter)
        hint     = QLabel("drag · click");                hint.setObjectName("CardHint");     hint.setAlignment(Qt.AlignCenter)
        l.addWidget(icon_lbl); l.addWidget(name_lbl); l.addWidget(hint)

    def mousePressEvent(self, e: QMouseEvent) -> None:
        if e.button() != Qt.LeftButton: return
        drag = QDrag(self); mime = QMimeData()
        cls  = WIDGET_REGISTRY[self._wtype]
        mime.setText(f"{self._wtype}:{getattr(cls, 'DEFAULT_SIZE', '2x2')}")
        drag.setMimeData(mime); drag.setPixmap(self.grab())
        drag.setHotSpot(QPoint(self.width() // 2, self.height() // 2))
        if drag.exec(Qt.CopyAction) == Qt.IgnoreAction:
            self.clicked_type.emit(self._wtype)


class PickerPanel(QWidget):
    add_requested = Signal(str)
    COLLAPSED = 0

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("PickerPanel")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._expanded  = False
        self._wtypes    = list(WIDGET_REGISTRY.keys())
        self._cards: list[_PickerCard] = []

        # outer layout owns self — only created once
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll.setFrameShape(QFrame.NoFrame)
        self._scroll.setStyleSheet(
            "QScrollArea,QScrollArea>QWidget>QWidget{background:transparent;border:none}"
        )

        self._inner = QWidget()
        self._grid  = QGridLayout(self._inner)
        self._grid.setContentsMargins(14, 8, 14, 8)
        self._grid.setSpacing(8)

        for wtype in self._wtypes:
            card = _PickerCard(wtype)
            card.clicked_type.connect(self.add_requested.emit)
            self._cards.append(card)

        self._last_cols = 0
        self._place_cards(self._calc_cols())

        self._scroll.setWidget(self._inner)
        outer.addWidget(self._scroll)

        self.setMaximumHeight(self.COLLAPSED)
        self._anim = QPropertyAnimation(self, b"maximumHeight", self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

    def _calc_cols(self) -> int:
        w = self.width() if self.width() > 0 else 1200
        return max(1, w // (116 + 8))

    def _place_cards(self, cols: int) -> None:
        if cols == self._last_cols:
            return
        # remove all from grid without deleting widgets
        while self._grid.count():
            self._grid.takeAt(0)
        for i, card in enumerate(self._cards):
            self._grid.addWidget(card, i // cols, i % cols)
        self._last_cols = cols

    def _expanded_h(self) -> int:
        rows = math.ceil(len(self._cards) / max(1, self._last_cols))
        return min(rows, 3) * (70 + 8) + 16

    def toggle(self) -> None:
        target = self._expanded_h() if not self._expanded else self.COLLAPSED
        self._anim.stop()
        self._anim.setStartValue(self.maximumHeight())
        self._anim.setEndValue(target)
        self._anim.start()
        self._expanded = not self._expanded

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        self._place_cards(self._calc_cols())
        if self._expanded:
            self.setMaximumHeight(self._expanded_h())