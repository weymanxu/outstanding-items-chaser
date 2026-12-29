"""Checks an email against the spreadsheet. No AI here.

check_email() returns a list of problems in plain words. An empty list means the email passed.
"""

import re

MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
MONTH = (
    r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?"
    r"|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"
)
DAY = r"(\d{1,2})(?:st|nd|rd|th)?\b"
YEAR = r"(?:,?\s+(\d{4})\b)?"

MONTH_FIRST = re.compile(rf"\b{MONTH}\s+{DAY}{YEAR}", re.IGNORECASE)  # Dec 7, 2026
DAY_FIRST = re.compile(rf"\b{DAY}\s+(?:of\s+)?{MONTH}{YEAR}", re.IGNORECASE)  # 7 December 2026
DUE_DATE = re.compile(rf"\bdue\b[^.\n]{{0,15}}?\b({MONTH}\s+{DAY}{YEAR})", re.IGNORECASE)  # due on Dec 7, 2026
NUMBER_DATE = re.compile(r"\b(?:\d{4}-\d{1,2}-\d{1,2}|\d{1,2}/\d{1,2}(?:/\d{2,4})?)\b")  # 2026-12-07, 12/7

WEEKDAY = re.compile(
    r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)s?\b|(?-i:\b(?:Mon|Tues?|Wed|Thurs?|Fri)\b)",
    re.IGNORECASE,
)

# Words that set a deadline, or name a time, that nobody gave us.
COUNT = r"(?:\d+|an?|one|two|three|four|five|(?:a )?few|(?:a )?couple of|several)"
UNIT = r"(?:business |working )?(?:hours?|days?|weeks?|months?)"
DEADLINES = [
    r"\b(?:tomorrow|tonight|yesterday)\b|(?<!as of )\btoday\b|\bthis (?:morning|afternoon|evening)\b",
    r"\bend of (?:the |this |next )?(?:business |working )?(?:day|week|month|year)\b",
    r"\bclose of business\b|\b(?:EOD|EOW|COB)\b",
    rf"\bwithin (?:the )?(?:next )?(?:{COUNT} )?{UNIT}\b",
    rf"\bin {COUNT} {UNIT}\b",
    rf"\b(?:this|next|last|coming) (?:{COUNT} )?(?:{UNIT}|year)\b",
    r"\b(?:by|before|until) (?:noon|midday|midnight|lunch|(?:the )?new year|the holidays?|\d{1,2}(?::\d\d)? ?[ap]\.?m)\b",
    rf"\b(?:by|before|until|in|early|mid|late)[ -]{MONTH}(?!\.?\s*\d{{1,2}}\b)\b",
]

PLACEHOLDER = re.compile(r"\[[^\]]*\]|\{[^}]*\}|<[^>]+>|_{3,}|\bTBD\b|\bXX+\b")
LINK = re.compile(r"https?://\S+|\bwww\.\S+|\S+@\S+\.\w+|\b[\w-]+\.(?:com|ca|org|net|io)\b", re.IGNORECASE)
PHONE = re.compile(r"\(?\b\d{3}\)?[ .-]?\d{3}[ .-]?\d{4}\b|\b\d{3}[.-]\d{4}\b")
MONEY = re.compile(r"[$€£]\s?\d|\b\d[\d,.]*\s?(?:dollars|CAD|USD)\b", re.IGNORECASE)

HOLDING_UP = re.compile(
    r"\bh(?:old(?:ing|s)?|eld) (?:\S+ ){0,4}?up\b|\bblock(?:s|ed|ing)?\b|\bstall(?:s|ed|ing)?\b|\bdelaying\b"
    r"|\bcan(?:'t|not) (?:proceed|move forward|go ahead)\b",
    re.IGNORECASE,
)


