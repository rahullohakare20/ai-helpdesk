"""Send one ticket through the whole workflow, without saving it.

Usage: python experiments/run_ticket.py "subject" "body"
"""

import sys

from helpdesk.adapters.db import connect
from helpdesk.graph.build import build_graph, run_ticket
from helpdesk.graph.services import real_services


def main() -> None:
    with connect() as conn:
        graph = build_graph(real_services(conn))
        result = run_ticket(graph, sys.argv[1], sys.argv[2])

    print("path    :", " -> ".join(result.get("path", [])))
    print("outcome :", result["outcome"], f"({result['reason']})")
    if result.get("team"):
        print("team    :", result["team"])
    if result.get("draft"):
        print(f"\n{result['draft'].reply}")


if __name__ == "__main__":
    main()
