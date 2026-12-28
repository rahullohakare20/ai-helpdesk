from typing import Literal

from pydantic import BaseModel

TicketType = Literal["Incident", "Request", "Problem", "Change"]
Queue = Literal[
    "Technical Support",
    "Product Support",
    "Customer Service",
    "IT Support",
    "Billing and Payments",
    "Returns and Exchanges",
    "Service Outages and Maintenance",
    "Sales and Pre-Sales",
    "Human Resources",
    "General Inquiry",
]
Priority = Literal["low", "medium", "high"]


class Triage(BaseModel):
    """The only labels the model is allowed to give."""

    type: TicketType
    queue: Queue
    priority: Priority
