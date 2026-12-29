"""One ticket, step by step: input checks, risk, evidence, draft.

Usage: python experiments/try_draft.py "subject" "body"
"""

import sys

from fastembed import TextEmbedding

from helpdesk.adapters.db import connect
from helpdesk.adapters.llm import GeminiLLM, LLMError, llm_for
from helpdesk.config import get_settings
from helpdesk.generation.drafter import draft_reply, load_article
from helpdesk.guardrails.input_checks import check_input
from helpdesk.guardrails.output_checks import check_output
from helpdesk.guardrails.pii import mask_pii
from helpdesk.ingestion.load import load_tickets
from helpdesk.ingestion.split import DATA
from helpdesk.retrieval.evidence import find_evidence
from helpdesk.retrieval.rerank import load_reranker
from helpdesk.retrieval.semantic import MODEL_NAME
from helpdesk.retrieval.vector_db import VectorSearch
from helpdesk.triage.classifier import classify
from helpdesk.triage.risk_rules import assess_risk


def main() -> None:
    check = check_input(sys.argv[1], sys.argv[2])
    print("input   : masked", check.masked, "| flags", check.reasons)
    if check.reasons:
        print("-> a person handles this")
        return
    subject, body = check.subject, check.body  # only masked text from here
    print("sent    :", body)
    llm, model = GeminiLLM(), get_settings().triage_model

    triage = classify(subject, body, llm, model)
    print("triage  :", triage)
    reasons = assess_risk(subject, body, triage)
    if reasons:
        print("risk    :", reasons, "-> a person handles this")
        return

    question = f"{subject}\n{body}".strip()
    embedder = TextEmbedding(MODEL_NAME)
    with connect() as conn:
        articles_search = VectorSearch(conn, embedder, "article")
        evidence = find_evidence(question, articles_search, load_reranker())
        print("evidence:", evidence)
        if not evidence.enough:
            print("-> not enough material, a person handles this")
            return
        similar = VectorSearch(conn, embedder, "ticket").search(question, top_k=2)

    answers = {t.ticket_id: t.answer for t in load_tickets(DATA)}
    articles = {key: load_article(key) for key in evidence.article_ids}

    def check(draft):
        judge = get_settings().judge_model
        problems = check_output(draft, articles, question, llm_for(judge), judge)
        print("output  :", problems or "passed")
        return problems

    draft = draft_reply(
        subject,
        body,
        articles,
        [mask_pii(answers[chunk.parent_id])[0] for _, chunk in similar],
        llm,
        model,
        check,
    )
    if draft is None:
        print("-> no acceptable draft, a person handles this")
        return
    print(f"\n--- draft ({draft.kind}, uses {draft.article_ids}) ---\n{draft.reply}")


if __name__ == "__main__":
    try:
        main()
    except LLMError as error:
        print(f"-> AI unavailable, a person handles this\n   {error}")
