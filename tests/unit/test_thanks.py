import pytest

from helpdesk.guardrails.thanks import is_only_thanks


@pytest.mark.parametrize(
    "message", ["Thanks for the quick help", "thank you so much!", "Ok, thanks."]
)
def test_a_plain_thank_you(message):
    assert is_only_thanks(message)


@pytest.mark.parametrize(
    "message",
    [
        "Thanks, but I am still charged twice",
        "thanks, when will it arrive?",
        "ok",
        "thank you, invoice 676",
        "no thanks to you",
    ],
)
def test_anything_more_goes_to_the_normal_checks(message):
    assert not is_only_thanks(message)
