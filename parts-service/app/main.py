# main.py — the Parts & Teardown service: API under /api/v1, pages at /.
#   uvicorn app.main:app --port 8891
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import auth, config
from app.api import router
from app.db import Session, init_db
from app.ui import app as ui

logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if config.BOOTSTRAP_KEY:
        with Session() as db:
            if not auth.workspace_for_key(db, config.BOOTSTRAP_KEY):
                auth.create_workspace(db, "Fix My MedTech", config.BOOTSTRAP_KEY)
    yield


app = FastAPI(title="Fix My MedTech Parts & Teardown", version="0.1.0", lifespan=lifespan,
              docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)
app.include_router(router)


@app.middleware("http")
async def no_referrer(request, call_next):
    # The session link is a capability: keep it out of Referer headers.
    response = await call_next(request)
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.get("/healthz")
def healthz():
    return {"ok": True}


app.mount("/", ui)
