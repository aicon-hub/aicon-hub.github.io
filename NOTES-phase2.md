# Phase 2 audit fixes, branch phase2-audit

Nothing here merges to main or goes live without the owner's review.

## Batch 1, item 1: Closing soon shows only real applicant deadlines

State found on main, 29 December 2026:

- `scripts/build-pages.py` already filters the panel to `kind == "applicant"`, and its
  comment says a release date and an institution-side step are not applicant deadlines.
  So the filter the audit asked for exists in the build.
- What the filter cannot do is decide for a post that never tagged its entries. I scanned
  every `aicon-deadlines` block in `posts/`: every entry either carries a kind or reads as
  an applicant action, and the two heuristic hits are genuine applicant steps (documents to
  the institution, a scholarship listing). No entry needs retagging today.
- The live panel data is the real defect: `assets/2026/deadlines-data.json` ships five rows,
  four of them expired in October, and they are removed only in the browser by
  `assets/2026/deadlines.js`. A reader with scripts off, or a crawler, sees expired deadlines
  in the panel. The build already skips expired dates when it collects them, so the file is
  stale from an older build rather than wrong logic.

Proposed fix for review: make the build write only rows that are still open on the build
date, and add a check to `check_deadline_conflicts.py` that fails when the data file carries
a date before the build date. That closes the gap without changing how entries are collected.

## Still to come in batch 1

Order from the audit: AICTE Pragati change log, one header and footer, homepage block
dedupe, SEO, privacy policy draft, Malayalam rewrite samples.

The audit document itself is not on this machine (it was in the sandbox that rebuilt), so
the remaining items are being worked from the order above. The audit's own findings would
let this move faster and avoid re-deriving defects.
