from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QStackedWidget, QVBoxLayout, QWidget
import config
from config import BASE_CELL_H, BASE_CELL_W, SIZES
from dashboard import DashboardWidget
from lib import size_px
from readdata import CorneringData
from widgets.core.continerpage import ContainerPageTab
from widgets.core.parent_canvas import ContainerCanvas

class ContainerWidget(DashboardWidget):
    WIDGET_TYPE   = "Container"
    DEFAULT_SIZE  = "3x2"
    ALLOWED_SIZES = ["2x1", "2x2", "3x1", "3x2", "3x3", "4x2", "4x3", "5x3", "4x4", "5x5","6x6","7x7","8x5","8x4","7x5","7x4","6x4"]

    _BAR_H  = 24
    _TABS_H = 42       # taller tab row for readability
    _DIV_H  = 1
    _BORDER = 0        # no highlight/outline around the widget

    def __init__(self, parent: QWidget | None = None) -> None:
        self._pages:    list[ContainerCanvas]  = []
        self._tabs:     list[ContainerPageTab] = []
        self._active_pg = 0
        self._edit_mode = True
        self.cell_w = BASE_CELL_W
        self.cell_h = BASE_CELL_H
        super().__init__("PANEL", parent)
        self.setObjectName("ContainerWidget")

    def _build_chrome(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ── top bar ──────────────────────────────────────────────────────────
        self._bar = QWidget(); self._bar.setFixedHeight(self._BAR_H)
        self._bar.setObjectName("ContainerBar")
        bl = QHBoxLayout(self._bar); bl.setContentsMargins(8, 0, 4, 0); bl.setSpacing(3)
        self._grip      = QLabel("⠿");          self._grip.setObjectName("GripDots")
        self._title_lbl = QLabel(self.title);    self._title_lbl.setObjectName("ContainerTitle")
        bl.addWidget(self._grip); bl.addWidget(self._title_lbl); bl.addStretch()
        self._sz_badge = QPushButton(self._sz_key)
        self._sz_badge.setFixedSize(38, 20); self._sz_badge.setObjectName("SzBadge")
        self._sz_badge.clicked.connect(lambda: self.resize_clicked.emit(self))
        bl.addWidget(self._sz_badge)
        self._close_btn = QPushButton("✕")
        self._close_btn.setFixedSize(22, 22); self._close_btn.setObjectName("CloseBtn")
        self._close_btn.clicked.connect(lambda: self.removed.emit(self))
        bl.addWidget(self._close_btn)
        outer.addWidget(self._bar)

        div = QFrame(); div.setFrameShape(QFrame.HLine)
        div.setObjectName("WDivider"); div.setFixedHeight(self._DIV_H)
        outer.addWidget(div)

        # ── tab bar ──────────────────────────────────────────────────────────
        self._tab_bar = QWidget(); self._tab_bar.setObjectName("CtnTabBar")
        self._tab_bar.setFixedHeight(self._TABS_H)

        tl = QHBoxLayout(self._tab_bar)
        tl.setContentsMargins(6, 6, 6, 6)   # even vertical padding so tabs are centred
        tl.setSpacing(4)
        self._tab_layout = tl

        # tabs go left; add-page button is pinned to the right
        tl.addStretch()

        self._pg_add_btn = QPushButton("＋")
        self._pg_add_btn.setObjectName("CtnAddPageBtn")
        self._pg_add_btn.setFixedHeight(20)
        self._pg_add_btn.setMinimumWidth(20)
        self._pg_add_btn.setToolTip("Add page")
        self._pg_add_btn.clicked.connect(lambda: self._add_page("PAGE"))
        tl.addWidget(self._pg_add_btn)

        outer.addWidget(self._tab_bar)

        # ── page stack ───────────────────────────────────────────────────────
        self._stack = QStackedWidget(); self._stack.setObjectName("CtnStack")
        outer.addWidget(self._stack, 1)
        self._content = self._stack
        self._add_page("PAGE 1")

    def _chrome_h(self) -> int:
        return self._BAR_H + self._DIV_H + self._TABS_H + self._BORDER

    def _chrome_w(self) -> int:
        return self._BORDER

    def _remove_page(self, idx: int) -> None:
        if len(self._pages) <= 1:
            return
        tab    = self._tabs.pop(idx)
        canvas = self._pages.pop(idx)
        tab.hide(); tab.deleteLater()
        self._stack.removeWidget(canvas); canvas.deleteLater()
        for i, t in enumerate(self._tabs): t.set_index(i)
        new = max(0, min(self._active_pg, len(self._pages) - 1))
        self._active_pg = -1; self._switch_page(new)

    def _switch_page(self, idx: int) -> None:
        if idx == self._active_pg:
            return
        if 0 <= self._active_pg < len(self._tabs):
            self._tabs[self._active_pg].set_active(False)
        self._active_pg = idx
        self._tabs[idx].set_active(True)
        self._stack.setCurrentIndex(idx)

    def _add_page(self, name: str = "PAGE",
                  layout: list | None = None) -> ContainerCanvas:
        idx    = len(self._pages)
        gcols, grows = SIZES[self._sz_key]
        canvas = ContainerCanvas(gcols, grows, config.GAP, config.PAD, CorneringData(self), self)
        canvas.cell_w = self.cell_w; canvas.cell_h = self.cell_h

        tab = ContainerPageTab(idx, name.upper())
        tab.activated.connect(self._switch_page)
        tab.name_changed.connect(lambda i, n: None)
        tab.close_requested.connect(self._remove_page)
        tab.show_controls(self._edit_mode)

        self._pages.append(canvas); self._tabs.append(tab)

        insert_pos = self._tab_layout.count() - 2
        self._tab_layout.insertWidget(insert_pos, tab)
        self._stack.addWidget(canvas)

        if layout:
            for entry in layout:
                if isinstance(entry, dict):
                    canvas.add_widget(str(entry.get("type", "")),
                                      str(entry.get("size", "1x1")),
                                      int(entry.get("col", 0)),
                                      int(entry.get("row", 0)))
                elif len(entry) == 4:
                    canvas.add_widget(str(entry[0]), str(entry[1]),
                                      int(entry[2]), int(entry[3]))

        self._switch_page(idx)
        return canvas

    def set_parent_cell_size(self, cw: int, ch: int) -> None:
        gcols, grows = SIZES.get(self._sz_key, (2, 2))
        total_w, total_h = size_px(gcols, grows, cw, ch)
        usable_w = max(1, total_w - self._chrome_w())
        usable_h = max(1, total_h - self._chrome_h())
        sub_cw = max(18, (usable_w - config.PAD * 2 - config.GAP * (gcols - 1)) // max(1, gcols))
        sub_ch = max(14, (usable_h - config.PAD * 2 - config.GAP * (grows - 1)) // max(1, grows))
        self.cell_w = sub_cw; self.cell_h = sub_ch
        for pg in self._pages:
            pg.set_cell_size(sub_cw, sub_ch)

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        gcols, grows = SIZES.get(self._sz_key, (2, 2))
        for pg in self._pages:
            if pg._cols != gcols or pg._rows != grows:
                pg._cols = gcols; pg._rows = grows
                pg._grid = [[None] * gcols for _ in range(grows)]
                pg._info.clear()

    def set_locked(self, locked: bool) -> None:
        self._locked = locked; self._edit_mode = not locked
        self._grip.setVisible(not locked)
        self._sz_badge.setEnabled(not locked); self._sz_badge.setVisible(not locked)
        self._close_btn.setEnabled(not locked); self._close_btn.setVisible(not locked)
        self._pg_add_btn.setVisible(not locked)
        for t in self._tabs: t.show_controls(not locked)
        for pg in self._pages: pg.set_locked(locked)

    def _inject_data(self, data_src: CorneringData) -> None:
        for pg in self._pages:
            data_src.dataUpdated.connect(pg._broadcast)

    def onData(self, data: dict) -> None:
        for pg in self._pages:
            pg._broadcast(data)

    def _setup_content(self, parent: QWidget) -> None:
        pass

    def apply_size_key(self, key: str) -> None:
        super().apply_size_key(key)
        gcols, grows = SIZES[key]
        for pg in self._pages:
            if pg._cols != gcols or pg._rows != grows:
                pg._cols = gcols; pg._rows = grows
                pg._grid = [[None] * gcols for _ in range(grows)]
                surviving: dict = {}
                for w, (col, row, sk) in list(pg._info.items()):
                    wgc, wgr = SIZES[sk]
                    nc = max(0, min(col, gcols - wgc))
                    nr = max(0, min(row, grows - wgr))
                    if pg._can_place(nc, nr, wgc, wgr):
                        pg._fill(w, nc, nr, wgc, wgr)
                        surviving[w] = (nc, nr, sk)
                        pw2, ph2 = pg._spx(wgc, wgr)
                        w.apply_pixel_size(pw2, ph2)
                        w.move(pg._g2p(nc, nr))
                    else:
                        w.hide(); w.deleteLater()
                pg._info = surviving

    def pages_snapshot(self) -> list[dict]:
        return [
            {"name": t.get_name(), "widgets": pg.layout_snapshot()}
            for t, pg in zip(self._tabs, self._pages)
        ]