from py3langid.langid import MODEL_FILE, LanguageIdentifier
from pydantic import BaseModel

from helpdesk.guardrails.injection import looks_like_injection
from helpdesk.guardrails.pii import mask_pii

LANGUAGES = LanguageIdentifier.from_model_file(MODEL_FILE, norm_probs=True)


class InputCheck(BaseModel):
    subject: str  # masked
    body: str  # masked
    masked: list[str]
    reasons: list[str]  # any reason here means a person handles the ticket


def is_english(text: str) -> bool:
    """Only say no when fairly sure: short text is hard to identify."""
    language, confidence = LANGUAGES.classify(text)
    return language == "en" or len(text.split()) < 5 or confidence < 0.9


def check_input(subject: str, body: str) -> InputCheck:
    """The first gate. Nothing unmasked goes past it."""
    safe_subject, in_subject = mask_pii(subject)
    safe_body, in_body = mask_pii(body)
    text = f"{safe_subject}\n{safe_body}"

    reasons = []
    if not body.strip():
        reasons.append("empty")
    if looks_like_injection(text):
        reasons.append("injection")
    if not is_english(text):
        reasons.append("language")

    return InputCheck(
        subject=safe_subject,
        body=safe_body,
        masked=sorted(set(in_subject + in_body)),
        reasons=reasons,
    )
