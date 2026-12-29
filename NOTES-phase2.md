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
- Correction, 29 December: the live panel is not stale. The live
  `assets/2026/deadlines-data.json` carries 25 rows, every one still open, and the homepage
  serves the same 25. What is stale is a committed copy at `assets/2026/deadlines-data.json`
  that nothing reads: the build writes only into `_site/`. That copy is deleted here so it
  cannot mislead the next person, as it misled me.

What this item actually needed, then, is a guard rather than a repair:

- `scripts/check_closing_soon.py` fails when a row on the panel is not an applicant deadline
  or is already expired. It reads the built data and says so when there is no build, so it
  can run before a push without a build step. Run against today's build: 25 rows, 0 problems.

The five dates the audit named are all excluded from the panel now, checked one by one:
Koya renewal (the 28 December forwarding date is no longer an entry, the student window to
15 January is), JEE Main city intimation slip (kind release), ICTS referee deadline and ICAR
institute verification and NMMS state verification (kind institution).

## Still to come in batch 1

Order from the audit: AICTE Pragati change log, one header and footer, homepage block
dedupe, SEO, privacy policy draft, Malayalam rewrite samples.

The audit document itself is not on this machine (it was in the sandbox that rebuilt), so
the remaining items are being worked from the order above. The audit's own findings would
let this move faster and avoid re-deriving defects.
