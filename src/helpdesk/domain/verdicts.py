from pydantic import BaseModel


class Grounding(BaseModel):
    """The judge's opinion: is every statement backed by the articles?"""

    supported: bool
    unsupported_claims: list[str]


class RequestOnly(BaseModel):
    """The judge's opinion: does the reply do nothing except ask for details?"""

    only_asks_for_details: bool


class Rewrite(BaseModel):
    query: str
