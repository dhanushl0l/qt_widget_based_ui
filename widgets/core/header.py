from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QSizePolicy, QWidget, QVBoxLayout
)

from readdata import TcpDataThread

HEADER_H = 82   # total header height — keep in sync with theme.py


class HeaderBar(QWidget):
    add_clicked   = Signal()
    lock_toggled  = Signal(bool)
    theme_changed = Signal()

    _TICKER_STRIDE = 5

    def __init__(self, thread: TcpDataThread, themes,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(HEADER_H)
        self.setObjectName("HeaderBar")
        self._locked       = False
        self._ticker_count = 0
        self._themes       = themes
        self.setAttribute(Qt.WA_StyledBackground, True)

        # ── Root horizontal layout ────────────────────────────────────────────
        # Top padding = 14px gives breathing room above all items.
        # Bottom = 0 so buttons and tabs can touch the bottom border.
        root = QHBoxLayout(self)
        root.setContentsMargins(16, 14, 12, 0)
        root.setSpacing(8)

        # ── Left: logo / title / sub ──────────────────────────────────────────
        title = QLabel("CORNERING SYSTEM"); title.setObjectName("AppName")
        sub   = QLabel("v10");             sub.setObjectName("AppSub")
        for w in (title, sub):
            root.addWidget(w)
        root.addSpacing(8)

        # ── Middle: tab-strip placeholder ─────────────────────────────────────
        self._tab_ph = QWidget()
        self._tab_ph.setObjectName("TabPlaceholder")
        self._tab_ph.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        root.addWidget(self._tab_ph, 1)

        # ── Right: ticker + live badge ─────────────────────────────────────────
        self._ticker = QLabel("—"); self._ticker.setObjectName("Ticker")
        root.addWidget(self._ticker)
        root.addSpacing(12)

        self._badge = QLabel("● LIVE"); self._badge.setObjectName("LiveBadge")
        root.addWidget(self._badge)
        root.addSpacing(8)

        # ── Right: action buttons — bottom-anchored, NO gap at bottom ─────────
        #   stretch above button pushes it flush to the bottom border.
        for attr, obj, label in (
            ("_theme_btn", "ThemeBtn", f"◑  {themes.active_name}"),
            ("_lock_btn",  "LockBtn",  "EDIT"),
            ("_add_btn",   "AddBtn",   "ADD"),
        ):
            btn = QPushButton(label)
            btn.setObjectName(obj)
            setattr(self, attr, btn)

            wrap = QWidget()
            wrap.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
            vl = QVBoxLayout(wrap)
            vl.setContentsMargins(0, 0, 0, 0)
            vl.setSpacing(0)
            vl.addStretch(1)      # all spare space above → button sits at bottom
            vl.addWidget(btn)     # button touches bottom border, no gap
            root.addWidget(wrap)

        self._theme_btn.clicked.connect(self._on_theme)
        self._lock_btn.clicked.connect(self._toggle_lock)
        self._add_btn.clicked.connect(self.add_clicked)

        thread.dataReceived.connect(self._on_data)
        self._refresh_lock_ui()

    def inject_tab_strip(self, strip: QWidget) -> None:
        """Tab strip bottom-aligned — touches the header bottom border."""
        ph_l = QVBoxLayout(self._tab_ph)
        ph_l.setContentsMargins(0, 0, 0, 0)
        ph_l.setSpacing(0)
        ph_l.addStretch(1)
        ph_l.addWidget(strip)

    # ── slots ─────────────────────────────────────────────────────────────────

    def _on_data(self, d: dict) -> None:
        self._ticker_count = (self._ticker_count + 1) % self._TICKER_STRIDE
        if self._ticker_count != 0:
            return
        self._ticker.setText(
            f"SPD {d.get('speed', 0):.0f}  ·  G {d.get('g_force', 0):.2f}  ·  "
            f"{d.get('latitude', 0):.5f}°N  {d.get('longitude', 0):.5f}°E"
        )

    def _on_theme(self) -> None:
        self._themes.advance()
        self._theme_btn.setText(f"{self._themes.active_name}")
        self.theme_changed.emit()

    def _toggle_lock(self) -> None:
        self._locked = not self._locked
        self._refresh_lock_ui()
        self.lock_toggled.emit(self._locked)

    def _refresh_lock_ui(self) -> None:
        if self._locked:
            self._lock_btn.setText("LOCKED")
            self._lock_btn.setProperty("active", True)
            self._add_btn.setEnabled(False)
        else:
            self._lock_btn.setText("EDIT")
            self._lock_btn.setProperty("active", False)
            self._add_btn.setEnabled(True)
        for btn in (self._lock_btn, self._add_btn):
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def set_open(self, open_: bool) -> None:
        self._add_btn.setText("CLOSE" if open_ else "ADD")

    def set_locked_from_state(self, locked: bool) -> None:
        self._locked = locked
        self._refresh_lock_ui()