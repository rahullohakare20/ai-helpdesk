from pathlib import Path

from pydantic import ValidationError

from helpdesk.domain.draft import Draft
from helpdesk.domain.verdicts import Grounding
from helpdesk.guardrails.output_rules import rule_problems
from helpdesk.triage.classifier import wrap_ticket

PROMPT = Path("prompts/judge.md")


def check_output(
    draft: Draft, articles: dict[str, str], ticket: str, llm, model: str
) -> list[str]:
    """Everything wrong with a draft. An empty list means it may go to the agent."""
    problems = rule_problems(draft.reply, articles)
    if problems:
        return problems  # already rejected, so do not pay for the judge

    parts = [f"<article>\n{text}\n</article>" for text in articles.values()]
    parts.append(wrap_ticket("", ticket))
    safe = draft.reply.replace("<", "&lt;")
    parts.append(f"<draft>\n{safe}\n</draft>")

    answer = llm.complete(
        prompt="\n\n".join(parts),
        system=PROMPT.read_text(encoding="utf-8"),
        model=model,
        schema=Grounding,
    )
    try:
        verdict = Grounding.model_validate_json(answer.text)
    except ValidationError:
        return ["the judge gave no readable verdict"]  # unsure means reject
    if verdict.supported and not verdict.unsupported_claims:
        return []
    return [f"unsupported: {claim}" for claim in verdict.unsupported_claims] or [
        "the judge did not accept the reply"
    ]