def tidy(text):
    """Make quotes, dashes and spaces the same everywhere, so they don't cause false alarms."""
    for old, new in {"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "\u00a0": " "}.items():
        text = text.replace(old, new)
    return re.sub(r"[ \t]+", " ", text)


def find_dates(text):
    """Find every written date, as (month, day, year). The year is None if it isn't given."""
    dates = []
    for match in MONTH_FIRST.finditer(text):
        month, day, year = match.groups()
        dates.append((match.start(), month, day, year))
    for match in DAY_FIRST.finditer(text):
        day, month, year = match.groups()
        dates.append((match.start(), month, day, year))
    return [
        (MONTHS.index(month[:3].lower()) + 1, int(day), int(year) if year else None)
        for _, month, day, year in sorted(dates)
    ]


def is_date(found, date):
    """Does a date found in the text mean this spreadsheet date?"""
    month, day, year = found
    return (month, day) == (date.month, date.day) and year in (None, date.year)


def split_by_item(body, names):
    """For each item name, collect the pieces of the email that follow it, up to the next item name."""
    pieces = {name: [] for name in names}
    # Longest name first, so a short name can't match inside a longer one.
    pattern = "|".join(re.escape(name) for name in sorted(names, key=len, reverse=True))
    matches = list(re.finditer(pattern, body))
    for number, match in enumerate(matches):
        end = matches[number + 1].start() if number + 1 < len(matches) else len(body)
        pieces[match.group()].append(body[match.end():end])
    return pieces


def check_items(email, pieces):
    """1. Every item is there, with the right due date."""
    problems = []
    for item in email["Items"]:
        name, due = item["Item"], item["Date due"]
        right_date = f"{due:%b} {due.day}, {due.year}"
        if not pieces[tidy(name)]:
            problems.append(f'Missing item: "{name}" (write the name exactly as given)')
            continue
        dates = [date for piece in pieces[tidy(name)] for date in find_dates(piece)]
        if not any(is_date(date, due) for date in dates):
            problems.append(f'"{name}" needs its due date, {right_date}, straight after its name')
        for piece in pieces[tidy(name)]:
            # "due" and then a date must be this item's own due date.
            for match in DUE_DATE.finditer(piece):
                if not is_date(find_dates(match.group(1))[0], due):
                    problems.append(f'"{name}" has the wrong due date. It should be {right_date}')
    return problems


def check_dates(email, text):
    """2. No date, weekday or deadline that isn't in this person's facts."""
    problems = []
    notes = tidy(" ".join(item["Notes"] or "" for item in email["Items"]))
    years = {item["Date due"].year for item in email["Items"]}
    note_dates = {(month, day) for month, day, _ in find_dates(notes)}

    for date in find_dates(text):
        month, day, year = date
        is_due_date = any(is_date(date, item["Date due"]) for item in email["Items"])
        is_note_date = (month, day) in note_dates and (year is None or year in years)
        if not is_due_date and not is_note_date:
            shown = f"{MONTHS[month - 1].title()} {day}" + (f", {year}" if year else "")
            problems.append(f"{shown} is not in this person's facts")

    for match in NUMBER_DATE.finditer(text):
        problems.append(f'Write dates like "Dec 7, 2026", not "{match.group()}"')
    for match in WEEKDAY.finditer(text):
        if match.group().lower() not in notes.lower():
            problems.append(f'"{match.group()}" is not in this person\'s facts')
    for pattern in DEADLINES:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            if match.group().lower() not in notes.lower():
                problems.append(f'Made-up deadline or time: "{match.group()}"')

    days_overdue = {item["Days overdue"] for item in email["Items"]}
    for match in re.finditer(r"\b(\d+) days? (?:overdue|late|past due)\b", text, re.IGNORECASE):
        if int(match.group(1)) not in days_overdue:
            problems.append(f'"{match.group()}" does not match the spreadsheet')
    return problems


def check_other_items(email, text, all_items):
    """3. Nobody else's items, and none of theirs that should be left out."""
    own_names = {item["Item"] for item in email["Items"]}
    return [
        f'"{item["Item"]}" should not be in this email'
        for item in all_items
        if item["Item"] not in own_names and tidy(item["Item"]).lower() in text.lower()
    ]


def check_names(email, body):
    """4. The greeting uses the right name, and the right person signs it."""
    problems = []
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    person, sender = tidy(email["Person"]), tidy(email["From"])

    greeting = re.split(r"[,:!]|\s-\s", lines[0])[0]
    greeting = re.sub(r"^(?:hi|hello|hey|dear|good (?:morning|afternoon))\s+", "", greeting, flags=re.IGNORECASE)
    if greeting.strip() not in (person, person.split()[0]):
        problems.append(f"The greeting should be to {person}")

    last_line = re.split(r",|(?:^|\s)-\s*", lines[-1])[-1].strip()
    if last_line not in (sender, sender.split()[0]):
        problems.append(f"The last line should be the sender's name, {sender}")
    return problems


def check_holding_up(email, body, pieces):
    """5. Escalations say what each item is holding up. Nothing is claimed when Blocking is empty."""
    problems = []
    for item in email["Items"]:
        # Only read up to the next blank line, so a closing sentence isn't blamed on the last item.
        texts = [piece.split("\n\n")[0] for piece in pieces[tidy(item["Item"])]]
        if not item["Blocking"] and any(HOLDING_UP.search(text) for text in texts):
            problems.append(f'"{item["Item"]}" is not listed as holding anything up')
        if item["Blocking"] and email["Stage"] == "Escalate":
            if not any(tidy(item["Blocking"]).lower() in piece.lower() for piece in pieces[tidy(item["Item"])]):
                problems.append(f'Say that "{item["Item"]}" is holding up: {item["Blocking"]}')

    # The opening talks about every item, so it can only claim this if every item is holding something up.
    opening = body
    for name in pieces:
        opening = opening.split(name)[0]
    blocking = [bool(item["Blocking"]) for item in email["Items"]]
    if not all(blocking) and HOLDING_UP.search(opening) or not any(blocking) and HOLDING_UP.search(body):
        problems.append("The email says something is held up that the spreadsheet doesn't")
    return problems


def check_extras(text):
    """6. No placeholders, links, phone numbers or money."""
    problems = []
    for label, pattern in [
        ("Placeholder", PLACEHOLDER),
        ("Link or email address", LINK),
        ("Phone number", PHONE),
        ("Amount of money", MONEY),
    ]:
        problems += [f'{label}: "{match.group()}"' for match in pattern.finditer(text)]
    return problems


def check_email(email, subject, body, all_items):
    """Run every check. email is the plan made by rules.py."""
    if not subject.strip() or not body.strip():
        return ["The subject or the body is empty"]
    subject, body = tidy(subject), tidy(body)
    names = [tidy(item["Item"]) for item in email["Items"]]
    pieces = split_by_item(body, names)

    # Item names can contain numbers and words that look like dates, so take them out first.
    text = subject + "\n" + body
    for name in sorted(names, key=len, reverse=True):
        text = text.replace(name, "")

    problems = (
        check_items(email, pieces)
        + check_dates(email, text)
        + check_other_items(email, text, all_items)
        + check_names(email, body)
        + check_holding_up(email, body, pieces)
        + check_extras(text)
    )
    return list(dict.fromkeys(problems))  # no repeats
