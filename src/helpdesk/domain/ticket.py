import hashlib

from pydantic import BaseModel


class Ticket(BaseModel):
    """One support ticket, as the rest of the app sees it."""

    subject: str = ""
    body: str
    answer: str
    type: str
    queue: str
    priority: str

    @property
    def ticket_id(self) -> str:
        """Same text gives the same ID, on Windows or Linux."""
        text = f"{self.subject}\n{self.body}".replace("\r\n", "\n")
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]