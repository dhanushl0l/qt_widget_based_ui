from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QMouseEvent, QResizeEvent
from PySide6.QtWidgets import (
    QFrame,
    QLineEdit,
    QPushButton,
    QWidget,
)


class ContainerPageTab(QWidget):
    activated       = Signal(int)
    name_changed    = Signal(int, str)
    close_requested = Signal(int)

    TAB_H       = 32
    PAD_LEFT    = 12
    PAD_RIGHT   = 28   # room for the ✕ button
    CLOSE_SIZE  = 16
    CLOSE_RIGHT = 8    # distance from right edge

    def __init__(self, index: int, name: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._index  = index
        self._name   = name
        self._active = False

        self.setObjectName("CtnPageTab")
        self.setFixedHeight(self.TAB_H)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_StyledBackground, True)

        # ── main label button — fills entire tab ─────────────────────────────
        self._lbl = QPushButton(name, self)
        self._lbl.setObjectName("CtnTabLabel")
        self._lbl.setFlat(True)
        self._lbl.setCursor(Qt.PointingHandCursor)
        # No inline stylesheet — all colours/radii/padding come from the
        # application-level QSS via the "CtnTabLabel" object name, so the
        # widget automatically picks up whatever theme is active.

        self._lbl.clicked.connect(lambda: self.activated.emit(self._index))
        self._lbl.mouseDoubleClickEvent = self._on_lbl_dbl_click  # type: ignore

        # ── inline rename editor ──────────────────────────────────────────────
        self._edit = QLineEdit(name, self)
        self._edit.setObjectName("CtnTabEdit")
        self._edit.setVisible(False)
        self._edit.returnPressed.connect(self._commit)
        self._edit.focusOutEvent = lambda e: (self._commit(), None)[1]  # type: ignore

        # ── close button ──────────────────────────────────────────────────────
        self._x = QPushButton("✕", self)
        self._x.setObjectName("CtnTabClose")
        self._x.setFixedSize(self.CLOSE_SIZE, self.CLOSE_SIZE)
        self._x.setCursor(Qt.PointingHandCursor)
        self._x.clicked.connect(lambda: self.close_requested.emit(self._index))
        self._x.raise_()

        self._update()

    # ── public API ────────────────────────────────────────────────────────────

    def set_index(self, i: int) -> None:
        self._index = i

    def set_active(self, a: bool) -> None:
        self._active = a
        self._update()

    def get_name(self) -> str:
        return self._name

    def set_name(self, n: str) -> None:
        self._name = n
        self._lbl.setText(n)
        self._resize()

    def show_controls(self, show: bool) -> None:
        self._x.setVisible(show)

    # ── internals ─────────────────────────────────────────────────────────────

    def _update(self) -> None:
        for w in (self, self._lbl):
            w.setProperty("active", self._active)
            w.style().unpolish(w)
            w.style().polish(w)
        self._resize()

    def _resize(self) -> None:
        fm = self._lbl.fontMetrics()
        text_w = fm.horizontalAdvance(self._name)
        total  = self.PAD_LEFT + text_w + self.PAD_RIGHT + self.CLOSE_SIZE + self.CLOSE_RIGHT
        self.setFixedWidth(max(80, total))

    def _place_overlays(self) -> None:
        w, h = self.width(), self.height()
        # _lbl fills the whole tab
        self._lbl.setGeometry(0, 0, w, h)
        # ✕ sits on the right, vertically centred
        cy = (h - self.CLOSE_SIZE) // 2
        self._x.move(w - self.CLOSE_RIGHT - self.CLOSE_SIZE, cy)
        # rename editor: same insets as the label text
        self._edit.setGeometry(
            self.PAD_LEFT,
            (h - 20) // 2,
            w - self.PAD_LEFT - self.PAD_RIGHT,
            20,
        )

    # ── Qt events ─────────────────────────────────────────────────────────────

    def resizeEvent(self, e: QResizeEvent) -> None:
        super().resizeEvent(e)
        self._place_overlays()

    def _on_lbl_dbl_click(self, e: QMouseEvent) -> None:
        if e.button() == Qt.LeftButton:
            self._start_rename()

    # ── rename ────────────────────────────────────────────────────────────────

    def _start_rename(self) -> None:
        self._lbl.setVisible(False)
        self._edit.setText(self._name)
        self._edit.setVisible(True)
        self._edit.selectAll()
        self._edit.setFocus()

    def _commit(self) -> None:
        raw = self._edit.text().strip()
        if raw:
            self._name = raw[:16].upper()
        self._lbl.setText(self._name)
        self._lbl.setVisible(True)
        self._edit.setVisible(False)
        self.name_changed.emit(self._index, self._name)
        self._resize()