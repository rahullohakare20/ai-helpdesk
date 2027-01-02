"""The workflow: each box is a step, and the arrows decide where a ticket goes."""

import logging
from dataclasses import dataclass, field
from itertools import pairwise

from langgraph.graph import END, START, StateGraph

from helpdesk.adapters.llm import BACKUPS_USED
from helpdesk.generation.drafter import draft_reply, is_auto_answer, load_article
from helpdesk.graph.routing import team_for, team_for_risk, why_not_auto
from helpdesk.graph.state import TicketState
from helpdesk.guardrails.auto_check import (
    asks_for_a_person,
    only_asks_for_details,
    why_answer_needs_a_person,
)
from helpdesk.guardrails.input_checks import check_input
from helpdesk.guardrails.output_checks import check_output
from helpdesk.guardrails.pii import mask_pii
from helpdesk.retrieval.evidence import find_evidence
from helpdesk.retrieval.rewrite import rewrite_query
from helpdesk.triage.classifier import classify
from helpdesk.triage.risk_check import ai_risk
from helpdesk.triage.risk_rules import assess_risk

log = logging.getLogger(__name__)


@dataclass
class Services:
    """The outside things the steps need. Tests pass in fakes."""

    llm: object  # writes
    model: str
    judge: object  # checks
    judge_model: str
    articles: object  # searches help articles
    tickets: object  # searches past tickets
    reranker: object
    past_answers: dict[str, str]
    auto_send: bool = False
    keywords: object = None  # keyword search over help articles
    past_queues: dict[str, str] = field(default_factory=dict)


def question_of(state: TicketState) -> str:
    return f"{state['subject']}\n{state['body']}".strip()


def manual(state: TicketState, step: str, reason: str) -> dict:
    return {"outcome": "manual", "reason": reason, "path": [*state["path"], step]}


def passed(state: TicketState, step: str, **found) -> dict:
    return {**found, "path": [*state["path"], step]}


def build_graph(services: Services):
    def input_check(state):
        check = check_input(state["subject"], state["body"])
        # from here on, only the masked text exists in the workflow
        safe = {"subject": check.subject, "body": check.body}
        if check.reasons:
            stopped = manual(state, "input", f"input: {', '.join(check.reasons)}")
            return safe | stopped | {"team": team_for_risk(check.reasons)}
        return passed(state, "input", **safe)

    def triage(state):
        similar = []
        if services.past_queues:  # off by default, see config.triage_examples
            similar = services.tickets.search(question_of(state), top_k=3)
        examples = [
            (mask_pii(chunk.text)[0], services.past_queues[chunk.parent_id])
            for _, chunk in similar
            if chunk.parent_id in services.past_queues
        ]
        labels = classify(
            state["subject"], state["body"], services.llm, services.model, examples
        )
        return passed(state, "triage", triage=labels)

    def risk(state):
        subject, body = state["subject"], state["body"]
        reasons = assess_risk(subject, body, state["triage"])
        if not reasons:  # rules first: free and certain. Then ask the model.
            reasons = ai_risk(subject, body, services.llm, services.model)
        if reasons:
            stopped = manual(state, "risk", f"risk: {', '.join(reasons)}")
            return stopped | {"team": team_for_risk(reasons)}
        return passed(state, "risk")

    def look_for(question):
        return find_evidence(
            question,
            services.articles,
            services.reranker,
            keyword=services.keywords,
        )

    def evidence(state):
        found = look_for(question_of(state))
        if not found.enough:  # one second chance, with other words
            query = rewrite_query(
                state["subject"], state["body"], services.llm, services.model
            )
            if query:
                state = state | passed(state, "rewrite")
                found = look_for(query)
        if not found.enough:
            return manual(state, "evidence", "no article is close enough")
        return passed(state, "evidence", article_ids=found.article_ids)

    def draft(state):
        articles = {key: load_article(key) for key in state["article_ids"]}
        similar = services.tickets.search(question_of(state), top_k=2)
        replies = [
            mask_pii(services.past_answers[chunk.parent_id])[0] for _, chunk in similar
        ]

        def check(candidate):
            return check_output(
                candidate,
                articles,
                question_of(state),
                services.judge,
                services.judge_model,
            )

        written = draft_reply(
            state["subject"],
            state["body"],
            articles,
            replies,
            services.llm,
            services.model,
            check,
        )
        if written is None:
            return manual(state, "draft", "no draft passed the checks")
        return passed(state, "draft", draft=written)

    def decide(state):
        written, labels = state["draft"], state["triage"]
        used_backup = bool(BACKUPS_USED.get())
        cited = written.article_ids
        safe = bool(cited) and all(is_auto_answer(key) for key in cited)
        reason = why_not_auto(written, labels, services.auto_send, used_backup, safe)
        if reason is None and asks_for_a_person(question_of(state)):
            reason = "the customer asks for an action or says the steps failed"
        if reason is None and written.kind == "question":
            if not only_asks_for_details(
                written.reply, services.judge, services.judge_model
            ):
                reason = "the reply does more than ask for details"
        elif reason is None:
            reason = why_answer_needs_a_person(
                written.reply,
                {key: load_article(key) for key in cited},  # only what it cites
                question_of(state),
                services.judge,
                services.judge_model,
            )
        if reason is None and BACKUPS_USED.get():  # the last check used it
            reason = "a backup model was used"
        return passed(
            state,
            "decide",
            outcome="review" if reason else "auto_sent",
            reason=reason or "every auto-send rule passed",
            team=team_for(written, labels),
        )

    def next_or_stop(next_step):
        return lambda state: END if state.get("outcome") else next_step

    steps = [input_check, triage, risk, evidence, draft, decide]
    graph = StateGraph(TicketState)
    for step in steps:
        graph.add_node(f"{step.__name__}_step", step)
    graph.add_edge(START, "input_check_step")
    for step, following in pairwise(steps):
        target = f"{following.__name__}_step"
        graph.add_conditional_edges(
            f"{step.__name__}_step", next_or_stop(target), [target, END]
        )
    graph.add_edge("decide_step", END)
    return graph.compile()


def run_ticket(graph, subject: str, body: str) -> TicketState:
    """Never crashes on a ticket: any failure hands it to a person."""
    token = BACKUPS_USED.set([])  # a fresh list for each ticket
    try:
        # masked before anything, because the trace records what goes in
        start = {
            "subject": mask_pii(subject)[0],
            "body": mask_pii(body)[0],
            "path": [],
        }
        return graph.invoke(start, config={"run_name": "ticket"})
    except Exception as error:  # last line of defence, so deliberately broad
        log.exception("workflow failed")
        return {"outcome": "manual", "reason": f"error: {type(error).__name__}"}
    finally:
        BACKUPS_USED.reset(token)
