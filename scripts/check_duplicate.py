#!/usr/bin/env python3
"""Find an existing AiCoN post for the same contest, scheme or product.

Two posts are treated as the same subject when their titles carry the same
distinctive words, when they share two or more official pages, or when the page
they share is the only source one of them cites. A single shared page on its own
is reported as a shared source, not as a match: two posts can cite the same
roundup or notice for a recommendation and still be about different things.
Used before staging a package (python3 scripts/check_duplicate.py package.html)
and by the build, which prints whatever it finds and writes
_site/duplicate-check.json.
"""
import json
import re
import sys
from html import unescape
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
POSTS = ROOT / 'posts'
SITE = 'aicon-hub.github.io'
HOUSE = ('icon4tech.blogspot.com', 't.me/aiconictalks', 't.me/AiCoN4tech',
         'whatsapp.com/channel', 'github.com/aicon-hub', 'fonts.g', 'googletagmanager',
         'googletagservices', 'google-analytics', 'youtube.com/@iirsoutreachdehradun')
STOP = set('''a an the and or of for to in on at by with from is are was were be been this that these those
your you our we it its as into about after before how what why when where who which not no if so also
new free guide 2026 2027 india indian kerala online apply applications application form last date
close closes closing open opens entry entries enter register registration rs check checked here full
details official page site read more all can will may must'''.split())


def text_of(path):
    return Path(path).read_text(errors='ignore')


def is_stub(html):
    return 'http-equiv="refresh"' in html


def title_of(html):
    m = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.S) or re.search(r'<title>(.*?)</title>', html, re.S)
    if not m:
        return ''
    return ' '.join(unescape(re.sub(r'<[^>]+>', ' ', m.group(1))).split())


def body_of(html):
    m = re.search(r'<article\b.*?</article>', html, re.S)
    if m:
        return m.group(0)
    m = re.search(r'<main\b.*?</main>', html, re.S)
    return m.group(0) if m else html


def external_urls(html):
    urls = set()
    for m in re.finditer(r'href="(https?://[^"]+)"', body_of(html)):
        u = m.group(1).split('#')[0].rstrip('/')
        host = urlparse(u).netloc.lower()
        if SITE in host or any(h in u or h in host for h in HOUSE):
            continue
        urls.add(u)
    return urls


def tokens(title):
    words = re.findall(r'[a-z0-9]+', title.lower())
    return {w for w in words if len(w) > 2 and w not in STOP}


def load_corpus(exclude=None):
    out = []
    for p in sorted(POSTS.glob('*.html')):
        if p.name in ('index.html', 'article-template.html') or p.name == exclude:
            continue
        html = text_of(p)
        if is_stub(html):
            continue
        out.append(dict(path='posts/' + p.name, title=title_of(html),
                        urls=external_urls(html), tokens=tokens(title_of(html))))
    return out


def url_frequency(corpus):
    df = {}
    for item in corpus:
        for u in item['urls']:
            df[u] = df.get(u, 0) + 1
    return df


def compare(candidate, corpus, df=None):
    hits = []
    for item in corpus:
        shared = candidate['urls'] & item['urls']
        if df is not None:
            shared = {u for u in shared if df.get(u, 0) <= 3}
        t1, t2 = candidate['tokens'], item['tokens']
        overlap = t1 & t2
        jac = len(overlap) / len(t1 | t2) if (t1 | t2) else 0.0
        reasons = []
        if shared:
            reasons.append('same official page: ' + ', '.join(sorted(shared)[:3]))
        if jac >= 0.6:
            reasons.append('title overlap %.2f: %s' % (jac, ', '.join(sorted(overlap)[:8])))
        elif shared and jac >= 0.3:
            reasons.append('title overlap %.2f: %s' % (jac, ', '.join(sorted(overlap)[:8])))
        if not reasons:
            continue
        subject = bool(
            jac >= 0.6
            or len(shared) >= 2
            or (shared and min(len(candidate['urls']), len(item['urls'])) <= 1)
        )
        hits.append(dict(path=item['path'], title=item['title'], reasons=reasons,
                         strong=subject, subject=subject, shared=sorted(shared)[:3],
                         jac=round(jac, 2)))
    hits.sort(key=lambda h: (not h['subject'], -len(h['reasons'])))
    return hits


def check_file(path):
    html = text_of(path)
    candidate = dict(title=title_of(html), urls=external_urls(html), tokens=tokens(title_of(html)))
    corpus = load_corpus(exclude=Path(path).name)
    return candidate['title'], compare(candidate, corpus, url_frequency(corpus))


def corpus_duplicates(strong_only=True, titles_only=False):
    """Pairs of live posts that look like the same subject."""
    corpus = load_corpus()
    df = url_frequency(corpus)
    seen, out = set(), []
    for i, item in enumerate(corpus):
        rest = corpus[:i] + corpus[i + 1:]
        for hit in compare(item, rest, df):
            if strong_only and not hit.get('strong'):
                continue
            if titles_only and hit.get('jac', 0) < 0.6:
                continue
            key = tuple(sorted((item['path'], hit['path'])))
            if key in seen:
                continue
            seen.add(key)
            out.append(dict(a=item['path'], b=hit['path'], title=item['title'], reasons=hit['reasons']))
    return out


def main(argv):
    if '--all' in argv:
        dups = corpus_duplicates()
        print('duplicate check: %d suspicious pairs' % len(dups))
        for d in dups[:40]:
            print('  %s  <->  %s' % (d['a'], d['b']))
            for r in d['reasons']:
                print('     -', r)
        return 0
    targets = [a for a in argv if not a.startswith('-')]
    if not targets:
        print('usage: check_duplicate.py <article.html> [...] | --all')
        return 2
    found = False
    shared_only = False
    for t in targets:
        title, hits = check_file(t)
        print('checking: %s' % title)
        if not hits:
            print('  no existing post matches this by official page or title')
            continue
        for h in hits:
            if h['subject']:
                found = True
                print('  MATCH %s' % h['path'])
                print('        %s' % h['title'])
                for r in h['reasons']:
                    print('        - %s' % r)
            else:
                shared_only = True
                print('  SHARED SOURCE %s' % h['path'])
                print('        %s' % h['title'])
                print('        - cites the same page, background only: %s' % ', '.join(h['shared']))
    if not found and shared_only:
        print('  no subject overlap: the shared page is a source both posts cite')
    return 1 if found else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
