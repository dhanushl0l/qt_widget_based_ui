from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget
import config

class Footer(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent); self.setFixedHeight(22)
        self.setObjectName("Footer")
        self.setAttribute(Qt.WA_StyledBackground, True)
        l = QHBoxLayout(self); l.setContentsMargins(14, 0, 14, 0)
        self._lbl = QLabel()
        self._lbl.setObjectName("FooterLbl"); l.addWidget(self._lbl)
        self._update_label()

    def _update_label(self) -> None:
        self._lbl.setText(
            f"GRID {config.GRID_COLS}×{config.GRID_ROWS}  ·  DRAG TITLE BAR TO MOVE  ·  "
            "SIZE BADGE TO RESIZE  ·  DBL-CLICK TAB TO RENAME  ·  "
            "CONTAINER: PAGED SUB-GRID  ·  state.yaml / themes.yaml")