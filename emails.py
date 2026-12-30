"""Asks the AI to write one reminder email. The AI only writes the subject and body."""

import json
import os
from concurrent.futures import ThreadPoolExecutor

from anthropic import Anthropic, AnthropicError
from dotenv import load_dotenv
from pydantic import BaseModel

from checks import check_email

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
- Write each item's name exactly as given, followed straight away by its due date in brackets, as part of a full
  sentence.
- If there are several items, put each one on its own line, starting with "- ". Keep everything about an item
  on its line.
- End with the full name in "from" on the last line, and nothing after it.
- Plain text only. Keep it short.

Grammar:
- Every sentence in the body must be complete, with a subject and a main verb, including each line that starts with
  "- ". Never leave an item's name as a line on its own, or follow it with only "which is ...".
  Openings count too: write "This is a quick reminder that ...", not "Just a quick reminder that ...".
- The verb and any pronoun must match the main noun in the item's name: "are" and "they" if it is plural, "is" and "it"
  if it is singular. The main noun is what is owed, not a word that describes it. For example:
  Window shop drawings, north side (due Dec 7, 2026) are holding up the window order.
  Reply to the fire department's questions (due Dec 7, 2026) is holding up the occupancy permit.
- Read the email through before you answer, and fix any sentence that is incomplete or doesn't agree.

Facts:
- Use only the facts given. Never invent a fact, reason, deadline, phone number, link or past conversation.
- Never say when you need a reply by. No "by Friday", "this week", "tomorrow" or "within 48 hours".
- Write dates like "Dec 7, 2026". Only use dates that are in the facts, and do not name weekdays.
- Use an item's note when it helps, such as a date that was promised and missed. Notes are our own private
  notes. The person has not seen them, so never call one "your note" or quote it.
- "blocking" is what the item is holding up. If it is null, say nothing about the item holding anything up.
  Only mention what is held up next to the item itself, not in the opening sentence.
- If the items were asked for by different people, say who asked for each one in plain words, such as
  "I asked for it" if it is the sender, or their name and "asked for it". Do not write "outstanding for me".
  If the same person asked for everything, leave this out.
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


def write_email(client, email, all_items):
    """Write the email for one person. If the checks find problems, let the AI try once more."""
    messages = [{"role": "user", "content": json.dumps(get_facts(email), indent=2)}]
    response = ask_ai(client, messages)
    first = response.parsed_output
    first_problems = check_email(email, first.subject, first.body, all_items)

    final, problems = first, first_problems
    if first_problems:
        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": "Fix these problems and write the email again:\n- " + "\n- ".join(first_problems)})
        final = ask_ai(client, messages).parsed_output
        problems = check_email(email, final.subject, final.body, all_items)

    return {
        "Person": email["Person"],
        "Subject": final.subject,
        "Body": final.body,
        "Problems": problems,
        # Keep the first try too, so the accuracy numbers are honest.
        "First subject": first.subject,
        "First body": first.body,
        "First problems": first_problems,
    }


def write_emails(client, emails, all_items):
    """Write several emails at the same time. If one fails, the others still come back."""

    def write_one(email):
        try:
            return write_email(client, email, all_items)
        except (AnthropicError, RuntimeError, ValueError) as error:
            return {"Person": email["Person"], "Error": str(error)}

    with ThreadPoolExecutor(max_workers=6) as pool:
        return list(pool.map(write_one, emails))
