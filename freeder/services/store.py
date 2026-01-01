from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List
from urllib.parse import urlparse


class SourceStore:
    """Manage RSS/Atom source persistence."""

    def __init__(self, file_path: Path) -> None:
        self.file_path = file_path
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.file_path.exists():
            self._write([])

    def list_sources(self) -> List[Dict[str, str]]:
        try:
            data = json.loads(self.file_path.read_text())
        except (json.JSONDecodeError, FileNotFoundError):
            data = []
            self._write(data)
        return data

    def add_source(self, label: str, url: str) -> None:
        label = label.strip()
        url = self._normalize_url(url)
        if not label:
            raise ValueError("Source name is required.")
        if not url:
            raise ValueError("Source URL is required.")

        sources = self.list_sources()
        if any(source["url"] == url for source in sources):
            raise ValueError("That source already exists.")

        sources.append({"label": label, "url": url})
        self._write(sources)

    def remove_source(self, url: str) -> None:
        url = self._normalize_url(url)
        sources = self.list_sources()
        updated = [source for source in sources if source["url"] != url]
        if len(updated) == len(sources):
            raise ValueError("Source not found.")
        self._write(updated)

    def _write(self, data: List[Dict[str, str]]) -> None:
        temp_path = self.file_path.with_suffix(".tmp")
        temp_path.write_text(json.dumps(data, indent=2))
        temp_path.replace(self.file_path)

    @staticmethod
    def _normalize_url(url: str) -> str:
        url = url.strip()
        if not url:
            return ""
        parsed = urlparse(url)
        if not parsed.scheme:
            return f"https://{url}"
        return url
