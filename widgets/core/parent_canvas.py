from PySide6.QtCore import QObject, QPoint, QPointF, QRectF, QSizeF, Qt, Signal
from PySide6.QtGui import QColor, QDragEnterEvent, QDragMoveEvent, QDropEvent, QMouseEvent, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QGraphicsOpacityEffect, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy, QStackedWidget, QWidget
from lib import WIDGET_REGISTRY, grid_to_px, px_to_grid, size_px
import config
from config import BASE_CELL_H, BASE_CELL_W, SIZES, SIZES_BY_AREA
from dashboard import DashboardWidget
import loadded
from readdata import CorneringData
from theme import current_theme

class ContainerCanvas(QWidget):
    def __init__(self, cols: int, rows: int, gap: int, pad: int,
                 data_src: CorneringData,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("ContainerCanvas")
        self.setAcceptDrops(True)
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._cols = cols; self._rows = rows
        self._gap  = gap;  self._pad  = pad
        self._data = data_src
        data_src.dataUpdated.connect(self._broadcast)
        self._grid: list[list[DashboardWidget | None]] = [
            [None] * cols for _ in range(rows)
        ]
        self._info: dict[DashboardWidget, tuple[int, int, str]] = {}
        self.cell_w = BASE_CELL_W
        self.cell_h = BASE_CELL_H
        self._drag_w:      DashboardWidget | None = None
        self._drag_offset: QPoint                 = QPoint()
        self._drag_orig:   tuple | None           = None
        self._ghost:       tuple | None           = None
        self._locked = False

    def set_cell_size(self, cw: int, ch: int) -> None:
        if cw == self.cell_w and ch == self.cell_h:
            return
        self.cell_w = cw; self.cell_h = ch
        self._reflow(); self.update()

    def _reflow(self) -> None:
        for w, (col, row, sk) in self._info.items():
            gcols, grows = SIZES[sk]
            pw, ph = self._spx(gcols, grows)
            w.apply_pixel_size(pw, ph)
            w.move(self._g2p(col, row))

    def _g2p(self, col: int, row: int) -> QPoint:
        return QPoint(self._pad + col * (self.cell_w + self._gap),
                      self._pad + row * (self.cell_h + self._gap))

    def _p2g(self, x: int, y: int) -> tuple[int, int]:
        dc = max(1, self.cell_w + self._gap)
        dr = max(1, self.cell_h + self._gap)
        return round((x - self._pad) / dc), round((y - self._pad) / dr)

    def _spx(self, gcols: int, grows: int) -> tuple[int, int]:
        g = self._gap
        return gcols * self.cell_w + (gcols - 1) * g, \
               grows * self.cell_h + (grows - 1) * g

    def set_locked(self, locked: bool) -> None:
        self._locked = locked
        for w in self._info:
            w.set_locked(locked)
        self.update()

    def _broadcast(self, data: dict) -> None:
        for w in list(self._info):
            w.onData(data)

    def add_widget(self, wtype: str, size_key: str | None = None,
                   col: int | None = None, row: int | None = None) -> bool:
        cls = WIDGET_REGISTRY.get(wtype)
        if not cls or wtype == "Container":
            return False
        w: DashboardWidget = cls(self)
        w.set_locked(self._locked)
        if not self._try_place(w, size_key, col, row):
            w.deleteLater(); return False
        w.removed.connect(self._on_remove)
        w.resize_clicked.connect(self._on_cycle_size)
        w.drag_started.connect(self._begin_drag)
        w.installEventFilter(self)
        w._bar.installEventFilter(self)
        w.show(); return True

    def _try_place(self, w: DashboardWidget, size_key: str | None,
                   col: int | None, row: int | None) -> bool:
        allowed = [s for s in w.ALLOWED_SIZES
                   if SIZES[s][0] <= self._cols and SIZES[s][1] <= self._rows]
        if not allowed:
            allowed = ["1x1"]
        preferred = size_key if (size_key and size_key in allowed) else allowed[0]
        ordered   = [preferred] + [s for s in SIZES_BY_AREA
                                   if s in allowed and s != preferred]
        for sk in ordered:
            gcols, grows = SIZES[sk]
            if col is not None and row is not None:
                nc = max(0, min(col, self._cols - gcols))
                nr = max(0, min(row, self._rows - grows))
                if self._can_place(nc, nr, gcols, grows):
                    self._commit(w, sk, nc, nr, gcols, grows); return True
            pos = self._find_free(gcols, grows)
            if pos:
                self._commit(w, sk, pos[0], pos[1], gcols, grows); return True
        return False

    def _commit(self, w: DashboardWidget, sk: str, col: int, row: int,
                gcols: int, grows: int) -> None:
        w.apply_size_key(sk)
        pw, ph = self._spx(gcols, grows)
        w.apply_pixel_size(pw, ph)
        self._fill(w, col, row, gcols, grows)
        self._info[w] = (col, row, sk)
        w.move(self._g2p(col, row))

    def _on_remove(self, w: DashboardWidget) -> None:
        if w in self._info:
            col, row, _ = self._info.pop(w)
            gc, gr = w.get_grid_size()
            self._clear(w, col, row, gc, gr)
        try:
            w.removeEventFilter(self); w._bar.removeEventFilter(self)
        except RuntimeError:
            pass
        w.hide(); w.deleteLater(); self.update()

    def eventFilter(self, watched: QObject, event) -> bool:
        if self._locked:
            return False
        if (event.type() == event.Type.MouseButtonPress
                and event.button() == Qt.LeftButton):
            dw = self._owner_widget(watched)
            if dw and dw in self._info:
                local = dw.mapFromGlobal(event.globalPosition().toPoint())
                if dw._bar.geometry().contains(local):
                    self._begin_drag(dw, event.globalPosition().toPoint())
                    return True
        return False

    def _owner_widget(self, obj: QObject) -> DashboardWidget | None:
        if isinstance(obj, DashboardWidget):
            return obj
        p = obj.parent()
        while p:
            if isinstance(p, DashboardWidget):
                return p
            p = p.parent()
        return None

    def _begin_drag(self, w: DashboardWidget, global_pos) -> None:
        if self._locked or self._drag_w is not None:
            return
        if w not in self._info:
            return
        if isinstance(global_pos, QPointF):
            global_pos = global_pos.toPoint()
        col, row, _ = self._info[w]
        gcols, grows = w.get_grid_size()
        self._clear(w, col, row, gcols, grows)
        self._drag_orig   = (col, row)
        self._drag_w      = w
        self._drag_offset = global_pos - w.mapToGlobal(QPoint(0, 0))
        w.raise_()
        eff = QGraphicsOpacityEffect(w); eff.setOpacity(0.70)
        w.setGraphicsEffect(eff)
        self.grabMouse()

    def mouseMoveEvent(self, e: QMouseEvent) -> None:
        if not self._drag_w:
            return
        gp = e.globalPosition().toPoint()
        self._drag_w.move(self.mapFromGlobal(gp - self._drag_offset))
        cl = self.mapFromGlobal(gp)
        gcols, grows = self._drag_w.get_grid_size()
        c, r = self._p2g(cl.x(), cl.y())
        c = max(0, min(c, self._cols - gcols))
        r = max(0, min(r, self._rows - grows))
        self._ghost = (c, r, gcols, grows,
                       self._can_place(c, r, gcols, grows, excl=self._drag_w))
        self.update()

    def mouseReleaseEvent(self, e: QMouseEvent) -> None:
        if not self._drag_w:
            return
        try:
            self.releaseMouse()
            w = self._drag_w; self._drag_w = None
            gcols, grows = w.get_grid_size()
            tc, tr = self._drag_orig
            if self._ghost:
                gc, gr, _, _, valid = self._ghost
                if valid:
                    tc, tr = gc, gr
                else:
                    best = self._nearest_valid(gc, gr, gcols, grows, excl=w)
                    if best: tc, tr = best
            tc = max(0, min(tc, self._cols - gcols))
            tr = max(0, min(tr, self._rows - grows))
            if not self._can_place(tc, tr, gcols, grows, excl=w):
                best = self._nearest_valid(tc, tr, gcols, grows, excl=w)
                tc, tr = best if best else self._drag_orig
            self._fill(w, tc, tr, gcols, grows)
            self._info[w] = (tc, tr, w._sz_key)
            w.move(self._g2p(tc, tr))
            w.setGraphicsEffect(None)
        finally:
            self._ghost = None; self._drag_orig = None; self.update()

    def _on_cycle_size(self, w: DashboardWidget) -> None:
        if self._locked:
            return
        col, row, sk = self._info[w]
        gc_old, gr_old = SIZES[sk]
        allowed = [s for s in w.ALLOWED_SIZES
                   if SIZES[s][0] <= self._cols and SIZES[s][1] <= self._rows]
        if not allowed:
            return
        idx = allowed.index(sk) if sk in allowed else 0
        self._clear(w, col, row, gc_old, gr_old)
        for i in range(1, len(allowed) + 1):
            nsk = allowed[(idx + i) % len(allowed)]
            gnc, gnr = SIZES[nsk]
            nc = max(0, min(col, self._cols - gnc))
            nr = max(0, min(row, self._rows - gnr))
            if self._can_place(nc, nr, gnc, gnr, excl=w):
                self._commit(w, nsk, nc, nr, gnc, gnr); return
        self._fill(w, col, row, gc_old, gr_old)
        w.apply_size_key(sk)
        pw, ph = self._spx(gc_old, gr_old)
        w.apply_pixel_size(pw, ph)
        w.move(self._g2p(col, row))

    def dragEnterEvent(self, e: QDragEnterEvent) -> None:
        if e.mimeData().hasText(): e.acceptProposedAction()

    def dragMoveEvent(self, e: QDragMoveEvent) -> None:
        if not e.mimeData().hasText():
            return
        parts = e.mimeData().text().split(":")
        if parts[0] == "Container":
            return
        sk = parts[1] if len(parts) > 1 else "1x1"
        gcols, grows = SIZES.get(sk, (1, 1))
        pt = e.position().toPoint()
        c, r = self._p2g(pt.x(), pt.y())
        c = max(0, min(c, self._cols - gcols))
        r = max(0, min(r, self._rows - grows))
        self._ghost = (c, r, gcols, grows, self._can_place(c, r, gcols, grows))
        self.update(); e.acceptProposedAction()

    def dragLeaveEvent(self, e) -> None:
        self._ghost = None; self.update()

    def dropEvent(self, e: QDropEvent) -> None:
        parts = e.mimeData().text().split(":")
        if parts[0] == "Container":
            e.ignore(); return
        sk = parts[1] if len(parts) > 1 else None
        pt = e.position().toPoint()
        c, r = self._p2g(pt.x(), pt.y())
        self.add_widget(parts[0], sk, c, r)
        self._ghost = None; self.update(); e.acceptProposedAction()

    def _can_place(self, col, row, gcols, grows, excl=None) -> bool:
        if col < 0 or row < 0 or col + gcols > self._cols or row + grows > self._rows:
            return False
        for r in range(row, row + grows):
            for c in range(col, col + gcols):
                cell = self._grid[r][c]
                if cell is not None and cell is not excl:
                    return False
        return True

    def _fill(self, w, col, row, gcols, grows):
        for r in range(row, row + grows):
            for c in range(col, col + gcols):
                self._grid[r][c] = w

    def _clear(self, w, col, row, gcols, grows):
        for r in range(row, row + grows):
            for c in range(col, col + gcols):
                if self._grid[r][c] is w:
                    self._grid[r][c] = None

    def _find_free(self, gcols, grows, excl=None):
        for r in range(self._rows - grows + 1):
            for c in range(self._cols - gcols + 1):
                if self._can_place(c, r, gcols, grows, excl):
                    return (c, r)
        return None

    def _nearest_valid(self, pc, pr, gcols, grows, excl=None):
        best, bd = None, float("inf")
        for r in range(self._rows - grows + 1):
            for c in range(self._cols - gcols + 1):
                if self._can_place(c, r, gcols, grows, excl):
                    d = (c - pc) ** 2 + (r - pr) ** 2
                    if d < bd:
                        bd, best = d, (c, r)
        return best

    def layout_snapshot(self) -> list[dict]:
        return [
            {"type": w.WIDGET_TYPE, "size": w._sz_key, "col": col, "row": row}
            for w, (col, row, _) in self._info.items()
        ]

    def paintEvent(self, _) -> None:
        th = current_theme()
        p  = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        try:
            p.fillRect(self.rect(), QColor(0, 0, 0, 0))

            if not self._locked:
                for r in range(self._rows):
                    for c in range(self._cols):
                        if self._grid[r][c] is None:
                            pt  = self._g2p(c, r)
                            rct = QRectF(pt, QSizeF(self.cell_w, self.cell_h))
                            path = QPainterPath(); path.addRoundedRect(rct, 3, 3)
                            p.setPen(QPen(QColor(th["border_dim"]), 1, Qt.DashLine))
                            cf = QColor(th["bg_deep"]); cf.setAlpha(100)
                            p.setBrush(cf); p.drawPath(path)

            if self._ghost and loadded._themes:
                gc, gr, gcols, grows, valid = self._ghost
                g  = self._gap
                pw = gcols * self.cell_w + (gcols - 1) * g
                ph = grows * self.cell_h + (grows - 1) * g
                rct  = QRectF(self._g2p(gc, gr), QSizeF(pw, ph))
                fill = loadded._themes.ghost_color("ghost_ok_fill" if valid else "ghost_no_fill")
                bord = loadded._themes.ghost_color("ghost_ok_bord" if valid else "ghost_no_bord")
                path = QPainterPath(); path.addRoundedRect(rct, 6, 6)
                p.setPen(Qt.NoPen); p.setBrush(fill); p.drawPath(path)
                p.setPen(QPen(bord, 1.5, Qt.DashLine)); p.setBrush(Qt.NoBrush)
                path2 = QPainterPath(); path2.addRoundedRect(rct.adjusted(1, 1, -1, -1), 6, 6)
                p.drawPath(path2)
        finally:
            p.end()


class Canvas(QWidget):
    def __init__(self, data_src: CorneringData,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Canvas")
        self.setMinimumSize(
            config.PAD * 2 + config.GRID_COLS * BASE_CELL_W + (config.GRID_COLS - 1) * config.GAP,
            config.PAD * 2 + config.GRID_ROWS * BASE_CELL_H + (config.GRID_ROWS - 1) * config.GAP,
        )
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setAcceptDrops(True)
        self.setMouseTracking(True)
        self._data = data_src
        data_src.dataUpdated.connect(self._broadcast)
        self._grid: list[list[DashboardWidget | None]] = [
            [None] * config.GRID_COLS for _ in range(config.GRID_ROWS)
        ]
        self._info: dict[DashboardWidget, tuple[int, int, str]] = {}
        self.cell_w = BASE_CELL_W; self.cell_h = BASE_CELL_H
        self._drag_w:      DashboardWidget | None = None
        self._drag_offset  = QPoint()
        self._drag_orig:   tuple | None = None
        self._ghost:       tuple | None = None
        self._locked = False
        self._last_size = (-1, -1)

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        new_size = (self.width(), self.height())
        if new_size == self._last_size:
            return
        self._last_size = new_size
        aw = self.width()  - config.PAD * 2 - config.GAP * (config.GRID_COLS - 1)
        ah = self.height() - config.PAD * 2 - config.GAP * (config.GRID_ROWS - 1)
        self.cell_w = max(BASE_CELL_W, aw // config.GRID_COLS)
        self.cell_h = max(BASE_CELL_H, ah // config.GRID_ROWS)
        for w, (col, row, sk) in self._info.items():
            gcols, grows = SIZES[sk]
            pw, ph = size_px(gcols, grows, self.cell_w, self.cell_h)
            w.apply_pixel_size(pw, ph)
            w.move(grid_to_px(col, row, self.cell_w, self.cell_h))
            if getattr(w, 'WIDGET_TYPE', '') == "Container":
                w.set_parent_cell_size(self.cell_w, self.cell_h)
        self.update()

    def _g2p(self, c, r):   return grid_to_px(c, r, self.cell_w, self.cell_h)
    def _p2g(self, x, y):   return px_to_grid(x, y, self.cell_w, self.cell_h)
    def _spx(self, gc, gr): return size_px(gc, gr, self.cell_w, self.cell_h)

    def set_locked(self, locked: bool) -> None:
        self._locked = locked
        for w in self._info:
            w.set_locked(locked)
        self.update()

    def _broadcast(self, data: dict) -> None:
        for w in list(self._info):
            w.onData(data)

    def _install_filter(self, w: DashboardWidget) -> None:
        w.installEventFilter(self); w._bar.installEventFilter(self)

    def eventFilter(self, watched: QObject, event) -> bool:
        if self._locked:
            return False
        if (event.type() == event.Type.MouseButtonPress
                and event.button() == Qt.LeftButton):
            dw = self._owner_widget(watched)
            if dw and dw in self._info:
                local = dw.mapFromGlobal(event.globalPosition().toPoint())
                if dw._bar.geometry().contains(local):
                    self._begin_drag(dw, event.globalPosition().toPoint())
                    return True
        return False

    def _owner_widget(self, obj: QObject) -> DashboardWidget | None:
        if isinstance(obj, DashboardWidget):
            return obj
        p = obj.parent()
        while p:
            if isinstance(p, DashboardWidget):
                return p
            p = p.parent()
        return None

    def add_widget(self, wtype: str, size_key: str | None = None,
                   col: int | None = None, row: int | None = None,
                   children: list | None = None) -> bool:
        cls = WIDGET_REGISTRY.get(wtype)
        if not cls:
            return False
        w: DashboardWidget = cls(self)
        w.set_locked(self._locked)
        if not self._try_place(w, size_key, col, row, excl=None):
            w.deleteLater(); return False
        if getattr(w, 'WIDGET_TYPE', '') == "Container":
            w.set_parent_cell_size(self.cell_w, self.cell_h)
            w._inject_data(self._data)
            if children:
                if children and isinstance(children[0], dict) and "widgets" in children[0]:
                    while w._pages:
                        pg = w._pages.pop(); t = w._tabs.pop()
                        t.hide(); t.deleteLater()
                        w._stack.removeWidget(pg); pg.deleteLater()
                    w._active_pg = -1
                    for pg_data in children:
                        w._add_page(pg_data.get("name", "PAGE"),
                                    pg_data.get("widgets", []))
                else:
                    for entry in children:
                        if len(entry) == 4:
                            w._pages[0].add_widget(str(entry[0]), str(entry[1]),
                                                   int(entry[2]), int(entry[3]))
        w.removed.connect(self._on_remove)
        w.resize_clicked.connect(self._on_cycle_size)
        w.drag_started.connect(self._begin_drag)
        self._install_filter(w)
        w.show(); return True

    def _try_place(self, w, size_key, col, row, excl=None) -> bool:
        allowed   = w.ALLOWED_SIZES
        preferred = size_key if (size_key and size_key in allowed) else w.DEFAULT_SIZE
        ordered   = [preferred] + [s for s in SIZES_BY_AREA
                                   if s in allowed and s != preferred]
        for sk in ordered:
            gcols, grows = SIZES[sk]
            if col is not None and row is not None:
                nc = max(0, min(col, config.GRID_COLS - gcols))
                nr = max(0, min(row, config.GRID_ROWS - grows))
                if self._can_place(nc, nr, gcols, grows, excl):
                    self._commit(w, sk, nc, nr, gcols, grows); return True
                best = self._nearest_valid(nc, nr, gcols, grows, excl)
                if best:
                    self._commit(w, sk, best[0], best[1], gcols, grows); return True
            else:
                pos = self._find_free(gcols, grows, excl)
                if pos:
                    self._commit(w, sk, pos[0], pos[1], gcols, grows); return True
        return False

    def _commit(self, w, sk, col, row, gcols, grows) -> None:
        w.apply_size_key(sk)
        pw, ph = self._spx(gcols, grows)
        w.apply_pixel_size(pw, ph)
        self._fill(w, col, row, gcols, grows)
        self._info[w] = (col, row, sk)
        w.move(self._g2p(col, row))
        if getattr(w, 'WIDGET_TYPE', '') == "Container":
            w.set_parent_cell_size(self.cell_w, self.cell_h)

    def _begin_drag(self, w: DashboardWidget, global_pos) -> None:
        if self._locked or self._drag_w is not None:
            return
        if w not in self._info:
            return
        if isinstance(global_pos, QPointF):
            global_pos = global_pos.toPoint()
        col, row, _ = self._info[w]
        gcols, grows = w.get_grid_size()
        self._clear(w, col, row, gcols, grows)
        self._drag_orig   = (col, row)
        self._drag_w      = w
        self._drag_offset = global_pos - w.mapToGlobal(QPoint(0, 0))
        w.raise_()
        eff = QGraphicsOpacityEffect(w); eff.setOpacity(0.70)
        w.setGraphicsEffect(eff)
        self.grabMouse()

    def mouseMoveEvent(self, e: QMouseEvent) -> None:
        if not self._drag_w:
            return
        gp = e.globalPosition().toPoint()
        self._drag_w.move(self.mapFromGlobal(gp - self._drag_offset))
        cl = self.mapFromGlobal(gp)
        gcols, grows = self._drag_w.get_grid_size()
        c, r = self._p2g(cl.x(), cl.y())
        c = max(0, min(c, config.GRID_COLS - gcols))
        r = max(0, min(r, config.GRID_ROWS - grows))
        self._ghost = (c, r, gcols, grows,
                       self._can_place(c, r, gcols, grows, excl=self._drag_w))
        self.update()

    def mouseReleaseEvent(self, e: QMouseEvent) -> None:
        if not self._drag_w:
            return
        try:
            self.releaseMouse()
            w = self._drag_w; self._drag_w = None
            gcols, grows = w.get_grid_size()
            tc, tr = self._drag_orig
            if self._ghost:
                gc, gr, _, _, valid = self._ghost
                if valid:
                    tc, tr = gc, gr
                else:
                    best = self._nearest_valid(gc, gr, gcols, grows, excl=w)
                    if best:
                        tc, tr = best
                    else:
                        pos = self._find_free(gcols, grows, excl=w)
                        if pos: tc, tr = pos
            tc = max(0, min(tc, config.GRID_COLS - gcols))
            tr = max(0, min(tr, config.GRID_ROWS - grows))
            if not self._can_place(tc, tr, gcols, grows, excl=w):
                best = self._nearest_valid(tc, tr, gcols, grows, excl=w)
                tc, tr = best if best else self._drag_orig
            self._fill(w, tc, tr, gcols, grows)
            self._info[w] = (tc, tr, w._sz_key)
            w.move(self._g2p(tc, tr))
            w.setGraphicsEffect(None)
        finally:
            self._ghost = None; self._drag_orig = None; self.update()

    def _on_cycle_size(self, w: DashboardWidget) -> None:
        if self._locked:
            return
        col, row, sk = self._info[w]
        gc_old, gr_old = SIZES[sk]
        allowed = w.ALLOWED_SIZES
        idx = allowed.index(sk) if sk in allowed else 0
        self._clear(w, col, row, gc_old, gr_old)
        for i in range(1, len(allowed) + 1):
            nsk = allowed[(idx + i) % len(allowed)]
            gnc, gnr = SIZES[nsk]
            nc = max(0, min(col, config.GRID_COLS - gnc))
            nr = max(0, min(row, config.GRID_ROWS - gnr))
            if self._can_place(nc, nr, gnc, gnr, excl=w):
                self._commit(w, nsk, nc, nr, gnc, gnr); return
            best = self._nearest_valid(nc, nr, gnc, gnr, excl=w)
            if best:
                self._commit(w, nsk, best[0], best[1], gnc, gnr); return
        self._fill(w, col, row, gc_old, gr_old)
        w.apply_size_key(sk)
        pw, ph = self._spx(gc_old, gr_old)
        w.apply_pixel_size(pw, ph)
        w.move(self._g2p(col, row))

    def _on_remove(self, w: DashboardWidget) -> None:
        if w in self._info:
            col, row, _ = self._info.pop(w)
            gc, gr = w.get_grid_size()
            self._clear(w, col, row, gc, gr)
        try:
            w.removeEventFilter(self); w._bar.removeEventFilter(self)
        except RuntimeError:
            pass
        w.hide(); w.deleteLater(); self.update()

    def dragEnterEvent(self, e: QDragEnterEvent) -> None:
        if e.mimeData().hasText(): e.acceptProposedAction()

    def dragMoveEvent(self, e: QDragMoveEvent) -> None:
        if not e.mimeData().hasText():
            return
        parts = e.mimeData().text().split(":")
        sk = parts[1] if len(parts) > 1 else "2x2"
        gcols, grows = SIZES.get(sk, (2, 2))
        pt = e.position().toPoint()
        c, r = self._p2g(pt.x(), pt.y())
        c = max(0, min(c, config.GRID_COLS - gcols))
        r = max(0, min(r, config.GRID_ROWS - grows))
        self._ghost = (c, r, gcols, grows, self._can_place(c, r, gcols, grows))
        self.update(); e.acceptProposedAction()

    def dragLeaveEvent(self, e) -> None:
        self._ghost = None; self.update()

    def dropEvent(self, e: QDropEvent) -> None:
        parts = e.mimeData().text().split(":")
        sk = parts[1] if len(parts) > 1 else None
        pt = e.position().toPoint()
        c, r = self._p2g(pt.x(), pt.y())
        self.add_widget(parts[0], sk, c, r)
        self._ghost = None; self.update(); e.acceptProposedAction()

    def _can_place(self, col, row, gcols, grows, excl=None) -> bool:
        if col < 0 or row < 0 or col + gcols > config.GRID_COLS or row + grows > config.GRID_ROWS:
            return False
        for r in range(row, row + grows):
            for c in range(col, col + gcols):
                cell = self._grid[r][c]
                if cell is not None and cell is not excl:
                    return False
        return True

    def _fill(self, w, col, row, gcols, grows):
        for r in range(row, row + grows):
            for c in range(col, col + gcols):
                self._grid[r][c] = w

    def _clear(self, w, col, row, gcols, grows):
        for r in range(row, row + grows):
            for c in range(col, col + gcols):
                if self._grid[r][c] is w:
                    self._grid[r][c] = None

    def _find_free(self, gcols, grows, excl=None):
        for r in range(config.GRID_ROWS - grows + 1):
            for c in range(config.GRID_COLS - gcols + 1):
                if self._can_place(c, r, gcols, grows, excl):
                    return (c, r)
        return None

    def _nearest_valid(self, pc, pr, gcols, grows, excl=None):
        best, bd = None, float("inf")
        for r in range(config.GRID_ROWS - grows + 1):
            for c in range(config.GRID_COLS - gcols + 1):
                if self._can_place(c, r, gcols, grows, excl):
                    d = (c - pc) ** 2 + (r - pr) ** 2
                    if d < bd:
                        bd, best = d, (c, r)
        return best

    def layout_snapshot(self) -> list[dict]:
        result = []
        for w, (col, row, _) in self._info.items():
            entry: dict = {
                "type": w.WIDGET_TYPE, "size": w._sz_key,
                "col": col, "row": row,
            }
            if getattr(w, 'WIDGET_TYPE', '') == "Container":
                entry["children"] = w.pages_snapshot()
            result.append(entry)
        return result

    def paintEvent(self, _) -> None:
        th = current_theme()
        p  = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        try:
            p.fillRect(self.rect(), QColor(th["bg_deep"]))

            grad = QRadialGradient(self.width() / 2, self.height() / 2,
                                   max(self.width(), self.height()) * 0.65)
            ac = QColor(th["accent_dim"]); ac.setAlpha(24)
            grad.setColorAt(0, ac); grad.setColorAt(1, QColor(0, 0, 0, 0))
            p.setPen(Qt.NoPen); p.setBrush(grad); p.drawRect(self.rect())

            if not self._locked:
                for r in range(config.GRID_ROWS):
                    for c in range(config.GRID_COLS):
                        if self._grid[r][c] is None:
                            pw, ph = self._spx(1, 1)
                            rct  = QRectF(self._g2p(c, r), QSizeF(pw, ph))
                            path = QPainterPath(); path.addRoundedRect(rct, 4, 4)
                            p.setPen(QPen(QColor(th["border_dim"]), 1))
                            p.setBrush(QColor(th["bg_cell"]))
                            p.drawPath(path)

                p.setPen(QPen(QColor(th["canvas_dot"]), 1))
                for x in range(0, self.width(), 20):
                    for y in range(0, self.height(), 20):
                        p.drawPoint(x, y)

            if self._ghost and loadded._themes:
                gc, gr, gcols, grows, valid = self._ghost
                pw, ph = self._spx(gcols, grows)
                rct  = QRectF(self._g2p(gc, gr), QSizeF(pw, ph))
                fill = loadded._themes.ghost_color("ghost_ok_fill" if valid else "ghost_no_fill")
                bord = loadded._themes.ghost_color("ghost_ok_bord" if valid else "ghost_no_bord")
                path = QPainterPath(); path.addRoundedRect(rct, 9, 9)
                p.setPen(Qt.NoPen); p.setBrush(fill); p.drawPath(path)
                p.setPen(QPen(bord, 1.5, Qt.DashLine)); p.setBrush(Qt.NoBrush)
                path2 = QPainterPath(); path2.addRoundedRect(rct.adjusted(1, 1, -1, -1), 9, 9)
                p.drawPath(path2)
        finally:
            p.end()


# ══════════════════════════════════════════════════════════════════════════════
#  PAGE MANAGER  (outer pages)
# ══════════════════════════════════════════════════════════════════════════════

class PageTab(QWidget):
    activated       = Signal(int)
    name_changed    = Signal(int, str)
    close_requested = Signal(int)

    TAB_H      = 30
    PAD_LEFT   = 12
    PAD_RIGHT  = 28
    CLOSE_SIZE = 16
    CLOSE_RIGHT = 6

    def __init__(self, index: int, name: str,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._index  = index; self._name = name; self._active = False
        self.setObjectName("PageTab")
        self.setFixedHeight(self.TAB_H)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_StyledBackground, True)

        self._lbl = QPushButton(name, self)
        self._lbl.setObjectName("PageTabLabel")
        self._lbl.setFlat(True)
        self._lbl.setCursor(Qt.PointingHandCursor)
        self._lbl.clicked.connect(lambda: self.activated.emit(self._index))
        self._lbl.mouseDoubleClickEvent = self._on_lbl_dbl_click  # type: ignore

        self._edit = QLineEdit(name, self)
        self._edit.setObjectName("PageTabEdit")
        self._edit.setVisible(False)
        self._edit.returnPressed.connect(self._commit)
        self._edit.focusOutEvent = lambda e: (self._commit(), None)[1]  # type: ignore

        self._x = QPushButton("✕", self)
        self._x.setObjectName("PageTabClose")
        self._x.setFixedSize(self.CLOSE_SIZE, self.CLOSE_SIZE)
        self._x.setCursor(Qt.PointingHandCursor)
        self._x.clicked.connect(lambda: self.close_requested.emit(self._index))
        self._x.raise_()

        self._update_style()

    def set_index(self, i: int) -> None:
        self._index = i

    def set_active(self, a: bool) -> None:
        self._active = a
        self._update_style()

    def get_name(self) -> str:
        return self._name

    def set_name(self, n: str) -> None:
        self._name = n
        self._lbl.setText(n)
        self._resize()

    def show_controls(self, show: bool) -> None:
        self._x.setVisible(show)

    def _update_style(self) -> None:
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
        self._lbl.setGeometry(0, 0, w, h)
        cy = (h - self.CLOSE_SIZE) // 2
        self._x.move(w - self.CLOSE_RIGHT - self.CLOSE_SIZE, cy)
        self._edit.setGeometry(
            self.PAD_LEFT,
            (h - 20) // 2,
            w - self.PAD_LEFT - self.PAD_RIGHT,
            20,
        )

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        self._place_overlays()

    def _on_lbl_dbl_click(self, e: QMouseEvent) -> None:
        if e.button() == Qt.LeftButton:
            self._start_rename()

    def _start_rename(self) -> None:
        self._lbl.setVisible(False)
        self._edit.setText(self._name)
        self._edit.setVisible(True)
        self._edit.selectAll()
        self._edit.setFocus()

    def _commit(self) -> None:
        raw = self._edit.text().strip()
        if raw:
            self._name = raw[:20].upper()
        self._lbl.setText(self._name)
        self._lbl.setVisible(True)
        self._edit.setVisible(False)
        self.name_changed.emit(self._index, self._name)
        self._resize()


class PageManager(QWidget):
    def __init__(self, data_src: CorneringData,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._data      = data_src
        self._tabs:     list[PageTab] = []
        self._canvases: list[Canvas]  = []
        self._active    = 0

        self._tab_strip = QWidget(); self._tab_strip.setObjectName("PageTabStrip")
        tl = QHBoxLayout(self._tab_strip)
        tl.setContentsMargins(0, 0, 0, 0); tl.setSpacing(2)
        self._tab_layout = tl

        self._add_btn = QPushButton("+"); self._add_btn.setObjectName("PageAddBtn")
        self._add_btn.setFixedSize(26, 26); self._add_btn.setToolTip("New page")
        self._add_btn.clicked.connect(lambda: self.add_page("PAGE"))
        tl.addWidget(self._add_btn); tl.addStretch()

        self._stack = QStackedWidget()

    def tab_strip_widget(self) -> QWidget:        return self._tab_strip
    def stack_widget(self) -> QStackedWidget:     return self._stack
    def active_canvas(self) -> Canvas | None:
        return self._canvases[self._active] if self._canvases else None

    def add_page(self, name: str = "PAGE",
                 layout: list | None = None) -> Canvas:
        idx    = len(self._tabs)
        tab    = PageTab(idx, name.upper())
        canvas = Canvas(self._data)
        tab.activated.connect(self._on_tab_activated)
        tab.name_changed.connect(lambda i, n: None)
        tab.close_requested.connect(self._on_close)
        self._tabs.append(tab); self._canvases.append(canvas)
        insert_pos = self._tab_layout.count() - 2
        self._tab_layout.insertWidget(insert_pos, tab)
        self._stack.addWidget(canvas)
        if layout:
            for entry in layout:
                self._restore_widget(canvas, entry)
        self._switch_to(idx)
        return canvas

    def _restore_widget(self, canvas: Canvas, entry) -> None:
        if isinstance(entry, (list, tuple)) and len(entry) == 4:
            canvas.add_widget(str(entry[0]), str(entry[1]),
                              int(entry[2]), int(entry[3]))
        elif isinstance(entry, dict):
            canvas.add_widget(
                str(entry.get("type", "")), str(entry.get("size", "2x2")),
                int(entry.get("col", 0)),   int(entry.get("row", 0)),
                entry.get("children"),
            )

    def remove_page(self, idx: int) -> None:
        if len(self._tabs) <= 1:
            return
        tab    = self._tabs.pop(idx)
        canvas = self._canvases.pop(idx)
        tab.hide(); tab.deleteLater()
        self._stack.removeWidget(canvas); canvas.deleteLater()
        for i, t in enumerate(self._tabs): t.set_index(i)
        new = max(0, min(self._active, len(self._tabs) - 1))
        self._active = -1; self._switch_to(new)

    def _switch_to(self, idx: int) -> None:
        if idx == self._active:
            return
        if 0 <= self._active < len(self._tabs):
            self._tabs[self._active].set_active(False)
        self._active = idx
        self._tabs[idx].set_active(True)
        self._stack.setCurrentIndex(idx)

    def _on_tab_activated(self, idx: int): self._switch_to(idx)
    def _on_close(self, idx: int):         self.remove_page(idx)

    def set_locked(self, locked: bool) -> None:
        self._add_btn.setVisible(not locked)
        for c in self._canvases:
            c.set_locked(locked)
        for t in self._tabs:
            t.show_controls(not locked)

    def pages_snapshot(self) -> list[dict]:
        return [
            {"name": tab.get_name(), "widget_layout": canvas.layout_snapshot()}
            for tab, canvas in zip(self._tabs, self._canvases)
        ]

    @property
    def active_index(self) -> int: return self._active