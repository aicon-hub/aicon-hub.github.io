#!/usr/bin/env python3
"""Check the Closing soon panel: only applicant deadlines, none already expired.

    python3 scripts/check_closing_soon.py

Reads the built panel data (_site/assets/2026/deadlines-data.json) when it exists,
because that file is what the homepage serves. Without a build it says so and exits 0
rather than guessing, so it can sit in a pre-push check without a build step.

Fails when:
  - a row's date is before today in Asia/Kolkata, or
  - a row is not an applicant deadline (kind other than "applicant").
"""
import datetime
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = [ROOT / '_site' / 'assets' / '2026' / 'deadlines-data.json',
        ROOT / '_site' / 'assets' / 'deadlines-data.json']


def today_ist():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5, minutes=30))).date()


def main():
    path = next((p for p in DATA if p.exists()), None)
    if path is None:
        print('no built panel data (_site not built), nothing to check')
        return 0
    rows = json.loads(path.read_text(encoding='utf-8'))
    today = today_ist()
    problems = []
    for row in rows:
        date = (row.get('date') or '')[:10]
        kind = row.get('kind', 'applicant')
        title = row.get('title', '')
        if kind != 'applicant':
            problems.append(f'not an applicant deadline ({kind}): {date} {title}')
        if date:
            try:
                if datetime.date.fromisoformat(date) < today:
                    problems.append(f'expired on the panel: {date} {title}')
            except ValueError:
                problems.append(f'unreadable date {date!r}: {title}')
    print(f'{len(rows)} rows in {path.relative_to(ROOT)}')
    for p in problems:
        print('  FAIL', p)
    print(f'{len(problems)} problem(s)')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
