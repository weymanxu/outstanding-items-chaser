"""Measures how often the AI gets an email right. Start it with: python evaluate.py

1. Writes every email in the sample file 3 times and counts how many pass the checks on the first try.
2. Runs emails with mistakes planted on purpose through the same checks, to see if they are caught.
"""

import json
from collections import Counter
from pathlib import Path

from checks import check_email
from emails import MODEL, get_client, write_emails
from tests.bad_emails import PLANTED, load_emails

ROUNDS = 3
RESULTS_FILE = Path(__file__).parent / "output" / "evaluation.json"


def measure_ai(items, emails):
    """Write every email several times. Returns all the results, first tries included."""
    return write_emails(get_client(), emails * ROUNDS, items)


def measure_planted(items, emails_by_person):
    """Check the planted bad emails. Returns whether each one was caught, and why."""
    results = []
    for name, person, good, old, new, expected in PLANTED:
        problems = check_email(emails_by_person[person], "Overdue items", good.replace(old, new), items)
        caught = any(expected in problem for problem in problems)
        results.append({"Planted mistake": name, "Caught": caught, "Problems": problems})
    return results


def main():
    items, emails_by_person = load_emails()
    emails = [email for email in emails_by_person.values() if email["To"]]

    print(f"Writing {len(emails)} emails {ROUNDS} times with {MODEL}...")
    results = measure_ai(items, emails)
    written = [result for result in results if "Error" not in result]
    first_try = [result for result in written if not result["First problems"]]
    in_the_end = [result for result in written if not result["Problems"]]

    print("\nREAL AI EMAILS")
    print(f"Passed every check on the first try: {len(first_try)} of {len(results)}")
    print(f"Passed after one retry at most:      {len(in_the_end)} of {len(results)}")
    print(f"Not written because of an error:     {len(results) - len(written)}")
    failures = Counter((result["Person"], problem) for result in written for problem in result["First problems"])
    for (person, problem), count in failures.most_common():
        print(f"  {count}x {person}: {problem}")

    planted = measure_planted(items, emails_by_person)
    print("\nPLANTED BAD EMAILS (mistakes we put in on purpose, not made by the AI)")
    print(f"Caught: {sum(result['Caught'] for result in planted)} of {len(planted)}")
    for result in planted:
        print(f"  {'caught' if result['Caught'] else 'MISSED'}: {result['Planted mistake']}")

    RESULTS_FILE.parent.mkdir(exist_ok=True)
    RESULTS_FILE.write_text(json.dumps({"Model": MODEL, "AI": results, "Planted": planted}, indent=2), encoding="utf-8")
    print(f"\nEvery email is saved in {RESULTS_FILE.relative_to(Path(__file__).parent)}")


if __name__ == "__main__":
    main()
