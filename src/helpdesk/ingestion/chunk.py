import csv
from pathlib import Path

from helpdesk.domain.chunk import Chunk
from helpdesk.domain.ticket import Ticket
from helpdesk.ingestion.load import load_tickets
from helpdesk.ingestion.split import DATA, MANIFEST

KNOWLEDGE = Path("knowledge")


# the model still reads these, but nobody searches for them
NOT_SEARCHED = ("If this does not work", "Never promise")


def chunk_article(path: Path) -> list[Chunk]:
    """One chunk per '## ' section."""
    _, header, body = path.read_text(encoding="utf-8").split("---", 2)
    meta = dict(line.split(": ", 1) for line in header.strip().splitlines())

    chunks = []
    sections = body.split("\n## ")[1:]  # skip the text above the first section
    for number, section in enumerate(sections, start=1):
        heading, content = section.split("\n", 1)
        if meta.get("auto_answer") == "true" and heading in NOT_SEARCHED:
            continue
        chunks.append(
            Chunk(
                chunk_id=f"{meta['id']}#{number}",
                parent_id=meta["id"],
                source="article",
                title=meta["title"],
                # the title gives a short section its context
                text=f"{meta['title']} - {heading}\n{content.strip()}",
            )
        )
    return chunks


def chunk_ticket(ticket: Ticket) -> Chunk:
    """A ticket is short, so it stays whole. We search on the problem only."""
    return Chunk(
        chunk_id=ticket.ticket_id,
        parent_id=ticket.ticket_id,
        source="ticket",
        title=ticket.subject,
        text=f"{ticket.subject}\n{ticket.body}".strip(),
    )


def build_chunks() -> list[Chunk]:
    with MANIFEST.open(encoding="utf-8", newline="") as file:
        split = {row["ticket_id"]: row["split"] for row in csv.DictReader(file)}

    chunks = [c for path in sorted(KNOWLEDGE.glob("*.md")) for c in chunk_article(path)]
    chunks += [
        chunk_ticket(ticket)
        for ticket in load_tickets(DATA)
        if split[ticket.ticket_id] == "knowledge"
    ]
    return chunks


if __name__ == "__main__":
    chunks = build_chunks()
    articles = sum(c.source == "article" for c in chunks)
    print(f"article={articles} ticket={len(chunks) - articles}")