from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from PySide6.QtGui import QColor
import tomllib

from widgets.core.continerpage import ContainerPageTab

if TYPE_CHECKING:
    pass

_themes: "ThemeManager | None" = None


def current_theme() -> dict:
    return _themes.current() if _themes else ThemeManager._FALLBACK


class ThemeManager:
    _FALLBACK: dict[str, Any] = {
        "label": "NAVAL DARK",
        "bg_deep":     "#06080f", "bg_panel":    "#090c18", "bg_widget":   "#0b0e1c",
        "bg_titlebar": "#070910", "bg_cell":     "#0a0c1a",
        "border_dim":  "#141828", "border_mid":  "#1e2440", "border_accent":"#2a3a88",
        "accent":      "#00c8e0", "accent_dim":  "#004860", "accent_glow":  "#00a0c0",
        "tab_active_bg":  "#003a4d",
        "tab_active_fg":  "#00e8ff",
        "tab_inactive_fg":"#2a4a6a",
        "text_bright": "#c8deff", "text_mid":    "#6888b8",
        "text_dim":    "#2a3460", "text_hint":   "#141e40",
        "ok":    "#00c0a0", "warn":   "#e06030", "live":   "#00d870",
        "needle":"#ff5040", "g_bar":  "#00c0ff", "canvas_dot": "#181e38",
        "ghost_ok_fill": [0, 200, 180,  46], "ghost_ok_bord": [0, 220, 200, 215],
        "ghost_no_fill": [255, 50,  50,  40], "ghost_no_bord": [255, 70,  50, 215],
    }

    def __init__(self, path: Path, initial_name: str) -> None:
        self._path   = path
        self._themes = self._load()
        self._order  = list(self._themes.keys())
        self._idx    = self._order.index(initial_name) if initial_name in self._order else 0
        self._ss_cache: str | None = None

    def _load(self) -> dict[str, dict]:
        if self._path.exists():
            try:
                with self._path.open("rb") as fh:
                    raw = tomllib.load(fh)
                themes = raw.get("themes", {})
                if themes:
                    out: dict[str, dict] = {}
                    for n, td in themes.items():
                        merged = dict(self._FALLBACK)
                        merged.update(td)
                        out[n] = merged
                    return out
            except Exception as exc:
                print(f"[ThemeManager] TOML error: {exc}")
        return {"NAVAL DARK": dict(self._FALLBACK)}

    def current(self) -> dict:
        return self._themes[self._order[self._idx]]

    def advance(self) -> dict:
        self._idx = (self._idx + 1) % len(self._order)
        self._ss_cache = None
        return self.current()

    @property
    def active_name(self) -> str:
        return self._order[self._idx]

    def ghost_color(self, key: str) -> QColor:
        raw = self.current().get(key, [128, 128, 128, 80])
        return QColor(int(raw[0]), int(raw[1]), int(raw[2]), int(raw[3]))

    def get_stylesheet(self) -> str:
        if self._ss_cache is None:
            self._ss_cache = build_stylesheet()
        return self._ss_cache

    def invalidate_cache(self) -> None:
        self._ss_cache = None


# ─────────────────────────────────────────────────────────────────────────────
#  STYLESHEET
# ─────────────────────────────────────────────────────────────────────────────

