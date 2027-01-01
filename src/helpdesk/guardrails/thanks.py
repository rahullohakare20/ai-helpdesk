"""Is this reply nothing but a thank-you? Strict on purpose: unsure means no."""

import re

THANKS = {"thanks", "thank", "thx", "thankyou", "appreciated", "appreciate"}
FILLER = {
    "a",
    "again",
    "all",
    "awesome",
    "good",
    "got",
    "great",
    "help",
    "helps",
    "i",
    "it",
    "lot",
    "much",
    "noted",
    "ok",
    "okay",
    "perfect",
    "quick",
    "fast",
    "reply",
    "response",
    "so",
    "support",
    "team",
    "that",
    "the",
    "very",
    "you",
    "your",
    "for",
}


def is_only_thanks(message: str) -> bool:
    if len(message) > 80 or "?" in message:
        return False
    words = re.findall(r"\w+", message.lower())
    return bool(THANKS & set(words)) and set(words) <= THANKS | FILLER
