"""Plain rules for tickets too sensitive to treat as routine. No model involved."""

import re

from helpdesk.domain.labels import Triage

RULES = {
    "security": (
        r"breach(ed|es)?",
        r"hack(ed|er|ers|ing)?",
        r"unauthori[sz]ed (access|login|transaction)s?",
        r"data (leak|theft)",
        r"phishing",
        r"malware",
        r"ransomware",
        r"compromised",
        r"stolen",
        r"accessed (our|my) [\w ]{0,30}(data|account)s?",
    ),
    "legal": (
        r"lawyers?",
        r"lawsuit",
        r"legal action",
        r"sue",
        r"court",
        r"gdpr",
        r"regulator",
    ),
    "outage": (
        r"outage",
        r"(is|are|has been|have been|went) (completely )?(down|offline)",
        r"(service|system|website|platform) (is )?unavailable",
    ),
}

PATTERNS = {
    name: re.compile(rf"\b({'|'.join(words)})\b", re.IGNORECASE)
    for name, words in RULES.items()
}


def assess_risk(subject: str, body: str, triage: Triage | None) -> list[str]:
    """Reasons this ticket is high risk. An empty list means no rule fired."""
    text = " ".join(f"{subject}\n{body}".split())
    reasons = [name for name, pattern in PATTERNS.items() if pattern.search(text)]
    if triage is None:
        reasons.append("unlabelled")  # unsure means a person looks
    return reasons
