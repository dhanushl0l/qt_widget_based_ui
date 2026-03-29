"""
tetris_widget.py
A fully playable classic Tetris clone for the dashboard.
Use Arrow Keys to move and rotate, Space to drop.
"""

import random
from PySide6.QtCore import QPoint, QRectF, QTimer, Qt
from PySide6.QtGui import QColor, QFont, QKeyEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QGraphicsItem, QGraphicsRectItem, QGraphicsScene, QGraphicsView,
    QHBoxLayout, QLabel, QVBoxLayout, QWidget,
)

from dashboard import DashboardWidget
from theme import current_theme

# ─────────────────────────────────────────────────────────────────────────────
#  Tetromino Shapes & Colors
# ─────────────────────────────────────────────────────────────────────────────
# Shapes are defined as lists of coordinates (x, y) relative to a center point (0,0)
SHAPES = {
    'I': [[(0, -1), (0, 0), (0, 1), (0, 2)], [( -1, 0), (0, 0), (1, 0), (2, 0)]],
    'J': [[(-1, -1), (0, -1), (0, 0), (0, 1)], [(1, -1), (1, 0), (0, 0), (-1, 0)],
          [(1, 1), (0, 1), (0, 0), (0, -1)], [(-1, 1), (-1, 0), (0, 0), (1, 0)]],
    'L': [[(1, -1), (0, -1), (0, 0), (0, 1)], [(1, 1), (1, 0), (0, 0), (-1, 0)],
          [(-1, 1), (0, 1), (0, 0), (0, -1)], [(-1, -1), (-1, 0), (0, 0), (1, 0)]],
    'O': [[(0, 0), (1, 0), (0, 1), (1, 1)]],
    'S': [[(0, -1), (0, 0), (1, 0), (1, 1)], [(1, 0), (0, 0), (0, 1), (-1, 1)]],
    'T': [[(-1, 0), (0, 0), (1, 0), (0, 1)], [(0, -1), (0, 0), (0, 1), (-1, 0)],
          [(-1, 0), (0, 0), (1, 0), (0, -1)], [(0, -1), (0, 0), (0, 1), (1, 0)]],
    'Z': [[(1, -1), (1, 0), (0, 0), (0, 1)], [(-1, 0), (0, 0), (0, 1), (1, 1)]],
}

# Theme-agnostic vibrant colors for the blocks
COLORS = {
    'I': "#00ffff", 'J': "#0000ff", 'L': "#ff7f00", 'O': "#ffff00",
    'S': "#00ff00", 'T': "#800080", 'Z': "#ff0000",
}

BOARD_WIDTH = 10
BOARD_HEIGHT = 20
BLOCK_SIZE = 24


# ─────────────────────────────────────────────────────────────────────────────
#  Tetris Game Engine / View
# ─────────────────────────────────────────────────────────────────────────────

