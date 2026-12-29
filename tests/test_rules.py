"""Checks rules.py against the expected numbers for the sample file."""

from collections import Counter
from datetime import datetime
from pathlib import Path

import pytest

import rules

SAMPLE = Path(__file__).parent.parent / "data" / "Project 1 sample data.xlsx"


def load(days_between_reminders=None):
    """Run all the rules on the sample file."""
    items, contacts, settings = rules.load_file(SAMPLE)
    if days_between_reminders is not None:
        settings["Days between reminders"] = days_between_reminders
    rules.add_stages(items, settings)
    emails = rules.plan_emails(items, contacts)
    flags = rules.find_flags(items, emails, contacts)
    return items, emails, flags


def count_overdue_stages(items):
    return Counter(item["Stage"] for item in items if item["Days overdue"] > 0)


# ---- The numbers in the brief ----

def test_status_counts():
    items, _, _ = load()
    assert len(items) == 42
    assert Counter(item["Status"] for item in items) == {"Open": 34, "Received": 7, "Cancelled": 1}


def test_overdue_stages():
    items, _, _ = load()
    assert count_overdue_stages(items) == {"Friendly": 9, "Firm": 7, "Escalate": 4, "Wait": 4}


def test_overdue_stages_with_10_days_between_reminders():
    items, _, _ = load(days_between_reminders=10)
    assert count_overdue_stages(items) == {"Friendly": 9, "Firm": 4, "Escalate": 3, "Wait": 8}


def test_overdue_by_project():
    items, _, _ = load()
    assert Counter(item["Project"] for item in items if item["Days overdue"] > 0) == {
        "Project Alder": 11,
        "Project Cedar": 5,
        "Project Birch": 3,
        "Project Dogwood": 3,
        "Project Elm": 2,
    }


def test_people_counts():
    items, emails, _ = load()
    assert len({item["Owed by"] for item in items if item["Days overdue"] > 0}) == 17
    assert len(emails) == 14
    assert len([email for email in emails if email["To"]]) == 13


# Person: (stage, item numbers, from, cc)
EXPECTED_EMAILS = {
    "Avery Stone": ("Escalate", [1, 2, 3, 4], "Dana Kessler", ["Renee Okafor", "Reid Calloway"]),
    "Tomas Lindqvist": ("Escalate", [5], "Dana Kessler", ["Hannah Weiss"]),
    "Omar Haddad": ("Escalate", [11, 12], "Dana Kessler", []),
    "Wesley Tan": ("Escalate", [29], "Dana Kessler", []),
    "Sofia Marchetti": ("Firm", [7], "Dana Kessler", []),
    "Liam Gauthier": ("Firm", [15], "Dana Kessler", []),
    "Yusuf Demir": ("Firm", [21], "Reid Calloway", []),
    "Colette Baird": ("Firm", [24, 25], "Dana Kessler", []),
    "Sam Whitlock": ("Firm", [33], "Reid Calloway", []),
    "Margot Leclerc": ("Firm", [39], "Reid Calloway", []),
    "Daniel Cho": ("Friendly", [9], "Reid Calloway", []),
    "Felix Arsenault": ("Friendly", [19], "Dana Kessler", []),
    "Bianca Rossi": ("Friendly", [31, 32], "Reid Calloway", []),
    "Tara Nguyen": ("Friendly", [35], "Reid Calloway", []),
}


def test_who_gets_which_email():
    _, emails, _ = load()
    actual = {
        email["Person"]: (
            email["Stage"],
            [int(item["Item ID"].removeprefix("OI-")) for item in email["Items"]],
            email["From"],
            email["CC"],
        )
        for email in emails
    }
    assert actual == EXPECTED_EMAILS


def test_flags():
    _, _, flags = load()
    found = {(flag["Person"], flag["Item ID"], flag["Message"]) for flag in flags}
    assert found == {
        ("Felix Arsenault", None, "No email address. Call instead."),
        ("Felix Arsenault", "OI-020", "Add a due date"),
        ("Bianca Rossi", "OI-032", "Due before it was requested. Confirm the date"),
        ("Omar Haddad", None, "Nobody to escalate to. Add a contact"),
        ("Wesley Tan", None, "Nobody to escalate to. Add a contact"),
        ("Avery Stone", None, "Items requested by different people. Signed by Dana Kessler, CC Reid Calloway"),
    }


# ---- The edges of each rule, using a made-up item ----

SETTINGS = {
    "Today": datetime(2026, 12, 29),
    "Days between reminders": 7,
    "Reminders before escalation": 2,
}


@pytest.mark.parametrize(
    "status, due, sent, last_reminder, expected",
    [
        ("Open", datetime(2026, 12, 29), 0, None, None),  # due today is not overdue
        ("Open", datetime(2026, 12, 28), 0, None, "Friendly"),
        ("Open", datetime(2026, 12, 1), 1, datetime(2026, 12, 22), "Firm"),  # exactly 7 days
        ("Open", datetime(2026, 12, 1), 1, datetime(2026, 12, 23), "Wait"),  # only 6 days
        ("Open", datetime(2026, 12, 1), 2, datetime(2026, 12, 22), "Escalate"),
        ("Open", datetime(2026, 12, 1), 2, None, "Wait"),  # reminder date missing
        ("Open", None, 0, None, "No due date"),
        ("Received", datetime(2026, 12, 1), 0, None, None),
        ("Cancelled", None, 0, None, None),
    ],
)
def test_stage_edges(status, due, sent, last_reminder, expected):
    item = {"Status": status, "Date due": due, "Reminders sent": sent, "Last reminder": last_reminder}
    assert rules.get_stage(item, SETTINGS) == expected
