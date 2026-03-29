import os
from pathlib import Path
import tempfile
from typing import Any

import tomllib
import tomli_w

class StateManager:
    _DEFAULTS: dict[str, Any] = {
        "version": 10,
        "window":  {"maximized": True, "width": 1400, "height": 860, "x": 100, "y": 60},
        "ui": {
            "locked": False, "picker_expanded": False,
            "active_theme": "NAVAL DARK", "active_page": 0,
        },
        "grid":  {"cols": 10, "rows": 7, "gap": 8, "pad": 10},
        "pages": [{"name": "MAIN", "widget_layout": [
            ["Speedometer", "2x2", 0, 0],
            ["Nav Data",    "2x2", 2, 0],
        ]}],
        "data_source": {
            "mode": "simulated", "host": "192.168.1.100",
            "port": 5000, "reconnect_interval_ms": 3000,
        },
        "alerts": {
            "fog_threshold_pct": 60.0, "g_force_threshold_g": 1.8,
            "yaw_rate_threshold": 35.0,
        },
        "telemetry": {"update_interval_ms": 100, "smoothing_factor": 0.18},
    }

    def __init__(self, path: Path) -> None:
        self._path = path
        self._data = self._load()

    def _load(self) -> dict:
        if self._path.exists():
            try:
                with self._path.open("rb") as fh:
                    return tomllib.load(fh)
            except Exception as exc:
                print(f"[StateManager] TOML error: {exc}")
        return {}

    def _write(self, data: dict[str, Any]) -> None:
        """Atomic write: write to tmp then rename."""
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=self._path.parent, suffix=".toml.tmp")
            try:
                with os.fdopen(fd, "wb") as fh:  # binary mode for tomli_w
                    tomli_w.dump(data, fh)
                os.replace(tmp, self._path)
            except Exception:
                try: os.unlink(tmp)
                except OSError: pass
                raise
        except OSError as exc:
            print(f"[StateManager] Write error: {exc}")

    def save(self) -> None:
        with self._path.open("wb") as fh:
            tomli_w.dump(self._data, fh)

    @staticmethod
    def _deep_merge(base: dict, override: dict) -> dict:
        result = dict(base)
        for k, v in override.items():
            if k in result and isinstance(result[k], dict) and isinstance(v, dict):
                result[k] = StateManager._deep_merge(result[k], v)
            else:
                result[k] = v
        return result

    def get(self, *keys: str, default: Any = None) -> Any:
        node = self._data
        for k in keys:
            if not isinstance(node, dict) or k not in node:
                return default
            node = node[k]
        return node

    def set(self, *keys_and_value) -> None:
        *keys, value = keys_and_value
        node = self._data
        for k in keys[:-1]:
            node = node.setdefault(k, {})
        node[keys[-1]] = value

    def pages(self) -> list[dict]:
        raw = self._data.get("pages")
        if isinstance(raw, list) and raw:
            return raw
        return self._DEFAULTS["pages"]  # type: ignore[return-value]

    def save_pages(self, pages: list[dict]) -> None:
        self._data["pages"] = pages