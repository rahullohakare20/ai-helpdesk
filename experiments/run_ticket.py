"""Send one ticket through the whole workflow.

Usage: python experiments/run_ticket.py "subject" "body"
"""

import sys

from fastembed import TextEmbedding

from helpdesk.adapters.db import connect
from helpdesk.adapters.llm import llm_for
from helpdesk.config import get_settings
from helpdesk.graph.build import Services, build_graph, run_ticket
from helpdesk.ingestion.load import load_tickets
from helpdesk.ingestion.split import DATA
from helpdesk.retrieval.rerank import load_reranker
from helpdesk.retrieval.semantic import MODEL_NAME
from helpdesk.retrieval.vector_db import VectorSearch


def main() -> None:
    settings = get_settings()
    embedder = TextEmbedding(MODEL_NAME)
    with connect() as conn:
        services = Services(
            llm=llm_for(settings.triage_model),
            model=settings.triage_model,
            judge=llm_for(settings.judge_model),
            judge_model=settings.judge_model,
            articles=VectorSearch(conn, embedder, "article"),
            tickets=VectorSearch(conn, embedder, "ticket"),
            reranker=load_reranker(),
            past_answers={t.ticket_id: t.answer for t in load_tickets(DATA)},
            auto_send=settings.auto_send,
        )
        result = run_ticket(build_graph(services), sys.argv[1], sys.argv[2])

    print("path    :", " -> ".join(result.get("path", [])))
    print("outcome :", result["outcome"], f"({result['reason']})")
    if result.get("team"):
        print("team    :", result["team"])
    if result.get("draft"):
        print(f"\n{result['draft'].reply}")


if __name__ == "__main__":
    main()
