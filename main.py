"""
Cornering System Dashboard  v10  — PRODUCTION READY
"""

from __future__ import annotations

import sys


from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QVBoxLayout,
    QWidget,
)

from dashboard import DashboardWidget
from readdata import CorneringData, TcpDataThread
from widgets.compass import CompassWidget
from widgets.core.continerpage import ContainerPageTab
from config import (
 STATE_PATH, THEMES_PATH,
)
from statemanager import StateManager
import theme as _theme_module
from theme import ThemeManager, build_stylesheet, current_theme
import loadded
from widgets.core.widget_picker import PickerPanel
from widgets.core.footer import Footer
from widgets.core.header import HeaderBar
from widgets.core.parent_canvas import PageManager
from lib import _init_grid_constants
import add_widget 

# ══════════════════════════════════════════════════════════════════════════════
#  MAIN WINDOW
# ══════════════════════════════════════════════════════════════════════════════

class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("◈  CORNERING SYSTEM  v10")

        loadded._state = StateManager(STATE_PATH)
        _init_grid_constants(loadded._state)
        loadded._themes = ThemeManager(
            THEMES_PATH,
            initial_name=loadded._state.get("ui", "active_theme", default="NAVAL DARK"),
        )
        _theme_module._themes = loadded._themes

        self._data   = CorneringData(self)
        self._thread = TcpDataThread(loadded._state, self)
        self._thread.dataReceived.connect(self._data.update)

        root = QWidget(); root.setObjectName("Root"); self.setCentralWidget(root)
        rl   = QVBoxLayout(root); rl.setContentsMargins(0, 0, 0, 0); rl.setSpacing(0)

        self._header = HeaderBar(self._thread, loadded._themes)
        self._header.add_clicked.connect(self._toggle_picker)
        self._header.lock_toggled.connect(self._on_lock)
        self._header.theme_changed.connect(self._on_theme_change)
        rl.addWidget(self._header)

        self._picker = PickerPanel()
        self._picker.add_requested.connect(self._auto_add)
        rl.addWidget(self._picker)

        self._pages = PageManager(self._data)
        self._header.inject_tab_strip(self._pages.tab_strip_widget())

        saved = loadded._state.pages()
        for pg in saved:
            self._pages.add_page(pg.get("name", "PAGE"), pg.get("widget_layout", []))
        if not saved:
            self._pages.add_page("MAIN")

        active_pg = int(loadded._state.get("ui", "active_page", default=0))
        if 0 < active_pg < len(saved):
            self._pages._tabs[active_pg].activated.emit(active_pg)

        rl.addWidget(self._pages.stack_widget(), 1)
        self._footer = Footer(); rl.addWidget(self._footer)

        loadded._themes.invalidate_cache()
        self.setStyleSheet(loadded._themes.get_stylesheet())

        locked = bool(loadded._state.get("ui", "locked", default=False))
        if locked:
            self._pages.set_locked(True)
            self._header.set_locked_from_state(True)
            self._header.lock_toggled.emit(True)
            self.setWindowTitle("◈  CORNERING SYSTEM  v10  [LOCKED]")

        if loadded._state.get("window", "maximized", default=True):
            self.showMaximized()
        else:
            self.resize(
                loadded._state.get("window", "width",  default=1400),
                loadded._state.get("window", "height", default=860),
            )
            self.move(
                loadded._state.get("window", "x", default=100),
                loadded._state.get("window", "y", default=60),
            )
            self.show()

        self._thread.start()

    def _on_theme_change(self) -> None:
        loadded._themes.invalidate_cache()
        self.setStyleSheet(loadded._themes.get_stylesheet())
        c = self._pages.active_canvas()
        if c:
            c.update()
            for w in list(c._info):
                w.update()

    def _toggle_picker(self) -> None:
        self._picker.toggle()
        self._header.set_open(self._picker._expanded)

    def _auto_add(self, wtype: str) -> None:
        c = self._pages.active_canvas()
        if c: c.add_widget(wtype)
        if self._picker._expanded:
            self._picker.toggle(); self._header.set_open(False)

    def _on_lock(self, locked: bool) -> None:
        self._pages.set_locked(locked)
        title = "◈  CORNERING SYSTEM  v10" + ("  [LOCKED]" if locked else "")
        self.setWindowTitle(title)
        if locked and self._picker._expanded:
            self._picker.toggle(); self._header.set_open(False)

    def closeEvent(self, e) -> None:
        self._thread.stop(); self._persist_state(); super().closeEvent(e)

    def _persist_state(self) -> None:
        if self.isMaximized():
            loadded._state.set("window", "maximized", True)
        else:
            geo = self.geometry()
            loadded._state.set("window", "maximized", False)
            loadded._state.set("window", "width",  geo.width())
            loadded._state.set("window", "height", geo.height())
            loadded._state.set("window", "x",      geo.x())
            loadded._state.set("window", "y",      geo.y())
        locked = (self._pages._canvases[0]._locked
                  if self._pages._canvases else False)
        loadded._state.set("ui", "locked",          locked)
        loadded._state.set("ui", "picker_expanded", self._picker._expanded)
        loadded._state.set("ui", "active_theme",    loadded._themes.active_name)
        loadded._state.set("ui", "active_page",     self._pages.active_index)
        loadded._state.save_pages(self._pages.pages_snapshot())
        loadded._state.save()
        print(f"[Dashboard] State saved → {STATE_PATH}")


# ══════════════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    win = MainWindow()
    sys.exit(app.exec())