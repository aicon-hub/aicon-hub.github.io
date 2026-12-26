#!/usr/bin/env python3
"""Flag posts that state two different dates for the same deadline.

    python3 scripts/check_deadline_conflicts.py posts/*.html

Each date is paired with the deadline wording in front of it. Two dates that
share the same wording inside one post are reported, because a reader cannot
tell which one is the real cut-off. It flags only; a person decides the date.
"""
import re
import sys
from pathlib import Path

MONTHS = 'January|February|March|April|May|June|July|August|September|October|November|December'
DATE = re.compile(r'(\d{1,2})\s+(?:' + MONTHS + r')\s+(\d{4})', re.I)
VERBS = r'(?:close[sd]?|closing|open(?:s|ed)?|end(?:s|ed)?|apply by|last date|deadline|due|verification|register by|registration)'
KEY = re.compile(VERBS + r'[^.\d]{0,60}$', re.I)
HISTORY = re.compile(r'\b(earlier|previous|previously|then showed|supersedes|superseded|before the extension|now shows|used to)\b', re.I)


def body(raw):
    t = re.sub(r'<script.*?</script>', ' ', raw, flags=re.S)
    t = re.sub(r'<style.*?</style>', ' ', t, flags=re.S)
    t = re.sub(r'<[^>]+>', ' ', t)
    return re.sub(r'\s+', ' ', t)


def norm(s):
    words = [w for w in re.findall(r'[a-z]+', s.lower()) if w not in ('the', 'a', 'an', 'on', 'for', 'and', 'of', 'to', 'is', 'are', 'will', 'be')]
    return ' '.join(words[-4:])


def check(path):
    raw = Path(path).read_text(errors='ignore')
    text = body(raw)
    seen = {}
    for m in DATE.finditer(text):
        before = text[max(0, m.start() - 90):m.start()]
        sentence = text[max(0, m.start() - 220):m.end()]
        if HISTORY.search(sentence):
            # A post that narrates an extension says so ("earlier check", "superseded"),
            # and two dated lines there are history, not a contradiction.
            continue
        km = KEY.search(before)
        if not km:
            continue
        key = norm(km.group(0))
        if not key or 'verification' in key:
            # NSP scheme tables list a verification date per scheme, so one post
            # can carry four of them without contradicting itself.
            continue
        seen.setdefault(key, set()).add(f'{int(m.group(1))} {m.group(0).split()[1].capitalize()} {m.group(2)}')
    return {k: v for k, v in seen.items() if len(v) > 1}


def main(argv):
    paths = argv or sorted(str(p) for p in Path('posts').glob('*.html') if p.name != 'index.html')
    flagged = 0
    for p in paths:
        try:
            conflicts = check(p)
        except FileNotFoundError:
            print(f'{p}: not found')
            continue
        if not conflicts:
            continue
        flagged += 1
        print(f'\n{p}')
        for key, dates in conflicts.items():
            print(f'  "{key}": ' + ' / '.join(sorted(dates)))
    print(f'\n{flagged} post(s) state two dates for the same deadline.')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
