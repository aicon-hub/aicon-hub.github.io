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

## Batch 1, item 2: AICTE Pragati change log

Done in `posts/aicte-pragati-scholarship-girl-students.html`: a "What changed, and when" section
with two dated lines, the 1 December 2026 re-read of the NSP dates and the superseded 31 October
2026 date that the earlier version of the guide carried, plus a line saying a new date gets a new
line rather than a rewrite. Nothing about eligibility, amount or steps is restated. Style lint
clean. The page still misses og:image, a card and a source line, which is the SEO item, not this
one, and it is unchanged by this commit.

## Batch 1, item 3: one header and footer

Census across the 878 pages under posts/ and ml/posts/, taken on the branch:

| header | pages |
| --- | --- |
| standard shell header, with aria controls | 145 |
| older custom header (site-header, logo lockup, no aria) | 22 |
| legacy `<header class="top">` | 699 |
| no header element at all | 12 |

Footers: 173 pages carry `class="site-footer"`, 705 carry a bare `<footer>` with no class.
Only 104 pages load `assets/2026/aicon-2026.css`, which is what the standard header is styled by.

That is three design generations, not one header with three spellings. Porting the standard
header and footer onto a page that does not load the shell CSS would render it unstyled, so this
cannot be a search-and-replace over 721 pages.

Proposed order, for review before anything is changed:

1. The 22 series pages (site-header with their own lockup). Same design family, standard shell
   CSS present on most; swap header and footer, add the CSS link where it is missing, then show
   three of them rendered.
2. The 12 pages with no header element. Add the standard header and footer, same preview.
3. The 699 legacy pages. This is a page-level restyle, not a swap: they load assets/style.css and
   assets/article.css. Best done in one visible wave with a preview of five pages across the
   oldest and newest of them, because it changes how a large part of the site looks.

Nothing in this item has been changed on the branch yet, because every option changes pages the
owner will see and the census is what he needs to pick between them.

## Asset folders with no page (recorded 30 December 2026)

Found while checking a report that `assets/gl/poster-square-1080.png` was a stale copy of the
Google Lens poster. It is not: `assets/gl/` is the Gemini Live post's folder
(`posts/gemini-live-proactive-agent-background-tasks-india-guide.html`, five figures, og:image and
card thumbnail `01-live-pill.png`, posters 87,962 bytes). The Lens post lives in `assets/ln/`, whose
poster is 70,978 bytes, sha256 300f7597. Nothing in `assets/gl/` was removed.

21 folders under `assets/` are referenced by no tracked file in the repo, 74 files in all. Checked
with a plain search for `assets/<folder>/` across every file except `_site/`. File counts in brackets:

claude56 (2), cyber-safe-yuva-2026 (2), eg26 (5), gconn26 (2), geminititanium (1), helium26 (2),
ilovepdf-breach-2026 (2), imd27 (8), isro-start-2027 (2), jago26 (6), koya-fresh-2026 (2),
mandahasam (2), onemillionprompters (1), pratiksha26 (6), research-visuals (2), science-next-2027 (2),
serv00 (2), ss (8), tata-merit26 (7), telegram-news26 (1), vidyasamunnathi26 (9).

Each reads as the asset folder of a post whose page was removed without the folder going with it. The
removal rule now takes the page, its own asset folder, its card and its sitemap entry, so these are
leftovers from before it was applied.

Kept, not removed. Storage is not tight, and one of them may be the only copy of an image an older
post still links to from outside the repo. Owner's call on 30 December: leave them.

## Item 3 status, 30 December 2026

The census above is what was found on the branch. Since then this has gone live on main:

- Wave 1, `ddba0ac` and `c2571c5`: the 22 series pages. Each got `aicon-2026.css`, `data-theme="light"`,
  the shell header without the theme toggle, the standard footer, and the old header and footer CSS
  rules removed from its inline `<style>`. `c2571c5` restored the standard footer's gmail address
  verbatim after the first pass had dropped it.
- Footer fixes, `0728057` and `ec17888`: one-column footer grid under 560px, the page's own floating
  up-arrow hidden where the footer already carries a to-top, and 56px of bottom padding under the
  footer on phones.
- Wave 2, `560201a`: the 12 pages listed as having no header element under `posts/` are all
  meta-refresh redirect stubs of 10 to 49 words, so nothing was added to them. The wave was done on
  the three pages that genuinely had neither header nor footer, `privacy.html`, `terms.html` and
  `write/style-rules.html`, each with the shell header and footer, `aicon-2026.css`,
  `data-theme="light"` and a small article container block, since they had no content styling at all.
- Backups for both waves are in `backups/2026-12-30/wave1/` and `backups/2026-12-30/wave2/`,
  committed in `b22e0ba`.

Cache-bust note: the build pins the stylesheet query string, so an edit to a stylesheet does not
reach readers until that string changes. `ec17888` bumped `editorial.css?v=` to `20261230footer` in
`scripts/build-pages.py`. Any later edit to `editorial.css` needs the same bump, or the change stays
invisible on the live site.

Wave 3, the 699 legacy pages, is not pushed. One sample has the treatment applied locally for the
owner to judge: `posts/winter-research-admissions-2026-27-iit-ms-mtech-research-guide.html`. What it
changes beyond the header strip, measured at 360px: figures widen from 240px to 320px, the byline
drops from one 16px orange line to a red author link over an 11px grey date line, h1 weight 700 to
600, list items 15px to 16px, paragraph line-height 28 to 29.6, h3 18px to 20px. Nothing from wave 3
goes live until the owner decides.
