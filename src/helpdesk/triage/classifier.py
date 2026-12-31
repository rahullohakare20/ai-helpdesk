from pathlib import Path

from pydantic import ValidationError

from helpdesk.domain.labels import Triage

PROMPT = Path("prompts/triage.md")


def wrap_ticket(subject: str, body: str) -> str:
    """Fence the customer's text, and stop it from closing the fence itself."""
    text = f"{subject}\n{body}".replace("<", "&lt;")
    return f"<ticket>\n{text}\n</ticket>"


def with_examples(ticket: str, examples: list[tuple[str, str]]) -> str:
    """Put similar past tickets and their queues before the ticket to label."""
    blocks = []
    for text, queue in examples:
        safe = text.replace("<", "&lt;")
        blocks.append(f'<example queue="{queue}">\n{safe}\n</example>')
    return "\n\n".join([*blocks, ticket])


def classify(
    subject: str,
    body: str,
    llm,
    model: str,
    examples: list[tuple[str, str]] | None = None,
) -> Triage | None:
    """Label a ticket. None means: no valid answer, so a person must label it."""
    system = PROMPT.read_text(encoding="utf-8")
    for _ in range(2):  # one retry, never an endless loop
        reply = llm.complete(
            prompt=with_examples(wrap_ticket(subject, body), examples or []),
            system=system,
            model=model,
            schema=Triage,
        )
        try:
            return Triage.model_validate_json(reply.text)
        except ValidationError:
            continue
    return None
