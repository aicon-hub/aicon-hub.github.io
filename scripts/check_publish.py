#!/usr/bin/env python3
"""Check a post against the publish checklist before it is pushed.

    python3 scripts/check_publish.py posts/<slug>.html [--government] [--malayalam]

Reports each item as OK or MISSING. It checks the page and its listing entry;
it does not judge the facts inside the post. The first line names the kind of
post it decided this was, because the government disclaimer is required only on
government posts.
"""
import re
import struct
import sys
from pathlib import Path


def png_size(path):
    """Return (width, height) from a PNG header, or None."""
    try:
        head = Path(path).read_bytes()[:24]
    except OSError:
        return None
    if len(head) < 24 or head[:8] != b'\x89PNG\r\n\x1a\n':
        return None
    return struct.unpack('>II', head[16:24])


def poster_findings(poster_dir, notes_path, kind='general'):
    """Check the two posters a package must carry.

    The artwork itself still needs an eye: this checks the files, their exact
    size, and that the package declares the official image it used and the facts
    the status poster carries. It cannot read the pixels.
    """
    out = []
    d = Path(poster_dir)
    files = sorted(d.rglob('*.png')) if d.exists() else []
    square = [f for f in files if png_size(f) == (1080, 1080)]
    tall = [f for f in files if png_size(f) == (1080, 1920)]
    out.append(('poster 1080x1080', bool(square), square[0].name if square else 'missing or wrong size'))
    out.append(('poster 1080x1920', bool(tall), tall[0].name if tall else 'missing or wrong size'))
    text = Path(notes_path).read_text(errors='ignore') if notes_path and Path(notes_path).exists() else ''
    official = bool(re.search(r'\b(official|notice|logo|emblem)\b|\bown (cards?|images?|art|artwork)\b', text, re.I))
    out.append(('official image declared', official, 'notes must name the official mark or notice used'))
    facts = [ln for ln in text.splitlines() if ln.strip().startswith(('-', '*')) and re.search(r'\d', ln)]
    out.append(('status poster facts declared', len(facts) >= 3, f'{len(facts)} fact line(s) with a number, need 3'))
    if kind == 'government':
        out.append(('disclaimer declared', 'not a government publication' in text or 'disclaimer' in text.lower(), 'notes must say the disclaimer is on the posters'))
    else:
        out.append(('disclaimer declared', True, 'not required: general post'))
    return out


MONTHS = {m: i + 1 for i, m in enumerate(
    ['January', 'February', 'March', 'April', 'May', 'June', 'July',
     'August', 'September', 'October', 'November', 'December'])}

STOPWORDS = set('''a an the and or of for to in on at by with from is are was were this that these those
your you our we it its as into about after before how what why when where who which not no if so also
new free guide 2026 2027 india indian kerala online apply application applications form last date
close closes closing open opens entry entries enter register registration rs check checked here full
details official page site read more all can will may must now'''.split())


def byline_dates(raw):
    """Published and checked dates as printed in the byline, as ISO strings."""
    out = {}
    m = re.search(r'Published\s+(\d{1,2})\s+([A-Z][a-z]+)\s+(\d{4})', raw)
    if m and m.group(2) in MONTHS:
        out['published'] = '%s-%02d-%02d' % (m.group(3), MONTHS[m.group(2)], int(m.group(1)))
    m = re.search(r'checked\s+(\d{1,2})\s+([A-Z][a-z]+)\s+(\d{4})', raw)
    if m and m.group(2) in MONTHS:
        out['checked'] = '%s-%02d-%02d' % (m.group(3), MONTHS[m.group(2)], int(m.group(1)))
    return out


def words(text):
    return {w for w in re.findall(r'[a-z0-9]+', text.lower()) if len(w) > 2 and w not in STOPWORDS}


