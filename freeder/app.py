from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple
from urllib.parse import quote_plus, urlparse

import feedparser
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
SOURCES_FILE = DATA_DIR / "sources.json"
STATE_FILE = DATA_DIR / "state.json"
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


class SourceStore:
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


class FeedAggregator:
    _TAG_PATTERN = re.compile(r"<[^>]+>")
    def __init__(self, per_source_limit: int = 5) -> None:
        self.per_source_limit = per_source_limit

    def fetch_all(self, sources: List[Dict[str, str]]) -> Tuple[List[Dict[str, Any]], List[str]]:
        entries: List[Dict[str, Any]] = []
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
                entries.append(
                    {
                        "title": entry.get("title") or "Untitled",
                        "link": entry.get("link") or source["url"],
                        "summary": self._clean_summary(entry.get("summary", "")),
                        "source": source["label"],
                        "published": published_dt,
                        "published_display": self._format_datetime(published_dt),
                    }
                )

        entries.sort(
            key=lambda item: item["published"]
            or datetime.min.replace(tzinfo=timezone.utc),
            reverse=True,
        )
        return entries, errors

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
    def _clean_summary(cls, text: str) -> str:
        if not text:
            return ""
        stripped = cls._TAG_PATTERN.sub("", text)
        return stripped.strip()


class AppState:
    DEFAULT_STATE = {"last_refreshed": None, "last_updated": None}

    def __init__(self, file_path: Path) -> None:
        self.file_path = file_path
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.file_path.exists():
            self._write(self.DEFAULT_STATE)
        self._state = self._read()

    def _read(self) -> Dict[str, str | None]:
        try:
            data = json.loads(self.file_path.read_text())
        except (json.JSONDecodeError, FileNotFoundError):
            data = self.DEFAULT_STATE.copy()
            self._write(data)
        merged = self.DEFAULT_STATE.copy()
        merged.update(data)
        return merged

    def get(self) -> Dict[str, str | None]:
        self._state = self._read()
        return self._state.copy()

    def update(self, **kwargs: str | None) -> None:
        updated_state = self._state.copy()
        changed = False
        for key, value in kwargs.items():
            if key in updated_state and updated_state[key] != value:
                updated_state[key] = value
                changed = True
        if changed:
            self._write(updated_state)
            self._state = updated_state

    def get_datetime(self, key: str) -> datetime | None:
        return parse_iso_datetime(self._state.get(key))

    def _write(self, data: Dict[str, str | None]) -> None:
        temp_path = self.file_path.with_suffix(".tmp")
        temp_path.write_text(json.dumps(data, indent=2))
        temp_path.replace(self.file_path)


def isoformat(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def parse_iso_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        normalized = value.replace("Z", "+00:00") if value.endswith("Z") else value
        return datetime.fromisoformat(normalized)
    except ValueError:
        return None


def format_state_timestamp(value: str | None) -> str:
    dt = parse_iso_datetime(value)
    if not dt:
        return "Never"
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def build_state_context(app_state: "AppState") -> Dict[str, str]:
    raw_state = app_state.get()
    return {
        "last_refreshed_iso": raw_state["last_refreshed"],
        "last_updated_iso": raw_state["last_updated"],
        "last_refreshed_display": format_state_timestamp(raw_state["last_refreshed"]),
        "last_updated_display": format_state_timestamp(raw_state["last_updated"]),
    }


def update_last_updated(app_state: "AppState", entries: List[Dict[str, Any]]) -> None:
    for entry in entries:
        published_dt = entry.get("published")
        if published_dt:
            current = app_state.get_datetime("last_updated")
            if not current or published_dt > current:
                app_state.update(last_updated=isoformat(published_dt))
            break


app = FastAPI(title="Freeder", description="Minimal FastAPI RSS reader")
store = SourceStore(SOURCES_FILE)
aggregator = FeedAggregator()
app_state = AppState(STATE_FILE)


def render_feeds(
    request: Request,
    message: str | None = None,
    custom_errors: List[str] | None = None,
) -> HTMLResponse:
    sources = store.list_sources()
    entries, fetch_errors = aggregator.fetch_all(sources)
    update_last_updated(app_state, entries)
    errors = list(custom_errors or [])
    errors.extend(fetch_errors)
    context = {
        "request": request,
        "sources": sources,
        "entries": entries,
        "message": message,
        "errors": errors,
        "active_page": "feeds",
    }
    context.update(build_state_context(app_state))
    return templates.TemplateResponse("feeds.html", context)


def render_sources(
    request: Request,
    message: str | None = None,
    custom_errors: List[str] | None = None,
) -> HTMLResponse:
    context = {
        "request": request,
        "sources": store.list_sources(),
        "message": message,
        "errors": list(custom_errors or []),
        "active_page": "sources",
    }
    context.update(build_state_context(app_state))
    return templates.TemplateResponse("sources.html", context)


@app.get("/")
async def root() -> RedirectResponse:
    return RedirectResponse(url="/feeds")


@app.get("/feeds", response_class=HTMLResponse)
async def feeds_page(request: Request, message: str | None = None) -> HTMLResponse:
    return render_feeds(request, message=message)


@app.get("/sources", response_class=HTMLResponse)
async def sources_page(request: Request, message: str | None = None) -> HTMLResponse:
    return render_sources(request, message=message)


@app.post("/sources/add", response_class=HTMLResponse)
async def add_source(
    request: Request,
    label: str = Form(...),
    url: str = Form(...),
) -> HTMLResponse:
    try:
        store.add_source(label, url)
    except ValueError as exc:
        return render_sources(request, custom_errors=[str(exc)])
    message = quote_plus("Source added.")
    return RedirectResponse(url=f"/sources?message={message}", status_code=303)


@app.post("/sources/remove", response_class=HTMLResponse)
async def remove_source(request: Request, url: str = Form(...)) -> HTMLResponse:
    try:
        store.remove_source(url)
    except ValueError as exc:
        return render_sources(request, custom_errors=[str(exc)])
    message = quote_plus("Source removed.")
    return RedirectResponse(url=f"/sources?message={message}", status_code=303)


@app.post("/refresh")
async def refresh_feeds(view: str = Form("feeds")) -> RedirectResponse:
    target = "sources" if view == "sources" else "feeds"
    app_state.update(last_refreshed=isoformat(datetime.now(timezone.utc)))
    message = quote_plus("Feeds refreshed.")
    return RedirectResponse(url=f"/{target}?message={message}", status_code=303)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