class _TetrisBoard(QGraphicsView):
    def __init__(self, parent_widget) -> None:
        super().__init__()
        self.parent_widget = parent_widget
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumSize(BOARD_WIDTH * BLOCK_SIZE + 4, BOARD_HEIGHT * BLOCK_SIZE + 4)
        
        # Turn off scrollbars
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFrameShape(QGraphicsView.NoFrame)

        self._scene = QGraphicsScene(self)
        self._scene.setSceneRect(0, 0, BOARD_WIDTH * BLOCK_SIZE, BOARD_HEIGHT * BLOCK_SIZE)
        self.setScene(self._scene)

        # Game State
        self.board = [[None for _ in range(BOARD_WIDTH)] for _ in range(BOARD_HEIGHT)]
        self.score = 0
        self.is_paused = False
        self.is_game_over = False

        # Current falling piece
        self.cur_shape_name = ''
        self.cur_rotation = 0
        self.cur_pos = QPoint(0, 0)
        self.cur_blocks: list[QGraphicsRectItem] = []

        # Game loop timer
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._game_tick)
        self._drop_speed = 500

    def start_game(self) -> None:
        self.board = [[None for _ in range(BOARD_WIDTH)] for _ in range(BOARD_HEIGHT)]
        self._scene.clear()
        self.score = 0
        self.is_game_over = False
        self.is_paused = False
        self._drop_speed = 500
        self.parent_widget.update_score(self.score)
        self._spawn_piece()
        self.timer.start(self._drop_speed)

    def _spawn_piece(self) -> None:
        self.cur_shape_name = random.choice(list(SHAPES.keys()))
        self.cur_rotation = 0
        self.cur_pos = QPoint(BOARD_WIDTH // 2 - 1, 1) # Start near top center
        
        color = QColor(COLORS[self.cur_shape_name])
        self.cur_blocks = []
        
        # Check for immediate game over
        if not self._check_collision(self.cur_pos, self.cur_rotation):
            self._game_over()
            return

        for _ in range(4):
            rect = QGraphicsRectItem(0, 0, BLOCK_SIZE, BLOCK_SIZE)
            rect.setBrush(color)
            rect.setPen(QPen(QColor("#000000"), 1))
            self._scene.addItem(rect)
            self.cur_blocks.append(rect)
            
        self._update_piece_visuals()

    def _update_piece_visuals(self) -> None:
        coords = SHAPES[self.cur_shape_name][self.cur_rotation]
        for i in range(4):
            dx, dy = coords[i]
            x = (self.cur_pos.x() + dx) * BLOCK_SIZE
            y = (self.cur_pos.y() + dy) * BLOCK_SIZE
            self.cur_blocks[i].setPos(x, y)

    def _check_collision(self, pos: QPoint, rotation: int) -> bool:
        coords = SHAPES[self.cur_shape_name][rotation]
        for dx, dy in coords:
            nx = pos.x() + dx
            ny = pos.y() + dy
            # Hit walls or floor
            if nx < 0 or nx >= BOARD_WIDTH or ny >= BOARD_HEIGHT:
                return False
            # Hit existing blocks (ignore blocks above the screen)
            if ny >= 0 and self.board[ny][nx] is not None:
                return False
        return True

    def _lock_piece(self) -> None:
        coords = SHAPES[self.cur_shape_name][self.cur_rotation]
        for i in range(4):
            dx, dy = coords[i]
            x = self.cur_pos.x() + dx
            y = self.cur_pos.y() + dy
            if y >= 0:
                self.board[y][x] = self.cur_blocks[i]
                
        self.cur_blocks.clear()
        self._clear_lines()
        self._spawn_piece()

    def _clear_lines(self) -> None:
        lines_cleared = 0
        y = BOARD_HEIGHT - 1
        while y >= 0:
            if all(self.board[y]):
                # Remove blocks from scene
                for x in range(BOARD_WIDTH):
                    self._scene.removeItem(self.board[y][x])
                # Shift board down
                for drop_y in range(y, 0, -1):
                    self.board[drop_y] = self.board[drop_y - 1][:]
                    for block in self.board[drop_y]:
                        if block:
                            block.moveBy(0, BLOCK_SIZE)
                self.board[0] = [None for _ in range(BOARD_WIDTH)]
                lines_cleared += 1
            else:
                y -= 1

        if lines_cleared > 0:
            self.score += (lines_cleared ** 2) * 100
            self.parent_widget.update_score(self.score)
            # Speed up slightly
            self._drop_speed = max(100, int(self._drop_speed * 0.95))
            self.timer.setInterval(self._drop_speed)

    def _game_tick(self) -> None:
        if self.is_paused or self.is_game_over:
            return
            
        new_pos = self.cur_pos + QPoint(0, 1)
        if self._check_collision(new_pos, self.cur_rotation):
            self.cur_pos = new_pos
            self._update_piece_visuals()
        else:
            self._lock_piece()

    def _drop_to_bottom(self) -> None:
        while self._check_collision(self.cur_pos + QPoint(0, 1), self.cur_rotation):
            self.cur_pos += QPoint(0, 1)
        self._update_piece_visuals()
        self._lock_piece()

    def _game_over(self) -> None:
        self.is_game_over = True
        self.timer.stop()
        text = self._scene.addText("GAME OVER")
        text.setDefaultTextColor(QColor("#ff0000"))
        text.setFont(QFont("Courier New", 20, QFont.Bold))
        text.setPos(self._scene.width()/2 - text.boundingRect().width()/2, 
                    self._scene.height()/2 - text.boundingRect().height()/2)

    # ── Controls ──────────────────────────────────────────────────────────────

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if self.is_game_over:
            if event.key() == Qt.Key_Return or event.key() == Qt.Key_Enter:
                self.start_game()
            return

        if event.key() == Qt.Key_P:
            self.is_paused = not self.is_paused
            return

        if self.is_paused or not self.cur_blocks:
            return

        key = event.key()
        new_pos = QPoint(self.cur_pos)
        new_rot = self.cur_rotation

        if key == Qt.Key_Left:
            new_pos.setX(new_pos.x() - 1)
        elif key == Qt.Key_Right:
            new_pos.setX(new_pos.x() + 1)
        elif key == Qt.Key_Down:
            new_pos.setY(new_pos.y() + 1)
        elif key == Qt.Key_Up:
            new_rot = (new_rot + 1) % len(SHAPES[self.cur_shape_name])
        elif key == Qt.Key_Space:
            self._drop_to_bottom()
            return
        else:
            super().keyPressEvent(event)
            return

        if self._check_collision(new_pos, new_rot):
            self.cur_pos = new_pos
            self.cur_rotation = new_rot
            self._update_piece_visuals()

    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:
        th = current_theme()
        # Draw board background
        painter.fillRect(rect, QColor(th.get("bg_cell", "#0a0c1a")))
        
        # Draw subtle grid lines
        painter.setPen(QPen(QColor(th.get("border_dim", "#141828")), 1))
        for x in range(0, int(self._scene.width()), BLOCK_SIZE):
            painter.drawLine(x, 0, x, int(self._scene.height()))
        for y in range(0, int(self._scene.height()), BLOCK_SIZE):
            painter.drawLine(0, y, int(self._scene.width()), y)


# ─────────────────────────────────────────────────────────────────────────────
#  Tetris Dashboard Wrapper
# ─────────────────────────────────────────────────────────────────────────────

class TetrisWidget(DashboardWidget):
    WIDGET_TYPE   = "Tetris"
    DEFAULT_SIZE  = "3x3"
    ALLOWED_SIZES = ["3x3", "4x3", "4x4"]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("TETRIS", parent)

    def _setup_content(self, parent: QWidget) -> None:
        outer = QVBoxLayout(parent)
        outer.setContentsMargins(8, 4, 8, 8)
        outer.setSpacing(4)

        # Top Info Row (Score + Instructions)
        info_row = QWidget()
        il = QHBoxLayout(info_row)
        il.setContentsMargins(0, 0, 0, 0)
        
        self.score_lbl = QLabel("SCORE: 0")
        self.score_lbl.setFont(QFont("Courier New", 12, QFont.Bold))
        self.score_lbl.setStyleSheet("color: #00c0a0;") # OK color
        
        hint_lbl = QLabel("Arrows: Move/Rotate | Space: Drop | P: Pause")
        hint_lbl.setFont(QFont("Courier New", 8))
        hint_lbl.setStyleSheet("color: #6b7280;") # Dim color
        hint_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        il.addWidget(self.score_lbl)
        il.addWidget(hint_lbl)
        outer.addWidget(info_row)

        # The Game Board
        self.board_view = _TetrisBoard(self)
        
        # Center the board in the widget space
        container = QWidget()
        cl = QHBoxLayout(container)
        cl.setContentsMargins(0,0,0,0)
        cl.addStretch()
        cl.addWidget(self.board_view)
        cl.addStretch()
        
        outer.addWidget(container, 1)

    def update_score(self, score: int) -> None:
        self.score_lbl.setText(f"SCORE: {score}")

    def onData(self, data: dict) -> None:
        # Game doesn't need telemetry data
        pass

    def showEvent(self, event) -> None:
        super().showEvent(event)
        # Auto-start when the widget appears
        if not self.board_view.timer.isActive() and not self.board_view.is_game_over:
            self.board_view.start_game()