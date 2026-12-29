import csv

from helpdesk.ingestion.chunk import KNOWLEDGE, build_chunks, chunk_article
from helpdesk.ingestion.split import MANIFEST


def test_article_is_split_into_its_sections():
    chunks = chunk_article(KNOWLEDGE / "billing-and-refunds.md")

    assert len(chunks) == 5
    assert {c.parent_id for c in chunks} == {"KB-007"}
    assert chunks[0].text.startswith("Billing, invoices and refunds - When to use")


def test_test_tickets_are_never_chunked():
    with MANIFEST.open(encoding="utf-8", newline="") as file:
        rows = csv.DictReader(file)
        test_ids = {r["ticket_id"] for r in rows if r["split"] == "test"}

    assert test_ids
    assert not test_ids & {c.parent_id for c in build_chunks()}


def test_chunk_ids_are_unique():
    ids = [c.chunk_id for c in build_chunks()]

    assert len(ids) == len(set(ids))