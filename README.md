# Freeder

FastAPI-based RSS feed reader with a pure HTML UI. Navigate between dedicated
Feeds and Sources pages via the built-in sidebar, scan an inbox-style list that
groups stories by day, and open a split-pane preview for the selected headline.
Refresh every source from either page and keep your custom list of feeds
persisted in `data/sources.json`. Timestamp badges (backed by `data/state.json`)
show when the feeds were last refreshed and when a new story landed. Collapse
the sidebar or the reader pane whenever you want extra space.

Quick start:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r freeder/requirements.txt
uvicorn freeder.app:app --reload

# or run the module directly
python -m freeder.app
```

Then open `http://127.0.0.1:8000` (redirects to `/feeds`).

See `freeder/README.md` for more details about the project layout and optional
commands.