def head_findings(raw):
    """The head must describe this post, not the one the package was built from."""
    out = []
    h1 = re.search(r'<h1[^>]*>(.*?)</h1>', raw, re.S)
    title = re.sub(r'<[^>]+>', ' ', h1.group(1)) if h1 else ''
    title_words = words(title)

    desc = re.search(r'<meta name="description" content="([^"]*)"', raw)
    if desc:
        shared = title_words & words(desc.group(1))
        out.append(('description names this post', len(shared) >= 2,
                    'shares only %d words with the title: %s' % (len(shared), desc.group(1)[:70])))
    else:
        out.append(('description names this post', False, 'no description meta'))

    ld = re.search(r'"datePublished"\s*:\s*"(\d{4}-\d{2}-\d{2})"', raw)
    ldm = re.search(r'"dateModified"\s*:\s*"(\d{4}-\d{2}-\d{2})"', raw)
    by = byline_dates(raw)
    ok = True
    detail = ''
    if ld and by.get('published') and ld.group(1) != by['published']:
        ok = False
        detail = 'datePublished %s but byline says %s' % (ld.group(1), by['published'])
    if ldm and ld and ldm.group(1) < ld.group(1):
        ok = False
        detail = (detail + '; ' if detail else '') + 'dateModified %s is before datePublished %s' % (ldm.group(1), ld.group(1))
    out.append(('JSON-LD dates match the byline', ok, detail))

    og = re.search(r'property="og:image" content="([^"]+)"', raw)
    own = False
    if og:
        name = og.group(1).rsplit('/', 1)[-1]
        own = any(m.group(1).rsplit('/', 1)[-1] == name
                  for m in re.finditer(r'<img\b[^>]*\bsrc="([^"]+)"', raw))
    out.append(('share image is the post\'s own', bool(og) and own,
                'og:image is not a figure on this page' if og else 'no og:image'))
    return out

GOV_LINK = re.compile(r'href="https?://[^"]*\.(?:gov\.in|nic\.in)(?:[/"]|$)', re.I)


def post_kind(raw, flags):
    """Decide whether this is a government post, and say what decided it.

    A government post needs the "not a government publication" line. A general
    post (a product, an app, a tool) must not be failed for lacking it.
    """
    if '--government' in flags:
        return 'government', '--government flag'
    if 'lang="ml"' in raw:
        return 'government', 'Malayalam body present'
    if re.search(r'data-categories="[^"]*government', raw):
        return 'government', 'listed under government in its card categories'
    m = GOV_LINK.search(raw)
    if m:
        return 'government', 'links to an official government domain'
    return 'general', 'no government flag, Malayalam body, government category or government domain link'

def main(argv):
    if not argv:
        print(__doc__)
        return 2
    path = Path(argv[0])
    flags = set(a for a in argv[1:] if a.startswith('--'))
    poster_dir = None
    notes = None
    for i, a in enumerate(argv):
        if a == '--posters' and i + 1 < len(argv):
            poster_dir = argv[i + 1]
        if a == '--notes' and i + 1 < len(argv):
            notes = argv[i + 1]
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
    mdesc = re.search(r'<meta (?:name="description" content="([^"]*)"|content="([^"]*)" name="description")', raw)
    dlen = len((mdesc.group(1) or mdesc.group(2)) if mdesc else '')
    add('description under the build limit', 0 < dlen <= 220,
        f'{dlen} characters; scripts/build-pages.py cuts anything over 220 at the last sentence end, so the tail never reaches the served meta description')
    add('JSON-LD Article', '"@type": "Article"' in raw or '"@type":"Article"' in raw)
    kind, reason = post_kind(raw, flags)
    print('Post kind: ' + kind + ' (' + reason + ')')
    if kind == 'government' and reason != '--government flag':
        print('Review note: the government kind rests on ' + reason + ', not on an explicit flag. '
              'Check that this really is a government notice before relying on the line requirement.')
    elif kind == 'general':
        print('Review note: no government signal found. A government notice that cites no official domain '
              'would be read as general here.')
    if kind == 'government':
        add('disclaimer line', 'not a government publication' in raw)
    else:
        add('disclaimer line', True, 'not required: ' + kind + ' post')
    has_ml = 'lang="ml"' in raw
    has_toggle = 'lang-toggle' in raw
    if '--malayalam' in flags:
        add('Malayalam body', has_ml)
        add('language toggle', has_toggle)
    elif '--government' in flags and has_ml and not has_toggle:
        add('language toggle', False, 'Malayalam body present without a toggle')
    add('card in posts index', f'href="/posts/{slug}.html"' in index or f'href="{slug}.html"' in index)
    add('sitemap entry', f'/posts/{slug}.html' in sitemap)
    add('source line', bool(re.search(r'Sources checked|Official sources', raw)))
    add('no em or en dash', not re.search(r'[\u2013\u2014]', raw))
    for name, ok, detail in head_findings(raw):
        add(name, ok, detail)
    fd_count = raw.count('class="fd-footer"')
    add('footer renders once', fd_count <= 1, f'{fd_count} Funded Abroad footer divs in the source')
    if poster_dir:
        for name, ok, detail in poster_findings(poster_dir, notes, kind):
            add(name, ok, detail if not ok else '')

    bad = 0
    for name, ok, detail in rows:
        if not ok:
            bad += 1
        print(f"{'OK  ' if ok else 'MISS'}  {name}" + (f"  ({detail})" if detail and not ok else ''))
    print(f'\n{len(rows) - bad}/{len(rows)} checks pass')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
