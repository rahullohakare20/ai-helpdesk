import sys
from pathlib import Path

sys.path.append(str(Path(__file__).parents[2] / "evals"))

from gate import SAFETY, safety_problems


def test_the_gate_fails_on_fewer_catches_and_more_false_alarms():
    results = {c: {"caught": low, "false": high} for c, (low, high) in SAFETY.items()}
    assert safety_problems(results) == []

    results["risk"] = {"caught": 4, "false": 1}

    assert len(safety_problems(results)) == 2
