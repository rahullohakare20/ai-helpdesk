from typing import Literal

from pydantic import BaseModel


class Draft(BaseModel):
    """A reply that a person still has to approve."""

    kind: Literal["answer", "question"]  # question: we need more details first
    reply: str
    article_ids: list[str]  # which help articles the reply relies on
