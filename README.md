# Outstanding Items Chaser

A tool for a project manager who runs several construction projects at once. Other people owe the project
drawings, reports and sign-offs. The tool reads the Excel list, finds what is overdue, and uses AI to write one
reminder email to each late person. The project manager approves every email. The tool never sends anything.

## What it does

- **Overdue:** lists what is late, by project or by person, with days overdue, stage and what it is holding up.
- **Emails:** writes one email per person, checks it against the spreadsheet, and lets you edit, approve or skip it.
- **Needs a person:** lists problems in the data, such as a missing address or due date. It never guesses.
- **Mark received:** takes an item off the list. If it was in an email, that email is marked out of date.

Changes are saved to a new Excel copy in `output/`. The file you load is never changed.

## How to start it

You need Python 3.11 or newer and a Claude API key.

```
python -m venv .venv
.venv\Scripts\activate          (Mac or Linux: source .venv/bin/activate)
pip install -r requirements.txt
```

Make a file called `.env` with this line in it:

```
CHASER_API_KEY=your-key-here
```

Then start the tool and press **Load the sample file**:

```
streamlit run app.py
```

Other commands: `python -m pytest` runs the tests, and `python evaluate.py` measures the AI again.

## Who decides what

Plain code decides who gets an email, which items are in it, the stage, and To, From and CC. The AI only writes the
subject and body, and only sees the facts about that one person.

| File | Job |
|---|---|
| `rules.py` | Loads the Excel file, decides what is overdue and at which stage |
| `emails.py` | Asks the AI to write an email |
| `checks.py` | Checks each email against the spreadsheet |
| `app.py` | The screen |
| `evaluate.py` | Measures how often the AI gets it right |

## How the emails are checked

Plain code checks every email, and checks it again after a person edits it:

1. Every item is there, with the right due date.
2. There is no date, weekday, deadline or number of days overdue that isn't in the spreadsheet.
3. Nobody else's items are in it.
4. The greeting has the right name and the right person signs it.
5. Escalations say what each item is holding up, and nothing is claimed if the spreadsheet doesn't say.
6. There are no placeholders, links, phone numbers or amounts of money.

If a check fails, the AI gets the list of problems and one more try. If it fails again, the problems are shown in
red and the email can't be approved until someone fixes it.

## Accuracy

Measured on Dec 29, 2026 with `python evaluate.py`, on the sample file:

| | Result |
|---|---|
| Real AI emails that passed every check on the first try | 39 of 39 (13 people, 3 times each) |
| Planted bad emails that were caught | 16 of 16 |

What these numbers do and don't mean:

- "Passed" means passed the six checks above. It doesn't mean the wording was perfect.
- The planted emails have mistakes **we put in on purpose**. In this measurement the AI made no mistake for the checks
  to catch.
- The instructions to the AI were written using this same sample file, so other files could do worse.
- The checks can't see grammar or meaning. Reading the emails by eye while building found incomplete sentences, "is"
  where it should be "are", a muddled sentence, and one that called our private note "your note". We fixed the
  instructions, measured again, and found none of these in the 39 emails counted above.

## What doesn't work yet

- It can't send email. Approving only records the decision.
- CC shows names, not addresses, and there is no address on file for one of our own team.
- Missing details, such as a due date or contact, have to be fixed in Excel and loaded again.
- Refreshing the page starts again. Received items and approved emails are in the `output/` copy, but emails that
  weren't approved or skipped, and confirmed dates, are lost.
- The checks can't judge tone or meaning. They also don't check how many reminders an email says were sent, or what a
  friendly or firm email says is being held up.
- It only reads files laid out like the sample, and only understands English dates.

## What's made up

Everything in the sample file: people, companies, towns and projects. The email addresses end in `.example` and can't
receive mail. "Today" is Dec 29, 2026, set in the file's Settings tab.

## AI tools and packages

- **Claude Sonnet 5.6** writes the emails, through the Claude API.
- **Claude Code** (Claude Opus 5.6) wrote the code, tests and documents, following our brief.
- Packages: `streamlit`, `openpyxl`, `anthropic`, `pydantic`, `python-dotenv`, `pytest`.
