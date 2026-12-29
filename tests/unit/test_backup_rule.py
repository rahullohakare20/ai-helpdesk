from helpdesk.domain.draft import Draft
from helpdesk.domain.labels import Triage
from helpdesk.graph.routing import why_not_auto


def test_a_backup_model_means_a_person_reviews():
    draft = Draft(kind="question", reply="Which invoice?", article_ids=[])
    triage = Triage(type="Request", queue="General Inquiry", priority="low")

    assert why_not_auto(draft, triage, auto_send=True) is None
    assert why_not_auto(draft, triage, True, used_backup=True)
