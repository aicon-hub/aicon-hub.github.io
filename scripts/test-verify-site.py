#!/usr/bin/env python3
"""Prove that scripts/verify-site.py fails on the faults it was written for.

    python3 scripts/test-verify-site.py

Builds a small but complete _site in a temporary directory, checks that it
passes, then breaks one thing at a time and checks that the matching check
fails and names the fault. A check that stays green on its own fault is not a
check, so this script exits 1 the moment one does.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERIFY = HERE / 'verify-site.py'
IST = timezone(timedelta(hours=5, minutes=30))
BASE = 'https://aicon-hub.github.io/'
TODAY = datetime.now(IST).date()
GIT_DAY = (TODAY - timedelta(days=60)).isoformat()


def post(name, title, day):
    return ('<!doctype html><html><head><title>%s | AiCoN</title>\n'
            '<script type="application/ld+json">{"@type":"Article","datePublished": "%s"}</script>\n'
            '</head><body><article><h1>%s</h1><p>Body.</p></article></body></html>'
            % (title, day, title))


def feed(pages):
    items = []
    for name, day in sorted(pages, key=lambda p: p[1], reverse=True):
        stamp = format_datetime(datetime.fromisoformat(day).replace(tzinfo=IST))
        items.append('<item><title>%s</title><link>%sposts/%s</link><pubDate>%s</pubDate>'
                     '<description>d</description></item>' % (name, BASE, name, stamp))
    return ('<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>'
            '<title>AiCoN</title><link>%s</link><description>d</description>%s</channel></rss>'
            % (BASE, ''.join(items)))


def sitemap(extra=()):
    urls = [BASE, BASE + 'posts/', BASE + 'funded/', BASE + 'authors/', BASE + 'write/']
    urls += [BASE + 'posts/' + n for n in ('a.html', 'b.html', 'c.html')]
    urls += list(extra)
    body = ''.join('<url><loc>%s</loc></url>' % u for u in urls)
    return ('<?xml version="1.0" encoding="utf-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            '%s</urlset>' % body)


def build_good(root):
    """A small site that satisfies every check."""
    site = root / 'site'
    pages = {'a.html': (TODAY - timedelta(days=1)).isoformat(),
             'b.html': (TODAY - timedelta(days=10)).isoformat(),
             'c.html': (TODAY - timedelta(days=40)).isoformat()}
    for name in ('posts', 'assets/2026', 'settings', 'dl', 'funded', 'authors', 'write'):
        (site / name).mkdir(parents=True, exist_ok=True)
    for name, day in pages.items():
        (site / 'posts' / name).write_text(post(name, 'Guide ' + name[0], day))
    (site / 'posts' / 'index.html').write_text(
        '<html><body>' + ''.join('<article class="post-card"><a class="card-link" href="posts/%s">x</a></article>' % n
                                 for n in pages) + '</body></html>')
    (site / 'index.html').write_text(
        '<html><body><div class="guide-grid"><article class="guide-card"><a href="posts/a.html">a</a></article></div>'
        '<p>View all 3 guides</p></body></html>')
    (site / 'feed.xml').write_text(feed(list(pages.items())))
    (site / 'sitemap.xml').write_text(sitemap())
    (site / 'llms.txt').write_text('# AiCoN\n\n- [Guides](%sposts/)\n- [Sitemap](%ssitemap.xml)\n' % (BASE, BASE))
    rows = [{'date': (TODAY + timedelta(days=5)).isoformat(), 'label': 'closes', 'title': 'Scholarship',
             'href': 'posts/a.html', 'kind': 'applicant'}]
    (site / 'assets' / 'deadlines-data.json').write_text(json.dumps(rows))
    (site / 'assets' / '2026' / 'deadlines-data.json').write_text(json.dumps(rows))
    audit = [{'path': 'posts/' + n, 'title': 'Guide ' + n[0], 'description': 'A real description of ' + n,
              'url': BASE + 'posts/' + n, 'image': None} for n in pages]
    (site / 'share-metadata-audit.json').write_text(json.dumps(audit))
    for name in ('funded', 'authors', 'write'):
        (site / name / 'index.html').write_text('<html><body>%s</body></html>' % name)
    (site / 'settings' / 'index.html').write_text('<html><body>settings</body></html>')
    (site / 'dl' / 'index.html').write_text('<html><body>download</body></html>')
    (site / 'sw.js').write_text("const CACHE = 'aicon-test';\n")
    (site / 'robots.txt').write_text('User-agent: *\nAllow: /\nSitemap: %ssitemap.xml\n' % BASE)
    (site / 'favicon-192.png').write_bytes(b'\x89PNG\r\n\x1a\n')
    (site / 'version.json').write_text(json.dumps({'version': '1.5.1', 'apk': BASE + 'v1.5.1/AiCoN-1.5.1.apk'}))
    (site / 'manifest.webmanifest').write_text(json.dumps(
        {'name': 'AiCoN', 'start_url': '/?source=pwa', 'icons': [{'src': '/favicon-192.png'}]}))
    (root / 'sw.js').write_text('// repo copy of the service worker\n')
    (root / 'settings').mkdir(exist_ok=True)
    (root / 'settings' / 'index.html').write_text('<html><body>settings</body></html>')
    (root / 'scripts').mkdir(exist_ok=True)
    (root / 'scripts' / 'build-pages.py').write_text("APP_VERSION='1.5.1'\n")
    # A page with no datePublished: its date comes from the day it entered the repo.
    (site / 'posts' / 'd.html').write_text(
        '<!doctype html><html><head><title>Guide d | AiCoN</title></head>'
        '<body><article><h1>Guide d</h1><p>Body.</p></article></body></html>')
    stamp = format_datetime(datetime.fromisoformat(GIT_DAY).replace(tzinfo=IST))
    text = (site / 'feed.xml').read_text().replace('</channel>',
        '<item><title>d.html</title><link>%sposts/d.html</link><pubDate>%s</pubDate>'
        '<description>d</description></item></channel>' % (BASE, stamp))
    (site / 'feed.xml').write_text(text)
    (site / 'sitemap.xml').write_text(sitemap(extra=[BASE + 'posts/d.html']))
    (site / 'posts' / 'index.html').write_text(
        (site / 'posts' / 'index.html').read_text().replace(
            '</body>', '<article class="post-card"><a class="card-link" href="posts/d.html">x</a></article></body>'))
    rows = json.loads((site / 'share-metadata-audit.json').read_text())
    rows.append({'path': 'posts/d.html', 'title': 'Guide d', 'description': 'A real description of d',
                 'url': BASE + 'posts/d.html', 'image': None})
    (site / 'share-metadata-audit.json').write_text(json.dumps(rows))
    subprocess.run(['git', 'init', '-q'], cwd=str(root), check=True)
    subprocess.run(['git', 'add', '-A'], cwd=str(root), check=True)
    env = dict(os.environ, GIT_AUTHOR_DATE=GIT_DAY + 'T10:00:00+0530',
               GIT_COMMITTER_DATE=GIT_DAY + 'T10:00:00+0530',
               GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@example.com',
               GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@example.com')
    subprocess.run(['git', 'commit', '-qm', 'site'], cwd=str(root), check=True, env=env)
    return site


def run(site):
    out = subprocess.run([sys.executable, str(VERIFY), str(site)], capture_output=True, text=True)
    return out.returncode, out.stdout + out.stderr


def main():
    root = Path(tempfile.mkdtemp(prefix='verify-site-test-'))
    try:
        good = build_good(root)
        code, out = run(good)
        if code != 0:
            print('A correct build was rejected; the checker is wrong:\n' + out)
            return 1
        print('ok   a correct build passes')

        faults = []

        def fault(name, expected, mutate):
            faults.append((name, expected, mutate))

        def feed_build_dates(site):
            # The 1 January 2027 fault: every item falls back to the build date.
            stamp = format_datetime(datetime.now(IST))
            (site / 'feed.xml').write_text(re.sub(r'<pubDate>[^<]+</pubDate>',
                                                  '<pubDate>' + stamp + '</pubDate>', (site / 'feed.xml').read_text()))

        def welcome_page(site):
            (site / 'posts' / 'welcome.html').write_text(
                '<html><head><title>Welcome to the template</title></head><body>'
                '<h1>{{title}}</h1><p>Lorem ipsum dolor sit amet.</p></body></html>')
            (site / 'sitemap.xml').write_text(sitemap(extra=[BASE + 'posts/welcome.html']))

        def feed_hides_newest(site):
            # What the date fallback did to the feed: the newest post drops out.
            text = (site / 'feed.xml').read_text()
            (site / 'feed.xml').write_text(re.sub(r'<item><title>a\.html</title>.*?</item>', '', text, flags=re.S))

        def sitemap_dead_loc(site):
            (site / 'sitemap.xml').write_text(sitemap(extra=[BASE + 'posts/ghost.html']))

        def sitemap_drops_post(site):
            (site / 'sitemap.xml').write_text(
                (site / 'sitemap.xml').read_text().replace('<url><loc>%sposts/c.html</loc></url>' % BASE, ''))

        def llms_broken(site):
            (site / 'llms.txt').write_text('# AiCoN\n\n- [Guides](%sposts/gone.html)\n- [Sitemap](%ssitemap.xml)\n'
                                           % (BASE, BASE))

        def deadline_expired(site):
            rows = [{'date': (TODAY - timedelta(days=1)).isoformat(), 'label': 'closes', 'title': 'Old scheme',
                     'href': 'posts/a.html', 'kind': 'applicant'}]
            (site / 'assets' / 'deadlines-data.json').write_text(json.dumps(rows))
            (site / 'assets' / '2026' / 'deadlines-data.json').write_text(json.dumps(rows))

        def deadline_disagree(site):
            (site / 'assets' / '2026' / 'deadlines-data.json').write_text('[]')

        def audit_generic(site):
            rows = json.loads((site / 'share-metadata-audit.json').read_text())
            rows[0]['description'] = 'AiCoN: your safe space for tech and AI.'
            (site / 'share-metadata-audit.json').write_text(json.dumps(rows))

        def audit_missing_record(site):
            rows = json.loads((site / 'share-metadata-audit.json').read_text())
            (site / 'share-metadata-audit.json').write_text(json.dumps(rows[:1]))

        def route_missing(site):
            (site / 'sw.js').unlink()

        def route_version(site):
            (site / 'version.json').write_text(json.dumps({'version': '1.5.0', 'apk': BASE + 'v1.5.0/AiCoN-1.5.0.apk'}))

        def home_stale(site):
            (site / 'index.html').write_text(
                '<html><body><div class="guide-grid"><article class="guide-card"><a href="posts/b.html">b</a></article></div>'
                '<p>View all 3 guides</p></body></html>')

        def home_count(site):
            (site / 'index.html').write_text(
                '<html><body><div class="guide-grid"><article class="guide-card"><a href="posts/a.html">a</a></article></div>'
                '<p>View all 9 guides</p></body></html>')

        def undated_page_stamped(site):
            # A page with no datePublished must take its git date, never today.
            page = site / 'posts' / 'd.html'
            page.write_text(page.read_text().replace(
                '</head>', '<script type="application/ld+json">{"datePublished": "%s"}</script></head>' % GIT_DAY))
            stamp = format_datetime(datetime.now(IST))
            text = (site / 'feed.xml').read_text()
            (site / 'feed.xml').write_text(re.sub(r'(<link>%sposts/d\.html</link><pubDate>)[^<]+' % BASE,
                                                  r'\g<1>' + stamp, text))

        def undated_page_in_feed(site):
            # A page with no date at all must be left out of the feed, not dated.
            (site / 'posts' / 'e.html').write_text(
                '<!doctype html><html><head><title>Guide e | AiCoN</title></head>'
                '<body><article><h1>Guide e</h1><p>Body.</p></article></body></html>')
            (site / 'sitemap.xml').write_text(sitemap(extra=[BASE + 'posts/d.html', BASE + 'posts/e.html']))
            text = (site / 'feed.xml').read_text().replace('</channel>',
                '<item><title>e</title><link>%sposts/e.html</link><pubDate>%s</pubDate>'
                '<description>d</description></item></channel>'
                % (BASE, format_datetime(datetime.now(IST))))
            (site / 'feed.xml').write_text(text)

        fault('an undated page stamped with the build date', 'build-date fallback', undated_page_stamped)
        fault('a page with no date at all placed in the feed', 'has no repository date', undated_page_in_feed)
        fault('feed items stamped with the build date', 'build-date fallback', feed_build_dates)
        fault('a template page served at posts/welcome.html', 'welcome.html is a template', welcome_page)
        fault('the newest post missing from the feed', 'missing from the feed', feed_hides_newest)
        fault('a sitemap loc with no file', 'has no file in the build', sitemap_dead_loc)
        fault('a live post dropped from the sitemap', 'live posts are not listed', sitemap_drops_post)
        fault('a broken llms.txt link', 'llms: ' + BASE + 'posts/gone.html', llms_broken)
        fault('an expired deadline in the panel data', 'already past', deadline_expired)
        fault('the two deadline files disagreeing', 'disagree', deadline_disagree)
        fault('a generic share description', 'generic description', audit_generic)
        fault('an article with no share-metadata record', 'no share-metadata record', audit_missing_record)
        fault('a copied app route missing', 'is in the repo but was not copied', route_missing)
        fault('version.json behind the build', 'but the build shipped 1.5.1', route_version)
        fault('a home page that does not show the newest guide', 'the home page does not link it', home_stale)

        failed = 0
        for name, expected, mutate in faults:
            trial = root / ('fault-' + re.sub(r'\W+', '-', name)[:40])
            shutil.copytree(good, trial)
            shutil.copytree(root / '.git', trial / '.git')
            mutate(trial)
            code, out = run(trial)
            if code == 0:
                print('MISS %s: the checker passed a build with this fault' % name)
                failed += 1
            elif expected not in out:
                print('MISS %s: failed, but not for the expected reason (%s)\n%s' % (name, expected, out))
                failed += 1
            else:
                print('ok   caught: ' + name)
        print('')
        print('test-verify-site: %d of %d faults caught' % (len(faults) - failed, len(faults)))
        return 0 if failed == 0 else 1
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
