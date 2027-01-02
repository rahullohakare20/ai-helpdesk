from typing import Literal

from pydantic import BaseModel


class Grounding(BaseModel):
    """The judge's opinion: is every statement backed by the articles?"""

    supported: bool
    unsupported_claims: list[str]


class RequestOnly(BaseModel):
    """The judge's opinion: does the reply do nothing except ask for details?"""

    only_asks_for_details: bool


class AnswerCheck(BaseModel):
    """The judge's opinion: may this answer go to the customer without a person?"""

    supported_by_articles: bool
    answers_everything: bool
    needs_staff_action: bool


class Rewrite(BaseModel):
    query: str


class RiskCheck(BaseModel):
    category: Literal["none", "security", "legal", "outage"]
