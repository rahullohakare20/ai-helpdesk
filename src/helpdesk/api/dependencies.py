"""What the routes need. Tests replace these two with fakes."""

from collections.abc import Callable, Iterator
from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from helpdesk.adapters.db import connect
from helpdesk.adapters.tickets_repo import TicketRepo
from helpdesk.graph.build import build_graph, run_ticket
from helpdesk.graph.services import real_services
from helpdesk.graph.state import TicketState


@lru_cache
def prepare_database() -> None:
    """Create missing tables once per process, on first use."""
    connect().close()


def get_repo() -> Iterator[TicketRepo]:
    prepare_database()
    with connect(migrate=False) as conn:
        yield TicketRepo(conn)


def get_workflow() -> Callable[[str, str], TicketState]:
    def process(subject: str, body: str) -> TicketState:
        prepare_database()
        with connect(migrate=False) as conn:
            return run_ticket(build_graph(real_services(conn)), subject, body)

    return process


# what a route writes in its signature to receive these
Repo = Annotated[TicketRepo, Depends(get_repo)]
Workflow = Annotated[Callable[[str, str], TicketState], Depends(get_workflow)]
