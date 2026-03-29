from PySide6.QtCore import QPoint
from statemanager import StateManager
import config

WIDGET_REGISTRY: dict[str, type] = {}
WIDGET_ICONS:    dict[str, str]   = {}

def _init_grid_constants(state: StateManager) -> None:
    config.GRID_COLS = int(state.get("grid", "cols", default=10))
    config.GRID_ROWS = int(state.get("grid", "rows", default=7))
    config.GAP       = int(state.get("grid", "gap",  default=8))
    config.PAD       = int(state.get("grid", "pad",  default=10))

def grid_to_px(col: int, row: int, cw: int, ch: int) -> QPoint:
    return QPoint(config.PAD + col * (cw + config.GAP), config.PAD + row * (ch + config.GAP))

def px_to_grid(x: int, y: int, cw: int, ch: int) -> tuple[int, int]:
    denom_c = max(1, cw + config.GAP)
    denom_r = max(1, ch + config.GAP)
    return round((x - config.PAD) / denom_c), round((y - config.PAD) / denom_r)

def size_px(gcols: int, grows: int, cw: int, ch: int) -> tuple[int, int]:
    return gcols * cw + (gcols - 1) * config.GAP, grows * ch + (grows - 1) * config.GAP