from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from langchain_core.tracers.langchain import wait_for_all_tracers

from helpdesk.adapters.tracing import setup_tracing
from helpdesk.api import routes_customer, routes_review, routes_tickets
from helpdesk.api.dependencies import Repo
from helpdesk.api.protect import protect
from helpdesk.config import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    get_settings()  # fail at startup, not on the first customer request
    tracing = setup_tracing()
    yield
    if tracing:
        wait_for_all_tracers()  # send what is left before the process stops


app = FastAPI(title="Helpdesk Copilot", lifespan=lifespan)
app.middleware("http")(protect)
app.include_router(routes_customer.router)
app.include_router(routes_tickets.router)
app.include_router(routes_review.router)


@app.get("/ready")
def ready(repo: Repo) -> dict[str, str]:
    """Can we do real work? Unlike /health, this asks the database."""
    repo.conn.execute("SELECT 1")
    return {"status": "ready"}


@app.get("/health")
def health() -> dict[str, str]:
    """Is the process alive? Deliberately does not touch the database."""
    return {"status": "ok"}


# The review screen, once built (npm run build). Mounted last, so it can never
# hide an API route. The files are public; every API call still needs the key.
WEB = Path("web/dist")
if WEB.is_dir():

    @app.get("/customer", include_in_schema=False)
    def customer_screen() -> FileResponse:
        return FileResponse(WEB / "index.html")  # same app, it reads the address

    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
