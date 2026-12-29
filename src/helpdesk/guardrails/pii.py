"""Hide personal data before any text leaves our app. Patterns, not magic."""

import re

EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(\.[\w-]+)+\b")
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\b")
CARD = re.compile(r"\b\d(?:[ -]?\d){12,18}\b")
PHONE = re.compile(
    r"(?<![\w-])(?:\+\d(?:[ .()-]{0,2}\d){7,13}"  # +971 50 123 4567
    r"|0\d(?:[ -]?\d){7,10}"  # 050 123 4567
    r"|\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4})(?![\w-])"  # (555) 123-4567
)


def is_card(digits: str) -> bool:
    """Luhn check: real card numbers pass it, most order numbers do not."""
    total = 0
    for position, char in enumerate(reversed(digits)):
        value = int(char) * (2 if position % 2 else 1)
        total += value - 9 if value > 9 else value
    return total % 10 == 0


def mask_pii(text: str) -> tuple[str, list[str]]:
    """Return the masked text and the kinds of data that were hidden."""
    found: list[str] = []

    def hide(kind: str):
        def replace(match: re.Match) -> str:
            if kind == "card" and not is_card(re.sub(r"\D", "", match.group())):
                return match.group()
            found.append(kind)
            return f"[{kind.upper()}]"

        return replace

    for kind, pattern in (
        ("email", EMAIL),
        ("iban", IBAN),
        ("card", CARD),
        ("phone", PHONE),
    ):
        text = pattern.sub(hide(kind), text)
    return text, sorted(set(found))
