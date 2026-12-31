# Style linter changelog

`scripts/style-lint.py` flags wording, punctuation and headings. It never rewrites a page, because a rewrite can change a fact. The rules come from `write/style-rules.md`.

This file exists because a rule that keeps getting narrowed is a rule nobody can explain a year later. Every change to the word list, the shape patterns or the exemptions gets one entry here: the date, the commit, what changed, and the reason. A narrowing without a recorded reason is a bug.

## How to read an entry

- **Rule**: the pattern or phrase, and what it now does differently.
- **Why**: the false positive that forced the change, or the miss it closes.
- **Asked by**: whose call it was, when it was not mine.

## 2026-12-31, d42deec: the word list skips quoted source text

- **Rule**: the `WORDS` phrases no longer fire inside a pair of straight double quotes. Everything outside quotes is checked as before, including a second instance of the same phrase in the same sentence.
- **Why**: a Google Photos guide quoted the help page's own words, "is designed to be private and not shared", and the linter wanted the quote rewritten to "does" or "will". Editing a source's quoted words to satisfy a style rule misreports the source.
- **Asked by**: main, after the page was held: "A style gate must never make us rewrite a source's own words."

## 2026-12-31, 451180b: vague authority stops firing on an absent claim

- **Rule**: `many users` was a bare alternative in the vague-authority pattern, so any mention of it failed. It now fires only when the users are made to say or do something: `many users say, believe, report, prefer, find, think, agree, expect`. `users report` and the experts, studies, research and widely parts are unchanged.
- **Why**: a security post wrote "the note does not say how many users were affected", which asserts that no such claim exists. The rule is there to catch a quantity attributed to nobody, not the word users.
- **Asked by**: main, after I had worked around it by changing the page's wording: "Fix the lint, not the prose."

## 2026-12-31, this commit: a code span names a rule, so it is not prose

- **Rule**: the shape patterns skip the same spans the word list already skips, and both now skip text inside backticks as well as text inside straight double quotes.
- **Why**: the changelog itself failed the gate, because describing a rule means naming its pattern. A document about the rules cannot be written in prose that never mentions them. The same applies to any page that quotes a source's sentence containing one of the shapes.
- **Asked by**: main, on the record-keeping ask: "keep a short changelog of rule changes with the reason for each, so a year of narrowing does not quietly turn the gate into something nobody can explain." The file could not be kept without this.

## Rules as they stand on 31 December 2026

Recorded here so a later narrowing can be read against the state it changed.

- **Word list**: the AI-slop vocabulary in `write/style-rules.md`, roughly sixty phrases, each with a plain replacement in the third column. Exempt when the phrase is part of a company or programme name, an email address, a URL, a capitalised title, a quoted passage, or a code span.
- **Shape patterns**: `not just X but Y`; `it is not X, it is Y`; trailing -ing judgement; `vague authority`; `stacked hedge`; summary opener; outline ending. Exempt inside quotes and code spans, as above.
- **Punctuation**: em dash, curly double and single quotes, curly apostrophe, ellipsis character.
- **Headings**: no emoji or symbol as the first character of an h2 or h3.

The gate is run on pages and on the notes that go with them. It is not run on `write/style-rules.md`, which has to show the bad wording to define it.
