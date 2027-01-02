from collections.abc import Callable
from pathlib import Path

from pydantic import ValidationError

from helpdesk.domain.draft import Draft
from helpdesk.triage.classifier import wrap_ticket

PROMPT = Path("prompts/draft.md")


def read_article(article_id: str, folder: Path) -> tuple[list[str], str]:
    """The header lines and the text of one article."""
    for path in folder.glob("*.md"):
        _, header, body = path.read_text(encoding="utf-8").split("---", 2)
        if f"id: {article_id}" in header.splitlines():
            return header.splitlines(), body.strip()
    raise ValueError(f"Unknown article: {article_id}")


def load_article(article_id: str, folder: Path = Path("knowledge")) -> str:
    """The whole article: we search small sections but give the model the full page."""
    return read_article(article_id, folder)[1]


def is_auto_answer(article_id: str, folder: Path = Path("knowledge")) -> bool:
    """May an answer from this article be sent without a person? Off unless marked."""
    return "auto_answer: true" in read_article(article_id, folder)[0]


def build_prompt(
    subject: str, body: str, articles: dict[str, str], past_replies: list[str]
) -> str:
    parts = [
        f'<article id="{key}">\n{text}\n</article>' for key, text in articles.items()
    ]
    for reply in past_replies:
        safe = reply.replace("<", "&lt;")  # old text must not close the fence
        parts.append(f"<past_reply>\n{safe}\n</past_reply>")
    parts.append(wrap_ticket(subject, body))
    return "\n\n".join(parts)


def is_grounded(draft: Draft, allowed: set[str]) -> bool:
    """It may only cite what we gave it, and an answer must cite something."""
    cited = set(draft.article_ids)
    if not cited <= allowed:
        return False
    return draft.kind == "question" or bool(cited)


def draft_reply(
    subject: str,
    body: str,
    articles: dict[str, str],
    past_replies: list[str],
    llm,
    model: str,
    check: Callable[[Draft], list[str]] | None = None,
) -> Draft | None:
    """None means: no acceptable draft, so a person writes the reply."""
    if not articles:
        return None  # without material we do not even call the model
    system = PROMPT.read_text(encoding="utf-8")
    prompt = build_prompt(subject, body, articles, past_replies)
    for _ in range(2):  # one redraft, never an endless loop
        answer = llm.complete(prompt=prompt, system=system, model=model, schema=Draft)
        try:
            draft = Draft.model_validate_json(answer.text)
        except ValidationError:
            continue
        if not is_grounded(draft, set(articles)):
            continue
        problems = check(draft) if check else []
        if not problems:
            return draft
        # tell the model what was wrong, so the one redraft can do better
        notes = "; ".join(problems).replace("<", "&lt;")
        prompt += f"\n\nYour last draft was rejected. Fix this: {notes}"
    return None
