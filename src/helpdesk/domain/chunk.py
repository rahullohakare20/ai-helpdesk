from typing import Literal

from pydantic import BaseModel


class Chunk(BaseModel):
    """One searchable piece. parent_id points to the full article or ticket."""

    chunk_id: str
    parent_id: str
    source: Literal["article", "ticket"]
    title: str
    text: str