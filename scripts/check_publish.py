#!/usr/bin/env python3
"""Check a post against the publish checklist before it is pushed.

    python3 scripts/check_publish.py posts/<slug>.html [--government] [--malayalam]

Reports each item as OK or MISSING. It checks the page and its listing entry;
it does not judge the facts inside the post.
"""
import re
import sys
from pathlib import Path


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    path = Path(argv[0])
    flags = set(a for a in argv[1:] if a.startswith('--'))
    raw = path.read_text(errors='ignore')
    slug = path.stem
    index = Path('posts/index.html').read_text(errors='ignore')
    sitemap = Path('sitemap.xml').read_text(errors='ignore') if Path('sitemap.xml').exists() else ''
    rows = []

    def add(name, ok, detail=''):
        rows.append((name, ok, detail))

    og = re.search(r'property="og:image" content="([^"]+)"', raw)
    tw = re.search(r'name="twitter:image" content="([^"]+)"', raw)
    card = re.search(r'name="twitter:card" content="([^"]+)"', raw)
    add('og:image', bool(og and og.group(1).startswith('https://')), og.group(1)[:80] if og else 'missing')
    add('twitter:image', bool(tw and tw.group(1).startswith('https://')), tw.group(1)[:80] if tw else 'missing')
    add('twitter:card', bool(card and card.group(1) == 'summary_large_image'), card.group(1) if card else 'missing')
    add('description meta', 'name="description" content="' in raw)
    add('JSON-LD Article', '"@type": "Article"' in raw or '"@type":"Article"' in raw)
    add('disclaimer line', 'not a government publication' in raw)
    has_ml = 'lang="ml"' in raw
    has_toggle = 'lang-toggle' in raw
    if '--malayalam' in flags:
        add('Malayalam body', has_ml)
        add('language toggle', has_toggle)
    elif '--government' in flags and has_ml and not has_toggle:
        add('language toggle', False, 'Malayalam body present without a toggle')
    add('card in posts index', f'href="/posts/{slug}.html"' in index or f'href="{slug}.html"' in index)
    add('sitemap entry', f'/posts/{slug}.html' in sitemap)
    add('no em or en dash', not re.search(r'[\u2013\u2014]', raw))

    bad = 0
    for name, ok, detail in rows:
        if not ok:
            bad += 1
        print(f"{'OK  ' if ok else 'MISS'}  {name}" + (f"  ({detail})" if detail and not ok else ''))
    print(f'\n{len(rows) - bad}/{len(rows)} checks pass')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
