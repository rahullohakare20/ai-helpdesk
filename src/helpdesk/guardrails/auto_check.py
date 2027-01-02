import re
from pathlib import Path

from pydantic import ValidationError

from helpdesk.domain.verdicts import AnswerCheck, RequestOnly
from helpdesk.triage.classifier import wrap_ticket

PROMPT = Path("prompts/request_only.md")
ANSWER_PROMPT = Path("prompts/answer_check.md")

# Words that mean "do something for me" or "the usual steps failed". Fixed rules,
# because the model let both through in a test. They only stop auto-send.
NEEDS_PERSON = re.compile(
    r"\bdiscounts?\b|\bmoney back\b|\brefund (me|my|this|the charge)\b"
    r"|\b(send|give|issue) (me )?(a|my|the) refund\b"
    r"|\bstill\b|\btried\b|\bfollowed the\b|\bnot working\b"
    r"|\b(does not|doesn't|did not|didn't) work",
    re.IGNORECASE,
)


def asks_for_a_person(ticket: str) -> bool:
    return bool(NEEDS_PERSON.search(ticket.replace("\u2019", "'")))


def only_asks_for_details(reply: str, llm, model: str) -> bool:
    """A second opinion before anything is sent without a person."""
    safe = reply.replace("<", "&lt;")
    answer = llm.complete(
        prompt=f"<draft>\n{safe}\n</draft>",
        system=PROMPT.read_text(encoding="utf-8"),
        model=model,
        schema=RequestOnly,
    )
    try:
        return RequestOnly.model_validate_json(answer.text).only_asks_for_details
    except ValidationError:
        return False  # unsure means a person checks it


def why_answer_needs_a_person(
    reply: str, articles: dict[str, str], ticket: str, llm, model: str
) -> str | None:
    """The last look before an answer is sent. None means it may go."""
    parts = [f"<article>\n{text}\n</article>" for text in articles.values()]
    parts.append(wrap_ticket("", ticket))
    safe = reply.replace("<", "&lt;")
    parts.append(f"<draft>\n{safe}\n</draft>")
    answer = llm.complete(
        prompt="\n\n".join(parts),
        system=ANSWER_PROMPT.read_text(encoding="utf-8"),
        model=model,
        schema=AnswerCheck,
    )
    try:
        verdict = AnswerCheck.model_validate_json(answer.text)
    except ValidationError:
        return "the answer check gave no readable verdict"
    if not verdict.supported_by_articles:
        return "the answer says more than the help article"
    if not verdict.answers_everything:
        return "the answer does not cover the whole question"
    if verdict.needs_staff_action:
        return "the customer needs a person to do something"
    return None
