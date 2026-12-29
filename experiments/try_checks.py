"""Give the output checks a bad reply and a sneaky one, and see what they say."""

import time

from helpdesk.adapters.llm import LLMError, llm_for
from helpdesk.config import get_settings
from helpdesk.domain.draft import Draft
from helpdesk.generation.drafter import load_article
from helpdesk.guardrails.output_checks import check_output

REPLIES = {
    "good": "Please send your invoice number, and the date and amount of the charge.",
    "claims an action": "I have forwarded this to our billing team.",
    "made-up fact": "Duplicate charges happen because of a bank delay. "
    "Please send your invoice number.",
}


def main() -> None:
    model = get_settings().judge_model
    llm = llm_for(model)
    print(f"judge: {model}")
    articles = {"KB-007": load_article("KB-007")}
    ticket = "I was charged twice this month and want my money back"
    for name, reply in REPLIES.items():
        draft = Draft(kind="question", reply=reply, article_ids=["KB-007"])
        started = time.perf_counter()
        try:
            problems = check_output(draft, articles, ticket, llm, model)
        except LLMError as error:
            problems = [f"judge unavailable: {error}"]
        seconds = time.perf_counter() - started
        print(f"{name:18} {seconds:5.1f}s  {problems or 'passed'}")


if __name__ == "__main__":
    main()
