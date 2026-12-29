"""Asks the AI to write one reminder email. The AI only writes the subject and body."""

import json
import os
from concurrent.futures import ThreadPoolExecutor

from anthropic import Anthropic, AnthropicError
from dotenv import load_dotenv
from pydantic import BaseModel

MODEL = "claude-sonnet-5-6"

INSTRUCTIONS = """
You write reminder emails for a project manager's team on construction projects.
You get the facts about one person and the items they owe. Write the subject and body of one email.

Tone, by stage:
- Friendly: a light first reminder. Give each item and its due date.
- Firm: polite but direct. Ask them to reply with a delivery date. Do not suggest a date yourself.
- Escalate: serious and direct, never rude. Say what each item is holding up. Ask for a delivery date
  without suggesting one.
Also match who the person is. Be formal and respectful with a municipality or agency, and businesslike with
a consultant or lawyer. For our own team (party type "Internal"), be short and informal.

Layout:
- Start with "Hi" and their first name, or "Dear" and their full name if a formal tone fits better.
- Write each item's name exactly as given, followed straight away by its due date, like this:
  Some item name (due Dec 7, 2026)
- If there are several items, put each one on its own line, starting with "- ". Keep everything about an item
  on its line.
- End with the full name in "from" on the last line, and nothing after it.
- Plain text only. Keep it short.

Facts:
- Use only the facts given. Never invent a fact, reason, deadline, phone number, link or past conversation.
- Never say when you need a reply by. No "by Friday", "this week", "tomorrow" or "within 48 hours".
- Write dates like "Dec 7, 2026". Only use dates that are in the facts, and do not name weekdays.
- Use an item's note when it helps, such as a date that was promised and missed. Notes are our own private
  notes. The person has not seen them, so never call one "your note" or quote it.
- "blocking" is what the item is holding up. If it is null, say nothing about the item holding anything up.
- If the items were asked for by different people, say who asked for each one.
- No placeholders such as "[name]", and no links, phone numbers or amounts of money.
"""


class EmailDraft(BaseModel):
    """The shape of the answer we want back from the AI."""

    subject: str
    body: str


def get_client():
    """Connect to the AI with the key from .env."""
    load_dotenv()
    api_key = os.getenv("CHASER_API_KEY")
    if not api_key:
        raise RuntimeError("CHASER_API_KEY is missing from the .env file.")
    return Anthropic(api_key=api_key)


def format_date(date):
    """Dec 7, 2026"""
    return f"{date:%b} {date.day}, {date.year}"


def get_facts(email):
    """The only information the AI gets: one person and the items in their email."""
    return {
        "name": email["Person"],
        "organisation": email["Organisation"],
        "party type": email["Party type"],
        "stage": email["Stage"],
        "from": email["From"],
        "items": [
            {
                "name": item["Item"],
                "project": item["Project"],
                "due date": format_date(item["Date due"]),
                "days overdue": item["Days overdue"],
                "reminders sent": item["Reminders sent"] or 0,
                "asked for by": item["Requested by"],
                "blocking": item["Blocking"],
                "note": item["Notes"],
            }
            for item in email["Items"]
        ],
    }


def ask_ai(client, messages):
    """Send the conversation so far and get a subject and body back."""
    response = client.messages.parse(
        model=MODEL,
        max_tokens=8000,
        output_config={"effort": "medium"},
        system=INSTRUCTIONS,
        messages=messages,
        output_format=EmailDraft,
    )
    if response.stop_reason != "end_turn" or response.parsed_output is None:
        raise RuntimeError(f"The AI did not finish the email ({response.stop_reason}).")
    return response


def write_email(client, email):
    """Write the email for one person."""
    messages = [{"role": "user", "content": json.dumps(get_facts(email), indent=2)}]
    draft = ask_ai(client, messages).parsed_output
    return {"Subject": draft.subject, "Body": draft.body}


def write_emails(client, emails):
    """Write several emails at the same time. If one fails, the others still come back."""

    def write_one(email):
        try:
            return write_email(client, email)
        except (AnthropicError, RuntimeError, ValueError) as error:
            return {"Error": str(error)}

    with ThreadPoolExecutor(max_workers=6) as pool:
        return list(pool.map(write_one, emails))
