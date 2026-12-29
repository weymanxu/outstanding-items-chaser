"""The screen. Start it with: streamlit run app.py"""

import json
from datetime import datetime
from io import BytesIO
from pathlib import Path

import streamlit as st

import rules
from checks import check_email
from emails import format_date, get_client, get_facts, write_emails

FOLDER = Path(__file__).parent
SAMPLE_FILE = FOLDER / "data" / "Project 1 sample data.xlsx"
OUTPUT_FOLDER = FOLDER / "output"
STAGE_COLOURS = {"Friendly": "green", "Firm": "orange", "Escalate": "red", "Wait": "gray"}

# Streamlit runs this whole file again after every click. st.session_state is what it remembers in between:
#   items, contacts, settings   what was in the Excel file, plus changes made on the screen
#   drafts                      the written emails, by person
#   original, file name         the file as it was loaded
#   copy                        where changes are saved. Each load gets a new copy, so older ones are kept
memory = st.session_state


# ---- Loading and saving ----

def load(name, data):
    """Read a file and remember what is in it."""
    try:
        items, contacts, settings = rules.load_file(BytesIO(data))
        rules.add_stages(items, settings)
    except Exception as error:
        st.error(f"Could not read that file. It needs Register, Contacts and Settings tabs. ({error!r})")
        return
    memory["items"], memory["contacts"], memory["settings"] = items, contacts, settings
    memory["original"], memory["file name"] = data, name
    memory["copy"] = OUTPUT_FOLDER / f"{Path(name).stem} {datetime.now():%Y-%m-%d %H%M%S}.xlsx"
    memory["drafts"] = {}


def save():
    """Save received items and approved or skipped emails to a copy in output/."""
    rows = []
    for email in rules.plan_emails(memory["items"], memory["contacts"]):
        draft = memory["drafts"].get(email["Person"], {})
        if draft.get("Status") and not is_out_of_date(email, draft):
            rows.append([
                email["Person"], email["To"], ", ".join(email["CC"]), email["From"],
                draft["Status"], draft["Subject"], draft["Body"],
            ])
    try:
        rules.save_copy(memory["original"], memory["items"], rows, memory["copy"])
    except PermissionError:
        memory["message"] = "Not saved. Close the copy in the output folder if it is open in Excel, then try again."


# ---- Overdue tab ----

def mark_received(item):
    """Take an item off the list. Its email, if there is one, becomes out of date."""
    memory["message"] = f"{item['Item ID']} marked received."
    item["Status"] = "Received"
    item["Date received"] = memory["settings"]["Today"]
    rules.add_stages(memory["items"], memory["settings"])

    person = item["Owed by"]
    people_with_emails = {email["Person"] for email in rules.plan_emails(memory["items"], memory["contacts"])}
    if person in memory["drafts"]:
        if person in people_with_emails:
            memory["message"] += f" {person}'s email is now out of date."
        else:
            del memory["drafts"][person]
            memory["message"] += f" {person} has nothing else to be reminded about, so their email was removed."
    save()


def show_item_row(item, other_column):
    """One line of the overdue list."""
    details = f"{item[other_column]} | Due {format_date(item['Date due'])}"
    if item["Blocking"]:
        details += f" | Blocking: {item['Blocking']}"
    columns = st.columns([6, 1.5, 1.5, 2.5], vertical_alignment="center")
    columns[0].write(f"**{item['Item ID']}** {item['Item']}")
    columns[0].caption(details)
    columns[1].write(f"{item['Days overdue']} days")
    columns[2].badge(item["Stage"], color=STAGE_COLOURS[item["Stage"]])
    if columns[3].button("Mark received", key=f"received {item['Item ID']}"):
        mark_received(item)
        st.rerun()


def show_overdue_tab(items):
    overdue = [item for item in items if item["Days overdue"] > 0]
    group_by = st.radio("Group by", ["Project", "Person"], horizontal=True)
    group_column, other_column = ("Project", "Owed by") if group_by == "Project" else ("Owed by", "Project")

    groups = {}
    for item in overdue:
        groups.setdefault(item[group_column], []).append(item)

    # Biggest group first, then the most overdue item first inside each group.
    for name, group in sorted(groups.items(), key=lambda pair: (-len(pair[1]), pair[0])):
        with st.container(border=True):
            st.subheader(f"{name}: {len(group)} overdue")
            for item in sorted(group, key=lambda item: -item["Days overdue"]):
                show_item_row(item, other_column)


