"""Connect the workflow to the real models and database."""

from functools import lru_cache

from fastembed import TextEmbedding

from helpdesk.adapters.llm import with_backup
from helpdesk.config import get_settings
from helpdesk.graph.build import Services
from helpdesk.ingestion.load import load_tickets
from helpdesk.ingestion.split import DATA
from helpdesk.retrieval.rerank import load_reranker
from helpdesk.retrieval.semantic import MODEL_NAME
from helpdesk.retrieval.text_search import TextSearch
from helpdesk.retrieval.vector_db import VectorSearch


@lru_cache
def load_models():
    """Slow to load, so done once and reused for every ticket."""
    answers = {t.ticket_id: t.answer for t in load_tickets(DATA)}
    return TextEmbedding(MODEL_NAME), load_reranker(), answers


@lru_cache
def load_queues() -> dict[str, str]:
    """Which team handled each past ticket. Test tickets are never searched."""
    return {t.ticket_id: t.queue for t in load_tickets(DATA)}


def real_services(conn) -> Services:
    settings = get_settings()
    embedder, reranker, answers = load_models()
    return Services(
        llm=with_backup(settings.triage_model, settings.fallback_model),
        model=settings.triage_model,
        judge=with_backup(settings.judge_model, settings.judge_fallback_model),
        judge_model=settings.judge_model,
        articles=VectorSearch(conn, embedder, "article"),
        tickets=VectorSearch(conn, embedder, "ticket"),
        reranker=reranker,
        past_answers=answers,
        auto_send=settings.auto_send,
        keywords=TextSearch(conn, "article"),
        past_queues=load_queues() if settings.triage_examples else {},
    )
