"""The screen. Start it with: streamlit run app.py"""

from pathlib import Path

import streamlit as st

import rules
from emails import format_date, get_client, write_emails

SAMPLE_FILE = Path(__file__).parent / "data" / "Project 1 sample data.xlsx"
STAGE_COLOURS = {"Friendly": "green", "Firm": "orange", "Escalate": "red", "Wait": "gray"}


def load(file):
    """Read a file and keep it in session_state, which Streamlit remembers between clicks."""
    try:
        items, contacts, settings = rules.load_file(file)
        rules.add_stages(items, settings)
    except Exception as error:
        st.error(f"Could not read that file. It needs Register, Contacts and Settings tabs. ({error!r})")
        return
    st.session_state["items"] = items
    st.session_state["contacts"] = contacts
    st.session_state["settings"] = settings
    st.session_state["drafts"] = {}  # the written emails, by person


def show_item_row(item, other_column):
    """One line of the overdue list."""
    details = f"{item[other_column]} | Due {format_date(item['Date due'])}"
    if item["Blocking"]:
        details += f" | Blocking: {item['Blocking']}"
    columns = st.columns([6, 1.5, 1.5], vertical_alignment="center")
    columns[0].write(f"**{item['Item ID']}** {item['Item']}")
    columns[0].caption(details)
    columns[1].write(f"{item['Days overdue']} days")
    columns[2].badge(item["Stage"], color=STAGE_COLOURS[item["Stage"]])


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


def write_drafts(emails):
    """Ask the AI for these emails and remember them."""
    try:
        client = get_client()
    except RuntimeError as error:
        st.error(str(error))
        return
    with st.spinner(f"Writing {len(emails)} email(s)..."):
        results = write_emails(client, emails, st.session_state["items"])
    for email, draft in zip(emails, results):
        st.session_state["drafts"][email["Person"]] = draft
    st.rerun()


def show_check_results(draft):
    """Say whether the email passed, and what the first try got wrong."""
    if draft["Problems"]:
        st.error("This email can't be approved until these are fixed:\n- " + "\n- ".join(draft["Problems"]))
    elif draft["First problems"]:
        st.success("Checks passed. The first try had problems, so the AI wrote it again.")
    else:
        st.success("Checks passed on the first try.")
    if draft["First problems"]:
        with st.expander("What the checks caught on the first try"):
            for problem in draft["First problems"]:
                st.write(f"- {problem}")
            st.code(draft["First body"], language=None, wrap_lines=True)


def show_email_card(email):
    """One person's email: who it goes to, what it covers, and the text."""
    person = email["Person"]
    draft = st.session_state["drafts"].get(person)

    with st.container(border=True):
        heading, stage = st.columns([6, 1.5], vertical_alignment="center")
        heading.subheader(f"{person}, {email['Organisation']}")
        stage.badge(email["Stage"], color=STAGE_COLOURS[email["Stage"]])
        st.write(f"**To:** {email['To'] or 'No email address'}  \n**CC:** {', '.join(email['CC']) or 'Nobody'}  \n**From:** {email['From']}")
        for item in email["Items"]:
            st.caption(f"{item['Item ID']} {item['Item']} | Due {format_date(item['Date due'])} | {item['Days overdue']} days overdue")

        if not email["To"]:
            st.error("No email address. Call instead.")
            return
        if draft is None:
            if st.button("Write email", key=f"write {person}"):
                write_drafts([email])
            return
        if "Error" in draft:
            st.error(f"The email could not be written. {draft['Error']}")
            if st.button("Try again", key=f"retry {person}"):
                write_drafts([email])
            return

        st.write(f"**Subject:** {draft['Subject']}")
        st.code(draft["Body"], language=None, wrap_lines=True)
        show_check_results(draft)


def show_emails_tab(emails):
    drafts = st.session_state["drafts"]
    not_written = [email for email in emails if email["To"] and email["Person"] not in drafts]
    if not_written and st.button(f"Write {len(not_written)} email(s)", type="primary"):
        write_drafts(not_written)
    for email in sorted(emails, key=lambda email: -rules.EMAIL_STAGES.index(email["Stage"])):
        show_email_card(email)


def show_flags_tab(flags):
    st.write("The tool never guesses these. Fix them in the Excel file, then load it again.")
    for flag in flags:
        where = f"{flag['Person']} ({flag['Item ID']})" if flag["Item ID"] else flag["Person"]
        st.warning(f"**{where}:** {flag['Message']}")


st.set_page_config(page_title="Outstanding Items Chaser", layout="wide")
st.title("Outstanding Items Chaser")

with st.sidebar:
    uploaded_file = st.file_uploader("Load an Excel file", type="xlsx")
    if uploaded_file and st.button("Load this file"):
        load(uploaded_file)
    if st.button("Load the sample file"):
        load(SAMPLE_FILE)

if "items" not in st.session_state:
    st.info("Load an Excel file from the left to start.")
    st.stop()

items = st.session_state["items"]
contacts = st.session_state["contacts"]
settings = st.session_state["settings"]
emails = rules.plan_emails(items, contacts)
flags = rules.find_flags(items, emails, contacts)

st.caption(f"Today is {format_date(settings['Today'])} (from the Settings tab)")
overdue_items = [item for item in items if item["Days overdue"] > 0]
numbers = st.columns(4)
numbers[0].metric("Items overdue", len(overdue_items))
numbers[1].metric("People overdue", len({item["Owed by"] for item in overdue_items}))
numbers[2].metric("Reminders due", len(emails))
numbers[3].metric("Needs a person", len(flags))

overdue_tab, emails_tab, flags_tab = st.tabs(["Overdue", "Emails", "Needs a person"])
with overdue_tab:
    show_overdue_tab(items)
with emails_tab:
    show_emails_tab(emails)
with flags_tab:
    show_flags_tab(flags)
