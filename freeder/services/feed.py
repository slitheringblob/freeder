from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, Iterable, List, Sequence, Tuple

import feedparser


@dataclass(slots=True)
class FeedEntry:
    token: str
    title: str
    link: str
    summary: str
    source: str
    published: datetime | None
    published_display: str
    day_key: str
    day_label: str


class FeedAggregator:
    _TAG_PATTERN = re.compile(r"<[^>]+>")

    def __init__(self, per_source_limit: int = 5) -> None:
        self.per_source_limit = per_source_limit

    def fetch_all(
        self, sources: Sequence[Dict[str, str]]
    ) -> Tuple[List[FeedEntry], List[str]]:
        entries: List[FeedEntry] = []
        errors: List[str] = []
        for source in sources:
            parsed = feedparser.parse(source["url"])
            if parsed.get("bozo"):
                exception = getattr(parsed, "bozo_exception", None)
                detail = exception.__class__.__name__ if exception else "Unknown error"
                errors.append(f"Failed to read {source['label']}: {detail}")
                continue

            feed_entries = parsed.get("entries", [])[: self.per_source_limit]
            for entry in feed_entries:
                published_dt = self._extract_datetime(entry)
                entries.append(self._build_entry(source, entry, published_dt))

        entries.sort(
            key=lambda item: item.published or datetime.min.replace(tzinfo=timezone.utc),
            reverse=True,
        )
        return entries, errors

    def _build_entry(
        self,
        source: Dict[str, str],
        entry: Dict[str, Any],
        published_dt: datetime | None,
    ) -> FeedEntry:
        link = entry.get("link") or source["url"]
        title = entry.get("title") or "Untitled"
        summary = self._clean_summary(entry.get("summary", ""))
        day_key, day_label = self._day_parts(published_dt)
        token = self._make_token(source["label"], link, published_dt)
        return FeedEntry(
            token=token,
            title=title,
            link=link,
            summary=summary,
            source=source["label"],
            published=published_dt,
            published_display=self._format_datetime(published_dt),
            day_key=day_key,
            day_label=day_label,
        )

    @staticmethod
    def _extract_datetime(entry: Dict[str, Any]) -> datetime | None:
        for key in ("published_parsed", "updated_parsed"):
            struct_time = entry.get(key)
            if struct_time:
                return datetime(*struct_time[:6], tzinfo=timezone.utc)
        return None

    @staticmethod
    def _format_datetime(value: datetime | None) -> str:
        if not value:
            return "Unknown"
        return value.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    @classmethod
    def _day_parts(cls, value: datetime | None) -> Tuple[str, str]:
        if not value:
            return "undated", "Undated"
        day = value.date()
        today = datetime.now(timezone.utc).date()
        if day == today:
            label = "Today"
        elif day == today - timedelta(days=1):
            label = "Yesterday"
        else:
            label = day.strftime("%A, %b %d")
        return day.isoformat(), label

    @classmethod
    def _make_token(
        cls, source_label: str, link: str, published: datetime | None
    ) -> str:
        base = f"{source_label}|{link}|{published.isoformat() if published else ''}"
        digest = hashlib.sha1(base.encode("utf-8")).hexdigest()[:12]
        return f"entry-{digest}"

    @classmethod
    def _clean_summary(cls, text: str) -> str:
        if not text:
            return ""
        stripped = cls._TAG_PATTERN.sub("", text)
        return stripped.strip()


def group_entries_by_day(entries: Iterable[FeedEntry]) -> List[Dict[str, Any]]:
    """Collapse sequential entries that share the same day label."""

    groups: List[Dict[str, Any]] = []
    for entry in entries:
        if groups and groups[-1]["day_key"] == entry.day_key:
            groups[-1]["entries"].append(entry)
            continue
        groups.append(
            {"day_key": entry.day_key, "label": entry.day_label, "entries": [entry]}
        )
    return groups
