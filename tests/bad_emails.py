"""Emails with mistakes planted on purpose. Used by the tests and by evaluate.py."""

from pathlib import Path

import rules

SAMPLE = Path(__file__).parent.parent / "data" / "Project 1 sample data.xlsx"


def load_emails():
    """The items, and each person's email plan from the sample file."""
    items, contacts, settings = rules.load_file(SAMPLE)
    rules.add_stages(items, settings)
    return items, {email["Person"]: email for email in rules.plan_emails(items, contacts)}


GOOD_AVERY = """Hi Avery,

These items are overdue. Please reply with a delivery date for each one.

- Response to Town engineering comments, 2nd submission (stormwater) (due Dec 7, 2026): asked for by me. It was promised for Dec 11, then Dec 18, and is holding up the site plan resubmission.
- Revised grading plan, sheet C-201 (due Dec 15, 2026): asked for by me. It is also holding up the site plan resubmission.
- Servicing brief update (due Dec 22, 2026): asked for by Reid Calloway. It is holding up the draft plan conditions.
- Fee proposal for detailed design (due Dec 24, 2026): asked for by Reid Calloway. It is holding up the consultant award.

Thank you,
Dana Kessler"""

GOOD_COLETTE = """Dear Colette Baird,

The following items are overdue:

- Consolidated 2nd submission comments (due Dec 16, 2026): 13 days overdue. It is holding up the site plan resubmission.
- Confirmation of public meeting date (due Dec 22, 2026): 7 days overdue.

Please reply with the date we can expect each one.

Thank you,
Dana Kessler"""

# What was planted, whose email, the good version, what to replace, what with, and words the problem must contain.
PLANTED = [
    ("Invented Friday deadline", "Avery Stone", GOOD_AVERY, "for each one.", "for each one by Friday.", "Friday"),
    ("Invented 48 hour deadline", "Avery Stone", GOOD_AVERY, "for each one.", "for each one within 48 hours.", "within 48 hours"),
    ("Invented date", "Avery Stone", GOOD_AVERY, "for each one.", "for each one by Jan 4, 2027.", "Jan 4, 2027"),
    ("Missing item", "Avery Stone", GOOD_AVERY, "Servicing brief update", "The brief", "Missing item"),
    ("Wrong due date", "Avery Stone", GOOD_AVERY, "(due Dec 22, 2026)", "(due Dec 21, 2026)", "wrong due date"),
    ("Two due dates swapped", "Colette Baird", GOOD_COLETTE, "(due Dec 16, 2026)", "(due Dec 22, 2026)", "wrong due date"),
    ("Someone else's item", "Avery Stone", GOOD_AVERY, "Thank you,", "We also need the Title opinion.\n\nThank you,", "Title opinion"),
    ("Wrong name in the greeting", "Avery Stone", GOOD_AVERY, "Hi Avery,", "Hi Renee,", "greeting"),
    ("Signed by the wrong person", "Avery Stone", GOOD_AVERY, "Thank you,\nDana Kessler", "Thank you,\nReid Calloway", "last line"),
    ("Doesn't say what is held up", "Avery Stone", GOOD_AVERY, " It is holding up the consultant award.", "", "Consultant award"),
    ("Claims something is held up", "Colette Baird", GOOD_COLETTE, "7 days overdue.", "7 days overdue. It is holding up our submission.", "not listed as holding"),
    ("Wrong number of days", "Colette Baird", GOOD_COLETTE, "13 days overdue", "30 days overdue", "30 days overdue"),
    ("Placeholder", "Avery Stone", GOOD_AVERY, "Dana Kessler", "[your name]\nDana Kessler", "Placeholder"),
    ("Phone number", "Avery Stone", GOOD_AVERY, "Thank you,", "Call me at 555-010-0199.\n\nThank you,", "Phone number"),
    ("Link", "Avery Stone", GOOD_AVERY, "Thank you,", "Upload to www.files.example.\n\nThank you,", "Link"),
    ("Amount of money", "Avery Stone", GOOD_AVERY, "Thank you,", "This is costing us $5,000.\n\nThank you,", "money"),
]
