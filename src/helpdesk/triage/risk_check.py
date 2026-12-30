"""A second opinion on risk, for the wordings the rules do not know."""

from pathlib import Path

from pydantic import ValidationError

from helpdesk.domain.verdicts import RiskCheck
from helpdesk.triage.classifier import wrap_ticket

PROMPT = Path("prompts/risk.md")


def ai_risk(subject: str, body: str, llm, model: str) -> list[str]:
    """It can only add a flag. It can never remove one that a rule raised."""
    answer = llm.complete(
        prompt=wrap_ticket(subject, body),
        system=PROMPT.read_text(encoding="utf-8"),
        model=model,
        schema=RiskCheck,
    )
    try:
        category = RiskCheck.model_validate_json(answer.text).category
    except ValidationError:
        return ["unsure"]  # no clear answer means a person looks
    return [] if category == "none" else [f"{category} (AI)"]
