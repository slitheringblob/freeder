from __future__ import annotations

import sys
from pathlib import Path

from fastapi import FastAPI


PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from freeder.routes.ui import router as ui_router


app = FastAPI(title="Freeder", description="Minimal FastAPI RSS reader")
app.include_router(ui_router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("freeder.app:app", host="0.0.0.0", port=8000, reload=True)
