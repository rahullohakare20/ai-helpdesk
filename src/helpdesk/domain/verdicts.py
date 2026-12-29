from pydantic import BaseModel


class Grounding(BaseModel):
    """The judge's opinion: is every statement backed by the articles?"""

    supported: bool
    unsupported_claims: list[str]