# ---- Emails tab ----

def write_drafts(emails):
    """Ask the AI for these emails and remember them."""
    try:
        client = get_client()
    except RuntimeError as error:
        st.error(str(error))
        return
    with st.spinner(f"Writing {len(emails)} email(s)..."):
        drafts = write_emails(client, emails, memory["items"])

    # Keep a record of every email, including the first try.
    OUTPUT_FOLDER.mkdir(exist_ok=True)
    with open(OUTPUT_FOLDER / "email_log.jsonl", "a", encoding="utf-8") as log:
        for draft in drafts:
            log.write(json.dumps(draft) + "\n")

    for email, draft in zip(emails, drafts):
        draft["Facts"] = get_facts(email)
        memory["drafts"][email["Person"]] = draft
    save()
    st.rerun()


def is_out_of_date(email, draft):
    """True if the facts have changed since the email was written."""
    return draft["Facts"] != get_facts(email)


def show_check_results(draft):
    """Say whether the email passed, and what the first try got wrong."""
    if draft["Problems"]:
        st.error("This email can't be approved until these are fixed:\n- " + "\n- ".join(draft["Problems"]))
    elif draft.get("Edited"):
        st.success("Checks passed after your edit.")
    elif draft["First problems"]:
        st.success("Checks passed. The first try had problems, so the AI wrote it again.")
    else:
        st.success("Checks passed on the first try.")
    if draft["First problems"]:
        with st.expander("What the checks caught on the first try"):
            for problem in draft["First problems"]:
                st.write(f"- {problem}")
            st.code(draft["First body"], language=None, wrap_lines=True)


def show_edit_form(email, draft):
    """Let a person change the email. The checks run again when they save."""
    person = email["Person"]
    with st.form(f"form {person}"):
        subject = st.text_input("Subject", draft["Subject"])
        body = st.text_area("Email", draft["Body"], height=350)
        if st.form_submit_button("Save and check", type="primary"):
            draft["Subject"], draft["Body"] = subject, body
            draft["Problems"] = check_email(email, subject, body, memory["items"])
            draft["Edited"], draft["Editing"], draft["Status"] = True, False, None
            save()
            st.rerun()


def show_date_question(item):
    """A person has to say whether a strange due date is right."""
    st.warning(
        f"{item['Item ID']} was due {format_date(item['Date due'])}, before it was requested on "
        f"{format_date(item['Date requested'])}. Confirm the date or take the item out."
    )
    confirm, take_out, _ = st.columns([2, 2, 3])
    if confirm.button("The date is right", key=f"confirm {item['Item ID']}"):
        item["Date confirmed"] = True
        st.rerun()
    if take_out.button("Take the item out", key=f"take out {item['Item ID']}"):
        item["Left out"] = True
        save()
        st.rerun()


def show_draft(email, draft):
    """The written email, its check results and the buttons."""
    person = email["Person"]
    if draft.get("Editing"):
        show_edit_form(email, draft)
        return

    st.write(f"**Subject:** {draft['Subject']}")
    st.code(draft["Body"], language=None, wrap_lines=True)
    if is_out_of_date(email, draft):
        st.warning("This email is out of date, because the items have changed since it was written.")
        if st.button("Rewrite email", key=f"rewrite {person}", type="primary"):
            write_drafts([email])
        return

    show_check_results(draft)
    date_questions = [item for item in email["Items"] if rules.has_date_question(item)]
    for item in date_questions:
        show_date_question(item)

    status = draft.get("Status")
    if status == "Approved":
        st.success("Approved. This tool can't send email.")
    elif status == "Skipped":
        st.info("Skipped.")

    approve, edit, skip, _ = st.columns([2, 2, 2, 3])
    blocked = bool(draft["Problems"] or date_questions or status == "Approved")
    if approve.button("Approve", key=f"approve {person}", type="primary", disabled=blocked):
        draft["Status"] = "Approved"
        save()
        st.rerun()
    if edit.button("Edit", key=f"edit {person}"):
        draft["Editing"] = True
        st.rerun()
    if skip.button("Skip", key=f"skip {person}", disabled=status == "Skipped"):
        draft["Status"] = "Skipped"
        save()
        st.rerun()


