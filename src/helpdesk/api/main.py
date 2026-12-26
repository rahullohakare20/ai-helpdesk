from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from helpdesk.config import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    get_settings()  # fail at startup, not on the first customer request
    yield


app = FastAPI(title="Helpdesk Copilot", lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, str]:
    """Is the process alive? This request does not touch the database.
    Because, otherwise it will wake up neon and we will end up with free quota exhaustion.""" 
    return {"status": "ok"}