# Freeder

Freeder is a lightweight FastAPI-powered RSS feed reader. It keeps a simple
list of sources you control, fetches the latest stories on demand, and renders
everything with plain server-side HTML.

## Features

- Sidebar navigation with dedicated **Feeds** and **Sources** pages (collapsible)
- Inbox-style feed view that groups stories by day and previews the selected item
- Add or remove RSS/Atom sources with a quick form
- Refresh action is available on both pages and re-fetches every source
- Status badges show when feeds were last refreshed and when a story last updated
- Sources persisted locally in `data/sources.json`, so your list survives restarts

## Getting started

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r freeder/requirements.txt

# Run from the repository root
uvicorn freeder.app:app --reload

# Or run the module directly
python -m freeder.app
```

Visit `http://127.0.0.1:8000` and you'll land on the **Feeds** page. Switch to
the **Sources** page via the sidebar to add or remove feeds. The "Refresh"
button at the top of either page forces a fresh pull from every saved source
and sorts the combined headlines by published date.

### Managing sources manually

Sources are stored in `freeder/data/sources.json`. Each entry is a simple JSON
object with a `label` and `url` field. You can edit this file directly if you
prefer, but changes made through the UI are persisted automatically.

## Project layout

```
freeder/
├── app.py               # FastAPI bootstrap that mounts routers
├── data/
│   ├── sources.json     # Persistent list of RSS sources
│   └── state.json       # Tracks last refresh + latest story timestamp
├── routes/
│   └── ui.py            # FastAPI routes + render helpers
├── services/
│   ├── feed.py          # Feed aggregation + grouping helpers
│   ├── state.py         # Timestamp persistence helpers
│   └── store.py         # Source persistence helpers
├── templates/
│   ├── base.html        # Shared layout + sidebar
│   ├── feeds.html       # Feed list view
│   └── sources.html     # Source management view
└── requirements.txt     # Python dependencies
```

## Notes

- Feed parsing uses `feedparser`; make sure outbound HTTP requests are allowed
  in your environment when refreshing feeds.
- Validation is intentionally simple. If you try to add a duplicate URL or an
  invalid feed, a helpful message will appear above the form.
- Timestamp badges use UTC. `data/state.json` is safe to delete if you want to
  reset the tracking data.
- A few lines of vanilla JS power the inbox selection so that the detail
  preview updates without refreshing the page.
