# Video script (about 2 minutes 40 seconds)

**Before recording:** start the tool with `streamlit run app.py`. Run `python evaluate.py` in a terminal and leave the
result on the screen. Close anything that shows your name. Writing the emails takes about 10 seconds, so keep talking
or cut it.

| Time | Show | Say |
|---|---|---|
| 0:00 | The empty start page | "If you run several construction projects, a lot of people owe you things: drawings, reports, sign-offs. Chasing them is slow, and it's easy to get a date wrong. This tool finds what's late and writes the reminders. A person approves every one." |
| 0:15 | Press **Load the sample file** | "I load the Excel list. All the people and companies in it are made up." |
| 0:22 | **Overdue** tab, then switch to **Person** | "24 items are overdue. Here they are by project, and here by person. Plain code works this out, not AI. The reminder rules come from the Settings tab." |
| 0:40 | **Emails** tab, press **Write 13 emails** | "Now the AI writes one email per person. It only sees that person's facts." |
| 0:52 | Daniel's email, then Margot's right above it | "Daniel's is a friendly first reminder. Margot has already had one, so this email is firm and asks for a delivery date." |
| 1:07 | Avery's email | "Avery is harder: four items, three projects, and two people on our side asking. It's one email, signed by Dana, with Reid and Avery's escalation contact copied. It used the note that two promised dates were missed." |
| 1:24 | Felix's card | "Felix has no email address. The tool doesn't guess. It says to call." |
| 1:31 | Margot's email: **Edit**, add "by Friday" after "deliver them", **Save and check** | "Every email is checked against the spreadsheet. I'll plant a mistake: a Friday deadline nobody gave. It's caught, and I can't approve it." |
| 1:46 | **Edit**, take it out, **Save and check**, then **Approve** | "I fix it and approve it. It can't send email, so this only records my decision." |
| 1:55 | **Overdue** tab, press **Mark received** on OI-009 | "Daniel's schedule arrives. I mark it received, and it leaves the list." |
| 2:04 | The terminal with the `evaluate.py` result | "I had the AI write all 13 emails three times. 39 out of 39 passed every check on the first try. I also planted 16 bad emails, and the checks caught all 16. Those mistakes were mine, not the AI's." |
| 2:20 | The README's "What doesn't work yet" | "It can't send email yet, and I've only tested it on this made-up file. The checks also can't judge grammar or tone. I found real grammar mistakes by reading the emails, so I fixed the AI's instructions and tested it again. Thanks for watching." |