def build_stylesheet() -> str:
    th = current_theme()

    tab_active_fg   = th.get("tab_active_fg",   "#00e8ff")
    tab_inactive_fg = th.get("tab_inactive_fg", "#2a4a6a")

    BTN_H      = 38
    BTN_FONT   = 'bold 10px "Courier New"'
    PAGE_TAB_H = 34

    return f"""
* {{ outline: 0; }}
QMainWindow, QWidget {{ background: transparent; color: {th['text_mid']}; }}

/* ══ HEADER ══════════════════════════════════════════════════════════════════ */
QWidget#HeaderBar {{
    background: {th['bg_deep']};
    border-bottom: 1px solid {th['border_mid']};
    min-height: 0px;
}}

/* Labels — no extra padding, vertical centering handled by QHBoxLayout */
QLabel#HeaderLogo {{ color: {th['border_accent']}; font: bold 22px "Courier New"; }}
QLabel#AppName    {{ color: {th['text_bright']};  font: bold 12px "Courier New"; letter-spacing: 4px; }}
QLabel#AppSub     {{ color: {th['text_dim']};     font: 9px "Courier New"; }}
QLabel#Ticker     {{ color: {th['text_dim']};     font: 9px "Courier New"; }}
QLabel#LiveBadge  {{ color: {th['live']};         font: bold 10px "Courier New"; }}

/* ══ HEADER BUTTONS ══════════════════════════════════════════════════════════
   Vertical position = Python wrapper (stretch above, nothing below).
   Buttons touch the header bottom border — no bottom margin/padding.        */
QPushButton#AddBtn,
QPushButton#LockBtn,
QPushButton#ThemeBtn {{
    background: {th['bg_panel']};
    font: {BTN_FONT};
    min-height: {BTN_H}px;
    max-height: {BTN_H}px;
    letter-spacing: 1px;
    margin: 0px;
    padding-bottom: 0px;
    border: 1px solid {th['border_dim']};
    border-top-left-radius:     6px;
    border-top-right-radius:    6px;
    border-bottom-left-radius:  0px;
    border-bottom-right-radius: 0px;
}}
QPushButton#AddBtn:hover,
QPushButton#LockBtn:hover,
QPushButton#ThemeBtn:hover {{
    background: {th['bg_widget']};
    border-color: {th['accent']};
    color: {th['text_bright']};
}}
QPushButton#AddBtn,
QPushButton#LockBtn {{
    color: {th['text_mid']};
    padding: 0 18px;
    min-width: 60px;
}}
QPushButton#ThemeBtn {{
    color: {th['accent']};
    padding: 0 32px 0 14px;
    min-width: 80px;
}}
QPushButton#AddBtn:disabled {{
    color: {th['text_hint']};
    border-color: {th['border_dim']};
    background: {th['bg_deep']};
}}
QPushButton#LockBtn[active=true]:hover {{ background: #280e00; }}

/* ══ OUTER PAGE TAB STRIP ════════════════════════════════════════════════════ */
QWidget#PageTabStrip {{
    background: transparent;
    margin: 0px;
    padding: 0px;
}}

/* ══ OUTER PAGE TABS ═════════════════════════════════════════════════════════ */
QWidget#PageTab {{
    background: transparent;
    border: 1px solid transparent;
    border-top-left-radius:     5px;
    border-top-right-radius:    5px;
    border-bottom-left-radius:  0px;
    border-bottom-right-radius: 0px;
    min-height: {PAGE_TAB_H}px;
    max-height: {PAGE_TAB_H}px;
    margin: 0px;
    padding: 0 2px;
}}
QWidget#PageTab:hover {{
    background: {th['bg_panel']};
    border-color: {th['border_dim']};
}}
QWidget#PageTab[active=true] {{
    background: {th['bg_widget']};
    border: 1px solid {th['border_mid']};
    border-bottom: none;
    border-top-left-radius:     5px;
    border-top-right-radius:    5px;
    border-bottom-left-radius:  0px;
    border-bottom-right-radius: 0px;
}}
QPushButton#PageTabLabel {{
    border: none;
    background: transparent;
    color: {tab_inactive_fg};
    text-align: left;
    padding-left: 14px;
    padding-right: 28px;
    font: bold 10px "Courier New";
    letter-spacing: 1px;
    border-top-left-radius:     5px;
    border-top-right-radius:    5px;
    border-bottom-left-radius:  0px;
    border-bottom-right-radius: 0px;
    margin: 0px;
}}
QPushButton#PageTabLabel:hover {{ color: {th['text_mid']}; }}
QWidget#PageTab[active=true] QPushButton#PageTabLabel {{ color: {tab_active_fg}; }}

QLineEdit#PageTabEdit {{
    background: {th['bg_deep']}; color: {th['accent']};
    border: 1px solid {th['accent_dim']}; border-radius: 2px;
    font: bold 8px "Courier New"; padding: 1px 3px;
}}
QPushButton#PageTabClose {{
    background: transparent; color: {tab_inactive_fg}; border: none;
    font: bold 11px "Courier New"; border-radius: 3px; padding: 0;
}}
QPushButton#PageTabClose:hover {{ background: #aa1010; color: #fff; }}
QPushButton#PageAddBtn {{
    background: {th['bg_panel']}; color: {th['accent']};
    margin-left: 1px;
    border: 0px solid {th['border_dim']}; border-radius: 4px;
    heigh: 100%;
    font: bold 14px "Courier New"; padding: 0;
}}
QPushButton#PageAddBtn:hover {{ background: {th['bg_widget']}; border-color: {th['accent_dim']}; }}

/* ══ PICKER ══════════════════════════════════════════════════════════════════ */
QWidget#PickerPanel {{ background: {th['bg_panel']}; border-bottom: 1px solid {th['border_dim']}; }}
QLabel#PickerLabel  {{ color: {th['text_dim']};  font: 8px "Courier New"; letter-spacing: 2px; }}
QFrame#PickerCard   {{ background: {th['bg_widget']}; border: 1px solid {th['border_mid']}; border-radius: 6px; }}
QFrame#PickerCard:hover {{ background: {th['bg_panel']}; border-color: {th['accent_dim']}; }}
QLabel#CardIcon {{ font: 20px; }}
QLabel#CardName {{ color: {th['text_mid']}; font: bold 9px "Courier New"; letter-spacing: 1px; }}
QLabel#CardHint {{ color: {th['text_hint']}; font: 7px "Courier New"; }}

/* ══ DASHBOARD WIDGET chrome ═════════════════════════════════════════════════ */
QFrame#DashboardWidget {{
    background: {th['bg_widget']};
    border: 1px solid {th['border_mid']};
    border-radius: 8px;
}}
QWidget#TitleBar {{ background: {th['bg_titlebar']}; border-radius: 7px 7px 0 0; }}
QLabel#GripDots   {{ color: {th['border_mid']}; font: 12px "Courier New"; }}
QLabel#TitleLabel {{ color: {th['text_mid']}; font: bold 9px "Courier New"; letter-spacing: 2px; }}
QPushButton#SzBadge {{
    background: {th['bg_panel']}; color: {th['text_dim']};
    border: 2px solid {th['border_mid']}; border-radius: 4px;
    font: bold 8px "Courier New"; letter-spacing: 1px;
    min-width: 38px; min-height: 22px;
}}
QPushButton#SzBadge:hover {{
    background: {th['bg_widget']}; color: {th['accent']}; border-color: {th['accent_dim']};
}}
QLabel#LiveDot {{ color: transparent; font: 8px "Courier New"; max-width: 0px; }}
QPushButton#CloseBtn {{
    background: transparent; color: {th['text_dim']};
    border: 1px solid {th['border_dim']}; font: bold 10px "Courier New";
    border-radius: 11px; min-width: 24px; min-height: 24px;
}}
QPushButton#CloseBtn:hover {{ background: #cc1010; color: #fff; border-color: #cc1010; }}
QFrame#WDivider  {{ color: {th['border_dim']}; max-height: 1px; }}
QWidget#WContent {{ background: transparent; }}

/* ══ CONTAINER WIDGET shell ══════════════════════════════════════════════════ */
QFrame#ContainerWidget {{
    background: {th['bg_deep']}; border: 1px solid {th['border_accent']}; border-radius: 8px;
}}
QWidget#ContainerBar {{
    background: transparent; border-bottom: 1px solid {th['border_accent']}; border-radius: 7px 7px 0 0;
}}
QLabel#ContainerTitle {{ color: {th['accent']}; font: bold 9px "Courier New"; letter-spacing: 3px; }}
QWidget#CtnTabBar {{ background: {th['bg_deep']}; border-bottom: 2px solid {th['border_accent']}; }}

/* ══ CONTAINER PAGE TABS ═════════════════════════════════════════════════════ */
QWidget#CtnPageTab {{
    background: transparent; border: 1px solid transparent;
    border-top-left-radius: 5px; border-top-right-radius: 5px;
    border-bottom-left-radius: 0px; border-bottom-right-radius: 0px;
    min-height: {ContainerPageTab.TAB_H}px; padding: 0 2px;
}}
QWidget#CtnPageTab:hover {{ background: {th['bg_panel']}; border-color: {th['border_dim']}; }}
QWidget#CtnPageTab[active=true] {{
    background: {th['bg_widget']}; border: 1px solid {th['border_mid']}; border-bottom: none;
    border-top-left-radius: 5px; border-top-right-radius: 5px;
    border-bottom-left-radius: 0px; border-bottom-right-radius: 0px;
}}
QLabel#CtnTabBadge {{
    background: {th['border_dim']}; color: {tab_inactive_fg};
    border-radius: 8px; font: bold 9px "Courier New"; qproperty-alignment: AlignCenter;
}}
QLabel#CtnTabBadge[active=true] {{ background: {th['accent']}; color: {th['bg_deep']}; }}
QLabel#CtnTabLabel {{ color: {tab_inactive_fg}; font: bold 10px "Courier New"; letter-spacing: 1px; }}
QLabel#CtnTabLabel[active=true] {{ color: {tab_active_fg}; font: bold 10px "Courier New"; letter-spacing: 1px; }}
QLineEdit#CtnTabEdit {{
    background: {th['bg_deep']}; color: {th['accent']};
    border: 1px solid {th['accent_dim']}; border-radius: 2px;
    font: bold 9px "Courier New"; padding: 0 3px;
}}
QPushButton#CtnTabClose {{
    background: transparent; color: {tab_inactive_fg}; border: none;
    font: bold 11px "Courier New"; border-radius: 3px; padding: 0;
}}
QPushButton#CtnTabClose:hover {{ background: #991010; color: #fff; }}
QPushButton#CtnAddPageBtn {{
    background: transparent; color: {th['accent_dim']};
    border: 1px solid {th['border_mid']}; border-radius: 4px;
    font: bold 14px "Courier New"; padding: 0; min-width: 22px; min-height: 22px;
}}
QPushButton#CtnAddPageBtn:hover {{
    color: {th['accent']}; border-color: {th['accent']}; background: {th['bg_panel']};
}}
QStackedWidget#CtnStack {{ background: transparent; }}
QWidget#ContainerCanvas {{ background: transparent; }}

/* ══ FIELD ROWS ══════════════════════════════════════════════════════════════ */
QLabel#FName           {{ color: {th['text_dim']}; font: 8px "Courier New"; letter-spacing: 1px; }}
QLabel#FVal            {{ color: {th['ok']};       font: bold 10px "Courier New"; }}
QLabel#FVal[warn=true] {{ color: {th['warn']}; }}
QLabel#FUnit           {{ color: {th['text_dim']}; font: 7px "Courier New"; }}
QLabel#FWarn           {{ color: {th['warn']};     font: bold 9px "Courier New"; }}

/* ══ FOOTER ══════════════════════════════════════════════════════════════════ */
QWidget#Footer   {{ background: {th['bg_deep']}; border-top: 1px solid {th['border_dim']}; }}
QLabel#FooterLbl {{ color: {th['text_hint']}; font: 7px "Courier New"; letter-spacing: 1px; }}
QWidget#Canvas   {{ background: {th['bg_deep']}; }}

/* ══ CONTAINER TAB LABEL BUTTON ══════════════════════════════════════════════ */
QPushButton#CtnTabLabel {{
    border: none; color: {tab_inactive_fg}; text-align: left;
    padding-left: 12px; padding-right: 28px;
    font: bold 10px "Courier New"; letter-spacing: 1px;
    border-top-left-radius: 5px; border-top-right-radius: 5px;
    border-bottom-left-radius: 0px; border-bottom-right-radius: 0px;
    margin: 0px;
}}
QPushButton#CtnTabClose:hover {{ background: #991010; color: #fff; }}
"""