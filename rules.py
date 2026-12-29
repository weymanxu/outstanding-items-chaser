"""Loads the Excel file, decides what is overdue and at which stage. No AI here."""

from io import BytesIO

from openpyxl import load_workbook

# The stages that get an email, from lowest to highest.
EMAIL_STAGES = ["Friendly", "Firm", "Escalate"]


def read_sheet(workbook, sheet_name):
    """Turn a sheet into a list of dictionaries, one per row."""
    rows = list(workbook[sheet_name].iter_rows(values_only=True))
    headers = rows[0]
    return [dict(zip(headers, row)) for row in rows[1:] if any(row)]


def load_file(path):
    """Read the three tabs we need. Blank cells come back as None."""
    workbook = load_workbook(path, data_only=True)
    items = read_sheet(workbook, "Register")
    contacts = {row["Name"]: row for row in read_sheet(workbook, "Contacts")}
    settings = {row["Setting"]: row["Value"] for row in read_sheet(workbook, "Settings")}
    return items, contacts, settings


def get_days_overdue(item, settings):
    """How many days late an item is. 0 means it is not overdue."""
    if item["Status"] != "Open" or item["Date due"] is None:
        return 0
    return max(0, (settings["Today"] - item["Date due"]).days)


def get_stage(item, settings):
    """Pick the stage for one item. None means there is nothing to do."""
    if item["Status"] == "Open" and item["Date due"] is None:
        return "No due date"
    if get_days_overdue(item, settings) == 0:
        return None

    reminders_sent = item["Reminders sent"] or 0
    if reminders_sent == 0:
        return "Friendly"

    # If the last reminder date is missing, wait. find_flags() reports it.
    last_reminder = item["Last reminder"]
    if last_reminder is None:
        return "Wait"
    if (settings["Today"] - last_reminder).days < settings["Days between reminders"]:
        return "Wait"

    if reminders_sent >= settings["Reminders before escalation"]:
        return "Escalate"
    return "Firm"


def add_stages(items, settings):
    """Add "Days overdue" and "Stage" to every item."""
    for item in items:
        item["Days overdue"] = get_days_overdue(item, settings)
        item["Stage"] = get_stage(item, settings)


def has_date_question(item):
    """True if the item was due before it was requested, and nobody has confirmed the date yet."""
    due, requested = item["Date due"], item["Date requested"]
    if due is None or requested is None or item.get("Date confirmed"):
        return False
    return due < requested


def plan_email(person, items, contacts):
    """Decide the stage, To, From and CC for one person's email."""
    stage = max((item["Stage"] for item in items), key=EMAIL_STAGES.index)

    # Whoever asked for the highest-stage item signs. If there are several, use the oldest.
    top_items = [item for item in items if item["Stage"] == stage]
    sender = min(top_items, key=lambda item: item["Date due"])["Requested by"]

    # CC the escalation contact (only when escalating), then anyone else who asked for an item.
    escalation_contact = contacts.get(person, {}).get("Escalation contact")
    cc = []
    if stage == "Escalate" and escalation_contact:
        cc.append(escalation_contact)
    for item in items:
        cc.append(item["Requested by"])
    cc = [name for name in dict.fromkeys(cc) if name != sender]  # no repeats, not the sender

    return {
        "Person": person,
        "Organisation": items[0]["Organisation"],
        "Party type": items[0]["Party type"],
        "Stage": stage,
        "To": items[0]["Email"],
        "From": sender,
        "CC": cc,
        "Items": items,
    }


def plan_emails(items, contacts):
    """One email per person, listing only the items that need a reminder now."""
    items_by_person = {}
    for item in items:
        if item["Stage"] in EMAIL_STAGES and not item.get("Left out"):
            items_by_person.setdefault(item["Owed by"], []).append(item)
    return [plan_email(person, theirs, contacts) for person, theirs in items_by_person.items()]


def find_flags(items, emails, contacts):
    """List the problems a person has to sort out. Never guess a missing value."""
    flags = []

    def add_flag(person, item_id, message):
        flags.append({"Person": person, "Item ID": item_id, "Message": message})

    for item in items:
        if item["Status"] != "Open":
            continue
        person, item_id = item["Owed by"], item["Item ID"]
        if item["Date due"] is None:
            add_flag(person, item_id, "Add a due date")
        elif has_date_question(item):
            add_flag(person, item_id, "Due before it was requested. Confirm the date")
        if item["Reminders sent"] and item["Last reminder"] is None:
            add_flag(person, item_id, "Reminders were sent, but the last reminder date is missing")

    for email in emails:
        person = email["Person"]
        if not email["To"]:
            add_flag(person, None, "No email address. Call instead.")
        if email["Stage"] == "Escalate" and not contacts.get(person, {}).get("Escalation contact"):
            add_flag(person, None, "Nobody to escalate to. Add a contact")
        requesters = {item["Requested by"] for item in email["Items"]}
        if len(requesters) > 1:
            others = ", ".join(sorted(requesters - {email["From"]}))
            add_flag(person, None, f"Items requested by different people. Signed by {email['From']}, CC {others}")

    return flags


def save_copy(original, items, emails, path):
    """Save the changes to a new Excel file. original is the loaded file's bytes, which never change."""
    workbook = load_workbook(BytesIO(original))
    sheet = workbook["Register"]
    columns = {cell.value: cell.column for cell in sheet[1]}
    items_by_id = {item["Item ID"]: item for item in items}
    for row in range(2, sheet.max_row + 1):
        item = items_by_id.get(sheet.cell(row, columns["Item ID"]).value)
        if item:
            sheet.cell(row, columns["Status"]).value = item["Status"]
            sheet.cell(row, columns["Date received"]).value = item["Date received"]

    if "Emails" in workbook.sheetnames:
        del workbook["Emails"]
    email_sheet = workbook.create_sheet("Emails")
    email_sheet.append(["Person", "To", "CC", "From", "Status", "Subject", "Body"])
    for email in emails:
        email_sheet.append(email)

    path.parent.mkdir(exist_ok=True)
    workbook.save(path)
