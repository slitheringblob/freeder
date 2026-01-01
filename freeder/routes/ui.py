from __future__ import annotations

from pathlib import Path
from urllib.parse import quote_plus

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from freeder.services.feed import FeedAggregator, group_entries_by_day
from freeder.services.state import AppState
from freeder.services.store import SourceStore


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

store = SourceStore(DATA_DIR / "sources.json")
aggregator = FeedAggregator()
state = AppState(DATA_DIR / "state.json")

router = APIRouter()


def _base_context(
    request: Request,
    active_page: str,
    message: str | None = None,
    errors: list[str] | None = None,
) -> dict:
    context = {
        "request": request,
        "message": message,
        "errors": errors or [],
        "active_page": active_page,
    }
    context.update(state.context())
    return context


def _render_feeds(
    request: Request,
    message: str | None = None,
    custom_errors: list[str] | None = None,
) -> HTMLResponse:
    sources = store.list_sources()
    entries, fetch_errors = aggregator.fetch_all(sources)
    latest_published = next((item.published for item in entries if item.published), None)
    state.update_latest_published(latest_published)

    errors = list(custom_errors or [])
    errors.extend(fetch_errors)

    context = _base_context(request, "feeds", message=message, errors=errors)
    context.update(
        {
            "sources": sources,
            "entries": entries,
            "day_sections": group_entries_by_day(entries),
            "initial_token": entries[0].token if entries else "",
        }
    )
    return templates.TemplateResponse("feeds.html", context)


def _render_sources(
    request: Request,
    message: str | None = None,
    custom_errors: list[str] | None = None,
) -> HTMLResponse:
    context = _base_context(request, "sources", message=message, errors=custom_errors)
    context.update({"sources": store.list_sources()})
    return templates.TemplateResponse("sources.html", context)


@router.get("/", include_in_schema=False)
async def root() -> RedirectResponse:
    return RedirectResponse(url="/feeds")


@router.get("/feeds", response_class=HTMLResponse)
async def feeds_page(request: Request, message: str | None = None) -> HTMLResponse:
    return _render_feeds(request, message=message)


@router.get("/sources", response_class=HTMLResponse)
async def sources_page(request: Request, message: str | None = None) -> HTMLResponse:
    return _render_sources(request, message=message)


@router.post("/sources/add", response_class=HTMLResponse)
async def add_source(
    request: Request,
    label: str = Form(...),
    url: str = Form(...),
) -> HTMLResponse:
    try:
        store.add_source(label, url)
    except ValueError as exc:
        return _render_sources(request, custom_errors=[str(exc)])

    message = quote_plus("Source added.")
    return RedirectResponse(url=f"/sources?message={message}", status_code=303)


@router.post("/sources/remove", response_class=HTMLResponse)
async def remove_source(request: Request, url: str = Form(...)) -> HTMLResponse:
    try:
        store.remove_source(url)
    except ValueError as exc:
        return _render_sources(request, custom_errors=[str(exc)])

    message = quote_plus("Source removed.")
    return RedirectResponse(url=f"/sources?message={message}", status_code=303)


@router.post("/refresh")
async def refresh_feeds(view: str = Form("feeds")) -> RedirectResponse:
    state.mark_refreshed()
    target = "sources" if view == "sources" else "feeds"
    message = quote_plus("Feeds refreshed.")
    return RedirectResponse(url=f"/{target}?message={message}", status_code=303)
