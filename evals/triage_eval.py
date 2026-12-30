import argparse
import random
import time

from fastembed import TextEmbedding
from sklearn.metrics import accuracy_score, f1_score

from helpdesk.adapters.llm import GeminiLLM, LLMError
from helpdesk.config import get_settings
from helpdesk.ingestion.chunk import chunk_ticket
from helpdesk.ingestion.load import load_tickets
from helpdesk.ingestion.split import DATA, split_tickets
from helpdesk.retrieval.semantic import MODEL_NAME, SemanticSearch
from helpdesk.triage.baseline import majority, word_counts
from helpdesk.triage.classifier import classify

FIELDS = ("type", "queue", "priority")


def text_of(ticket) -> str:
    return f"{ticket.subject}\n{ticket.body}"


def classify_patiently(ticket, llm, model, examples, tries=4, wait=30):
    """The free tier is sometimes busy. Wait and ask again, not lose the run."""
    for attempt in range(1, tries + 1):
        try:
            return classify(ticket.subject, ticket.body, llm, model, examples)
        except LLMError:
            if attempt == tries:
                raise
            print(f"model busy, waiting {wait}s ({attempt}/{tries - 1})")
            time.sleep(wait)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--set", default="knowledge", choices=["knowledge", "test"])
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--delay", type=float, default=5, help="seconds per call")
    parser.add_argument(
        "--examples", action="store_true", help="show the model similar tickets"
    )
    args = parser.parse_args()

    tickets = load_tickets(DATA)
    split = split_tickets(tickets)
    pool = [t for t in tickets if split[t.ticket_id] == args.set]
    sample = random.Random(7).sample(pool, min(args.limit, len(pool)))
    # the baselines never train on a ticket they are scored on
    scored = {t.ticket_id for t in sample}
    train = [
        t
        for t in tickets
        if split[t.ticket_id] == "knowledge" and t.ticket_id not in scored
    ]

    llm, model = GeminiLLM(), get_settings().triage_model
    search, queues = None, {t.ticket_id: t.queue for t in train}
    if args.examples:  # built from training tickets, so never the scored one
        search = SemanticSearch(
            [chunk_ticket(t) for t in train], TextEmbedding(MODEL_NAME)
        )
    answers = []
    for number, ticket in enumerate(sample, start=1):
        similar = search.search(text_of(ticket), top_k=3) if search else []
        examples = [(c.text, queues[c.parent_id]) for _, c in similar]
        answers.append(classify_patiently(ticket, llm, model, examples))
        print(f"{number}/{len(sample)}", end="\r", flush=True)
        time.sleep(args.delay)  # stay under the free-tier rate limit

    invalid = answers.count(None)
    print(f"set={args.set} tickets={len(sample)} model={model} invalid={invalid}\n")
    print(f"{'field':10}{'method':12}{'accuracy':>9}{'macro-F1':>10}")
    for field in FIELDS:
        truth = [getattr(t, field) for t in sample]
        labels = [getattr(t, field) for t in train]
        results = {
            "majority": majority(labels, len(sample)),
            "word counts": word_counts(
                [text_of(t) for t in train], labels, [text_of(t) for t in sample]
            ),
            "LLM": [getattr(a, field) if a else "invalid" for a in answers],
        }
        for method, predicted in results.items():
            accuracy = accuracy_score(truth, predicted)
            macro = f1_score(
                truth,
                predicted,
                labels=sorted(set(truth)),
                average="macro",
                zero_division=0,
            )
            print(f"{field:10}{method:12}{accuracy:9.0%}{macro:10.2f}")


if __name__ == "__main__":
    main()