def show_email_card(email, flags):
    """One person's email: who it goes to, what it covers, and the text."""
    person = email["Person"]
    draft = memory["drafts"].get(person)

    with st.container(border=True):
        heading, stage = st.columns([6, 1.5], vertical_alignment="center")
        heading.subheader(f"{person}, {email['Organisation']}")
        stage.badge(email["Stage"], color=STAGE_COLOURS[email["Stage"]])
        st.write(
            f"**To:** {email['To'] or 'No email address'}  \n"
            f"**CC:** {', '.join(email['CC']) or 'Nobody'}  \n"
            f"**From:** {email['From']}"
        )
        st.caption("  \n".join(
            f"{item['Item ID']} {item['Item']} | Due {format_date(item['Date due'])} | {item['Days overdue']} days overdue"
            for item in email["Items"]
        ))
        for flag in flags:
            if flag["Person"] == person and flag["Item ID"] is None:
                st.warning(flag["Message"])

        if not email["To"]:
            return
        if draft is None:
            if st.button("Write email", key=f"write {person}"):
                write_drafts([email])
        elif "Error" in draft:
            st.error(f"The email could not be written. {draft['Error']}")
            if st.button("Try again", key=f"retry {person}"):
                write_drafts([email])
        else:
            show_draft(email, draft)


def show_emails_tab(emails, flags):
    not_written = [email for email in emails if email["To"] and email["Person"] not in memory["drafts"]]
    if not_written and st.button(f"Write {len(not_written)} email(s)", type="primary"):
        write_drafts(not_written)
    for email in sorted(emails, key=lambda email: -rules.EMAIL_STAGES.index(email["Stage"])):
        show_email_card(email, flags)


# ---- Needs a person tab ----

def show_flags_tab(flags):
    st.write("The tool never guesses these. Fix missing details in the Excel file, then load it again.")
    for flag in flags:
        where = f"{flag['Person']} ({flag['Item ID']})" if flag["Item ID"] else flag["Person"]
        st.warning(f"**{where}:** {flag['Message']}")


# ---- The page ----

st.set_page_config(page_title="Outstanding Items Chaser", layout="wide")
st.title("Outstanding Items Chaser")

with st.sidebar:
    uploaded_file = st.file_uploader("Load an Excel file", type="xlsx")
    if uploaded_file and st.button("Load this file"):
        load(uploaded_file.name, uploaded_file.getvalue())
    if st.button("Load the sample file"):
        load(SAMPLE_FILE.name, SAMPLE_FILE.read_bytes())

if "items" not in memory:
    st.info("Load an Excel file from the left to start.")
    st.stop()

if "message" in memory:
    st.toast(memory.pop("message"), duration="long")

items = memory["items"]
emails = rules.plan_emails(items, memory["contacts"])
flags = rules.find_flags(items, emails, memory["contacts"])
overdue_items = [item for item in items if item["Days overdue"] > 0]

st.sidebar.caption(f"Changes are saved to output/{memory['copy'].name}")
st.caption(f"{memory['file name']} | Today is {format_date(memory['settings']['Today'])} (from the Settings tab)")
numbers = st.columns(4)
numbers[0].metric("Items overdue", len(overdue_items))
numbers[1].metric("People overdue", len({item["Owed by"] for item in overdue_items}))
numbers[2].metric("Reminders due", len(emails))
numbers[3].metric("Needs a person", len(flags))

overdue_tab, emails_tab, flags_tab = st.tabs(["Overdue", "Emails", "Needs a person"])
with overdue_tab:
    show_overdue_tab(items)
with emails_tab:
    show_emails_tab(emails, flags)
with flags_tab:
    show_flags_tab(flags)
