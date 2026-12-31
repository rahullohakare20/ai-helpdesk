"""Monitoring with LangSmith. Off unless switched on and given a key.

Only masked text is ever traced: run_ticket masks before the workflow starts.
"""

import logging
import os

from langsmith import utils
from langsmith.run_helpers import get_current_run_tree, traceable

from helpdesk.config import get_settings

log = logging.getLogger(__name__)


def setup_tracing() -> bool:
    """The LangSmith library reads os.environ, not our .env, so copy it over."""
    settings = get_settings()
    if not (settings.langsmith_tracing and settings.langsmith_api_key):
        return False
    os.environ["LANGSMITH_TRACING"] = "true"
    os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key.get_secret_value()
    os.environ["LANGSMITH_ENDPOINT"] = settings.langsmith_endpoint
    os.environ["LANGSMITH_PROJECT"] = settings.langsmith_project
    utils.get_env_var.cache_clear()  # the library remembers what it read earlier
    log.info("tracing to LangSmith project %s", settings.langsmith_project)
    return True


def shown_inputs(inputs: dict) -> dict:
    """What a model call looks like in the trace."""
    return {
        "messages": [
            {"role": "system", "content": inputs.get("system")},
            {"role": "user", "content": inputs.get("prompt")},
        ]
    }


def shown_output(reply) -> dict:
    return {
        "messages": [{"role": "assistant", "content": reply.text}],
        "usage_metadata": {
            "input_tokens": reply.input_tokens,
            "output_tokens": reply.output_tokens,
            "total_tokens": reply.input_tokens + reply.output_tokens,
        },
    }


def name_model(provider: str, model: str) -> None:
    run = get_current_run_tree()
    if run:
        run.add_metadata({"ls_provider": provider, "ls_model_name": model})


def traced(name: str):
    """Put this model call in the trace. Does nothing when tracing is off."""
    return traceable(
        run_type="llm",
        name=name,
        process_inputs=shown_inputs,
        process_outputs=shown_output,
    )
