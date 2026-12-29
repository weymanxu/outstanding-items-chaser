"""The screen. Start it with: streamlit run app.py"""

from pathlib import Path

import streamlit as st

import rules

SAMPLE_FILE = Path(__file__).parent / "data" / "Project 1 sample data.xlsx"
STAGE_COLOURS = {"Friendly": "green", "Firm": "orange", "Escalate": "red", "Wait": "gray"}


def show_date(date):
    return f"{date:%b} {date.day}, {date.year}"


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


def show_item_row(item, other_column):
    """One line of the overdue list."""
    details = f"{item[other_column]} | Due {show_date(item['Date due'])}"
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

st.caption(f"Today is {show_date(settings['Today'])} (from the Settings tab)")
overdue_items = [item for item in items if item["Days overdue"] > 0]
numbers = st.columns(4)
numbers[0].metric("Items overdue", len(overdue_items))
numbers[1].metric("People overdue", len({item["Owed by"] for item in overdue_items}))
numbers[2].metric("Reminders due", len(emails))
numbers[3].metric("Needs a person", len(flags))

overdue_tab, flags_tab = st.tabs(["Overdue", "Needs a person"])
with overdue_tab:
    show_overdue_tab(items)
with flags_tab:
    show_flags_tab(flags)
