"""Checks that good emails pass and bad ones are caught."""

import pytest

from bad_emails import GOOD_AVERY, GOOD_COLETTE, PLANTED, load_emails
from checks import check_email

ITEMS, EMAILS = load_emails()


@pytest.mark.parametrize("person, body", [("Avery Stone", GOOD_AVERY), ("Colette Baird", GOOD_COLETTE)])
def test_good_emails_pass(person, body):
    assert check_email(EMAILS[person], "Overdue items", body, ITEMS) == []


@pytest.mark.parametrize("name, person, good, old, new, expected", PLANTED, ids=[row[0] for row in PLANTED])
def test_planted_mistakes_are_caught(name, person, good, old, new, expected):
    assert old in good
    problems = check_email(EMAILS[person], "Overdue items", good.replace(old, new), ITEMS)
    assert any(expected in problem for problem in problems), problems


@pytest.mark.parametrize(
    "sentence",
    [
        "Please reply tomorrow.",
        "Please reply by the end of the week.",
        "Please reply by end of day.",
        "Please reply today.",
        "Please reply this week.",
        "Please reply in the next few days.",
        "Please reply in three days.",
        "Please reply within two business days.",
        "Please reply by January.",
        "Please reply by January 2027.",
        "Please reply by 5 pm.",
        "Please reply by 2027-01-04.",
        "Please reply by 4 January.",
        "We spoke on Dec 10.",
        "As we discussed last week.",
    ],
)
def test_made_up_times_are_caught(sentence):
    body = GOOD_AVERY.replace("Thank you,", sentence + "\n\nThank you,")
    assert check_email(EMAILS["Avery Stone"], "Overdue items", body, ITEMS)


@pytest.mark.parametrize(
    "sentence",
    [
        "As of today, nothing has arrived.",
        "It may be quicker to send them one at a time.",
        "The first one is 22 days overdue.",
        "It was due on Dec 24, 2026.",
    ],
)
def test_harmless_sentences_pass(sentence):
    body = GOOD_AVERY.replace("Thank you,", sentence + "\n\nThank you,")
    assert check_email(EMAILS["Avery Stone"], "Overdue items", body, ITEMS) == []


def test_waiting_item_is_not_allowed():
    """Tomas has a second item that is still waiting, so it must stay out of his email."""
    body = """Hi Tomas,

The Geotechnical report addendum (groundwater levels) (due Dec 4, 2026) is holding up the foundation permit.
We also need the Proposal for test pit program.

Dana Kessler"""
    problems = check_email(EMAILS["Tomas Lindqvist"], "Overdue", body, ITEMS)
    assert problems == ['"Proposal for test pit program" should not be in this email']


def test_mistakes_in_the_subject_are_caught():
    assert check_email(EMAILS["Avery Stone"], "Needed by Friday", GOOD_AVERY, ITEMS)
    assert check_email(EMAILS["Avery Stone"], "", GOOD_AVERY, ITEMS)
