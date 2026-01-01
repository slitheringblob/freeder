from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional


class AppState:
    """Persist lightweight timing metadata for the reader."""

    DEFAULT_STATE = {"last_refreshed": None, "last_updated": None}

    def __init__(self, file_path: Path) -> None:
        self.file_path = file_path
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.file_path.exists():
            self._write(self.DEFAULT_STATE)
        self._state = self._read()

    def snapshot(self) -> Dict[str, str | None]:
        self._state = self._read()
        return self._state.copy()

    def mark_refreshed(self) -> None:
        self._update_value("last_refreshed", isoformat(datetime.now(timezone.utc)))

    def update_latest_published(self, value: Optional[datetime]) -> None:
        if not value:
            return
        current = parse_iso_datetime(self._state.get("last_updated"))
        if not current or value > current:
            self._update_value("last_updated", isoformat(value))

    def context(self) -> Dict[str, str]:
        snapshot = self.snapshot()
        return {
            "last_refreshed_iso": snapshot["last_refreshed"],
            "last_updated_iso": snapshot["last_updated"],
            "last_refreshed_display": format_timestamp(snapshot["last_refreshed"]),
            "last_updated_display": format_timestamp(snapshot["last_updated"]),
        }

    def _update_value(self, key: str, value: str | None) -> None:
        updated = self._state.copy()
        updated[key] = value
        self._write(updated)
        self._state = updated

    def _read(self) -> Dict[str, str | None]:
        try:
            data = json.loads(self.file_path.read_text())
        except (json.JSONDecodeError, FileNotFoundError):
            data = self.DEFAULT_STATE.copy()
            self._write(data)
        merged = self.DEFAULT_STATE.copy()
        merged.update(data)
        return merged

    def _write(self, data: Dict[str, str | None]) -> None:
        temp_path = self.file_path.with_suffix(".tmp")
        temp_path.write_text(json.dumps(data, indent=2))
        temp_path.replace(self.file_path)


def isoformat(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def parse_iso_datetime(value: str | None) -> Optional[datetime]:
    if not value:
        return None
    try:
        normalized = value.replace("Z", "+00:00") if value.endswith("Z") else value
        return datetime.fromisoformat(normalized)
    except ValueError:
        return None


def format_timestamp(value: str | None) -> str:
    dt = parse_iso_datetime(value)
    if not dt:
        return "Never"
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
