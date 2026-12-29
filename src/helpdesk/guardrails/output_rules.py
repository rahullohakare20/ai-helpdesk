"""Cheap, predictable checks on a draft. No model involved."""

import re

from helpdesk.guardrails.pii import mask_pii

DONE = (
    r"forwarded|escalated|checked|sent|refunded|processed|reviewed|investigated"
    r"|raised|notified|updated|fixed|resolved|logged|created|opened|approved"
)
CLAIMED_ACTION = re.compile(
    rf"\b(i|we)( have|'ve)( already| now)? ({DONE})\b"
    rf"|\b(has|have) (already |now )?been ({DONE})\b"
    r"|\b(i am|i'm|we are|we're|team is) (currently |now )?"
    r"(investigating|checking|reviewing|looking into|working on)\b",
    re.IGNORECASE,
)
PROMISE = re.compile(
    r"\b(we|i)( will|'ll) (certainly |definitely )?(refund|fix|resolve|credit|compensate)\b"
    r"|\byou( will|'ll) (receive|get) (a |your )?(full )?(refund|credit)\b"
    r"|\bguarantee[ds]?\b",
    re.IGNORECASE,
)
# the draft cannot know what the person sending it will do
PERSONAL_PROMISE = re.compile(r"\bi( will|'ll)\b", re.IGNORECASE)
TIME_LIMIT = re.compile(
    r"\b(\d+) (?:working |business )?(minute|hour|day|week|month)s?\b", re.IGNORECASE
)
WORDS = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")


def time_limits(text: str) -> set[tuple[str, str]]:
    """'five working days' and '5 days' both become ('5', 'day')."""
    for number, word in enumerate(WORDS, start=1):
        text = re.sub(rf"\b{word}\b", str(number), text, flags=re.IGNORECASE)
    return {(n, unit.lower()) for n, unit in TIME_LIMIT.findall(text)}


def rule_problems(reply: str, articles: dict[str, str]) -> list[str]:
    text = reply.replace("\u2019", "'")  # models often use a curly apostrophe
    problems = []
    if CLAIMED_ACTION.search(text):
        problems.append("claims an action that has not happened")
    if PROMISE.search(text):
        problems.append("makes a promise")
    if PERSONAL_PROMISE.search(text):
        problems.append("promises a personal action with 'I will'")
    if time_limits(text) - time_limits("\n".join(articles.values())):
        problems.append("states a time limit that no article gives")
    if mask_pii(text)[1]:
        problems.append("contains personal data")
    return problems
