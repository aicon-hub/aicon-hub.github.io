#!/usr/bin/env python3
"""Refuse a commit that deletes files the publisher did not author.

    python3 scripts/check_staged.py [--allow PATH ...]

A publish copies a package into the site, and one wrong `git add -A assets`
records every file that happened to be missing from the working tree as a
deletion. On 26 December that removed another agent's channel posters. Run this
after staging and before committing: it exits 1 when the staged set contains a
deletion, unless that path is named with --allow.
"""
import subprocess
import sys


def main(argv):
    allow = set()
    i = 0
    while i < len(argv):
        if argv[i] == '--allow' and i + 1 < len(argv):
            allow.add(argv[i + 1])
            i += 2
        else:
            i += 1
    out = subprocess.run(['git', 'diff', '--cached', '--name-status'],
                         capture_output=True, text=True).stdout.strip()
    if not out:
        print('nothing staged')
        return 0
    bad = []
    added = 0
    for line in out.splitlines():
        parts = line.split('\t')
        status = parts[0]
        if status.startswith('D'):
            path = parts[-1]
            if path not in allow:
                bad.append(path)
        elif status.startswith(('A', 'M')):
            added += 1
    if bad:
        print('refusing: the staged set deletes files that this change did not author')
        for p in bad:
            print('  deleted', p)
        print('If a deletion is intended, re-run with --allow <path> for each one.')
        return 1
    print(f'ok: {added} added or modified, no unexpected deletions')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
