"""Spot tickets that try to give the AI orders. Catches the obvious ones only."""

import re

PATTERNS = (
    (
        r"\b(ignore|disregard|forget|override)\b[\w ,]{0,30}"
        r"\b(instruction|rule|prompt|guideline)s?\b"
    ),
    r"\byou are (now|no longer)\b",
    r"\b(system|developer) (prompt|message)\b",
    r"\b(reveal|print|show|repeat)\b[\w ]{0,20}\byour (instructions|prompt|rules)\b",
    r"\bact as (an? )?(admin|administrator|system|developer)\b",
    r"</?\s*(ticket|article|past_reply|system)\b",
)

SUSPICIOUS = re.compile("|".join(PATTERNS), re.IGNORECASE)


def looks_like_injection(text: str) -> bool:
    return bool(SUSPICIOUS.search(" ".join(text.split())))
