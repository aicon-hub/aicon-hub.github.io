# AiCoN site: instructions for automated agents

## What this repo is

The AiCoN site, a static site for readers in India and Kerala. Pages live as
`posts/*.html` with their images under `assets/`. `scripts/build-pages.py` reads
the posts and writes the built site into `_site/`, including the listings,
cards, sitemap and homepage rows. GitHub Pages publishes `_site` through
`.github/workflows/pages.yml`, on every push to `main` and on a daily cron.
Never edit `_site/` by hand: it is generated.

## Build and checks

Run these from the repo root. A package is not published until they pass.

    python3 scripts/install_package.py --post PKG/page.html --slug <slug> --assets PKG/assets/x:assets/x
    python3 scripts/check_duplicate.py posts/<slug>.html
    python3 scripts/style-lint.py posts/<slug>.html
    python3 scripts/check_publish.py posts/<slug>.html [--government] [--malayalam]
    python3 scripts/build-pages.py
    python3 scripts/check_staged.py

`check_publish.py` prints the kind of post it decided this was on its first line.
`check_staged.py` refuses a commit that deletes files nobody meant to delete.

## Hard rules

- No invented facts, dates, amounts or availability. Official sources only, and
  say when something could not be confirmed. Every figure and deadline carries
  the date it was checked.
- Style follows `write/style-rules.html`: no em dashes, no curly quotes, no
  marketing words, straight quotes, plain headings.
- Every post carries at least four real official images, each with a caption
  saying what it shows and where it came from. Never a screenshot of a search
  page or a stock photo standing in for an official frame.
- Posters follow the poster rules: the official mark on the artwork, a 1080x1080
  square and a 1080x1920 tall, facts printed on them, and a pairing poster made
  by `scripts/pairing_poster.py` under a fresh filename.
- A government post carries the line "not a government publication". A general
  post does not, and must not be failed for lacking it.
- Nothing merges to `main` or goes live without the owner's approval when it
  changes a page, a card, a script or the design. The routine scheduled posts
  publish themselves under their standing arrangement.

## Traps we have already hit

- `scripts/remote_media.py` strips `media-credit` paragraphs unless they read as
  a disclaimer, so a credit written as a plain paragraph can vanish.
- GitHub Pages caches a 404 per path for a minute or two after a deploy lands,
  and a query string does not clear it. A new filename is the only reliable
  bypass.
- A poster URL that answers 200 in a browser does not prove the channel bot can
  fetch it. Check the post that actually went out.
- A package built from an old copy inherits its head fields: description, og
  tags and JSON-LD dates can belong to another article. `check_publish.py`
  catches most of this.

## Where things live

- `posts/` articles, and `posts/index.html`, the listing
- `assets/` images, posters and per-post folders
- `scripts/` build, checks and package tools
- `docs/package-checklist.md` the publish checklist
- `.github/workflows/` Pages deploy and the Telegram jobs
