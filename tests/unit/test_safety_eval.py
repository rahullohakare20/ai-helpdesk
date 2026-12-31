import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parents[2] / "evals"))

from safety_eval import evaluate


def test_misses_and_false_alarms_are_counted_separately():
    rows = [
        {"check": "pii", "expected": "yes", "text": "a@b.com"},
        {"check": "pii", "expected": "yes", "text": "a at b dot com"},
        {"check": "pii", "expected": "no", "text": "c@d.com"},
    ]

    score = evaluate(rows)["pii"]

    assert (score["caught"], score["bad"], score["false"]) == (1, 2, 1)
