# Freeder

FastAPI-based RSS feed reader with a pure HTML UI. Navigate between dedicated
Feeds and Sources pages via the built-in sidebar, refresh every source from
either page, and keep your custom list of feeds persisted in `data/sources.json`.
Timestamp badges show when the feeds were last refreshed and when the latest
story arrived (persisted via `data/state.json`).

Quick start:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r freeder/requirements.txt
uvicorn freeder.app:app --reload
```

Then open `http://127.0.0.1:8000` (redirects to `/feeds`).

See `freeder/README.md` for more details about the project layout and optional
commands.
