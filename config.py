# ══════════════════════════════════════════════════════════════════════════════
#  GRID CONSTANTS
# ══════════════════════════════════════════════════════════════════════════════

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dashboard import DashboardWidget

GRID_COLS = 10; GRID_ROWS = 7; GAP = 8; PAD = 10
BASE_CELL_W = 100; BASE_CELL_H = 90

SIZES: dict[str, tuple[int, int]] = {
    "1x1": (1,1), "2x1": (2,1), "1x2": (1,2),
    "2x2": (2,2), "3x1": (3,1), "3x2": (3,2),
    "3x3": (3,3), "4x2": (4,2), "4x3": (4,3),
    "5x3": (5,3), "4x4": (4,4),"5x5": (5,4),"5x4": (5,4),"6x6": (6,6),"6x4": (6,4),"7x7": (7,7),"8x5":(8,5),"8x4":(8,4),"7x5":(7,5),"7x4":(7,4)
}
SIZE_CYCLE    = ["1x1","2x1","1x2","2x2","3x1","3x2","3x3","4x2","4x3", "4x4", "5x4","5x5","6x6","7x7","8x5","8x4","7x5","7x4","6x6"]
SIZES_BY_AREA = sorted(SIZES.keys(), key=lambda k: SIZES[k][0]*SIZES[k][1])

_HERE       = Path(__file__).parent
STATE_PATH  = _HERE / "state.toml"
THEMES_PATH = _HERE / "themes.toml"
