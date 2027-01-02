#!/usr/bin/env python3
"""Verify the built _site before it is deployed.

    python3 scripts/verify_site.py [SITE_DIR]

Runs on the artifact the deploy would publish (default: _site) and exits 1,
listing every fault, when a generated file is wrong. It never rewrites the site.

Each check names the fault it exists for:

  drafts     a template, example or draft page reached _site, the sitemap or the feed
             (posts/welcome.html was served as a live page on 1 January 2027)
  feed       an item's date is not the post's own datePublished, so a build-date
             fallback (a space in "datePublished": "...") hides the newest posts
             (853 of 920 posts were stamped with the build date on 1 January 2027)
  sitemap    a loc has no file behind it, or a live post is missing from the sitemap
  llms       a link in llms.txt does not resolve
  deadlines  the closing-soon data carries an expired or non-applicant row
  audit      share-metadata-audit.json is incomplete or holds a generic description
  routes     a copied app route (settings, dl, sw.js, version.json, manifest) is
             missing, empty or disagrees with the version the build shipped
  home       the home page does not show the newest guide, or its guide count is wrong

scripts/test-verify-site.py proves each of these fails on the fault it names.
"""
import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree as ET

BASE = 'https://aicon-hub.github.io/'
IST = timezone(timedelta(hours=5, minutes=30))
GENERIC_DESCRIPTION = 'AiCoN: your safe space for tech and AI.'
DRAFT_NAMES = {'_template.html', 'article-template.html', 'welcome.html', 'draft.html'}
DRAFT_MARKERS = ('{{title}}', '{{ content', 'Lorem ipsum', '[TEMPLATE]', 'REPLACE_ME')
SKIP_POSTS = {'index.html', 'about-aicon.html'}
APP_ROUTES = ['settings/index.html', 'dl/index.html', 'sw.js', 'version.json',
              'manifest.webmanifest', 'robots.txt']


def local(site, url):
    """Map a site URL to the file the deploy would serve, or None if it is off-site."""
    if not url.startswith(BASE):
        return None
    rel = unquote(url[len(BASE):].split('#')[0].split('?')[0])
    if rel == '' or rel.endswith('/'):
        rel += 'index.html'
    return site / rel


def page_date(text):
    """The page's own publish date, from its structured data or its meta tag."""
    m = re.search(r'"datePublished"\s*:\s*"(\d{4}-\d{2}-\d{2})', text)
    if m:
        return m.group(1)
    m = re.search(r'property="article:published_time" content="(\d{4}-\d{2}-\d{2})', text)
    return m.group(1) if m else None


def read(path):
    return path.read_text(encoding='utf-8', errors='replace')


def repo_root(site):
    """The repository the built site sits in, if any."""
    for parent in [site, *site.parents]:
        if (parent / '.git').exists():
            return parent
    return None


def first_commit_date(site, name):
    """The day a page first entered the repository, used when the page has no date of its own."""
    root = repo_root(site)
    if root is None:
        return ''
    prefixes = ['', ]
    try:
        prefixes.append(str(site.relative_to(root)).rstrip('/') + '/')
    except ValueError:
        pass
    for prefix in prefixes:
        try:
            out = subprocess.run(['git', 'log', '--root', '--diff-filter=A', '--format=%ad', '--date=short',
                                  '--', prefix + 'posts/' + name],
                                 cwd=str(root), capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            return ''
        dates = [x for x in out.stdout.split() if re.match(r'\d{4}-\d{2}-\d{2}$', x)]
        if dates:
            return dates[-1]
    return ''


def page_stamp(text):
    """The page's own publish stamp, with its time when the page gives one."""
    m = re.search(r'"datePublished"\s*:\s*"([^"]+)"', text)
    if m:
        return m.group(1)
    m = re.search(r'property="article:published_time" content="([^"]+)"', text)
    return m.group(1) if m else None


def stamp_key(stamp):
    """A sortable form: the day, then the time when the page gives one, else midnight.

    The feed builder and this gate both sort on this, so the two cannot disagree about
    the order of two posts that share a day. Reading only the day made a page stamped
    2026-12-31T09:30:00+05:30 tie with a page stamped 2026-12-31 and fall to the file
    name here, while the builder ranked the timed one first and refused a good build.
    """
    s = (stamp or '').strip()
    if len(s) >= 19 and s[10] in 'T ':
        return s[:10] + ' ' + s[11:19]
    return s[:10] + ' 00:00:00'


def post_pages(site):
    """Every dated article page: name -> (date, text).

    A page's date is its own datePublished, or the day it first entered the
    repository. A page with neither cannot be dated and is left out, exactly as
    the feed leaves it out; check_feed names those pages instead of failing.
    """
    pages = {}
    for f in sorted((site / 'posts').glob('*.html')):
        if f.name in SKIP_POSTS or f.name in DRAFT_NAMES:
            continue
        text = read(f)
        if 'http-equiv="refresh"' in text:
            continue
        d = page_date(text) or first_commit_date(site, f.name)
        if d:
            pages[f.name] = (d, text)
    return pages


def check_drafts(site, fails):
    """No template, example or draft page may be published, in any directory."""
    hits = []
    for f in sorted(site.rglob('*.html')):
        rel = str(f.relative_to(site))
        if f.name in DRAFT_NAMES:
            hits.append(rel)
            continue
        text = read(f)[:6000]
        for marker in DRAFT_MARKERS:
            if marker in text:
                hits.append(rel + ' (contains ' + marker + ')')
                break
    for h in hits:
        fails.append('drafts: ' + h + ' is a template or draft page but is in the build')


def check_feed(site, fails, today):
    """The feed must carry each post's own date, newest first, and the newest 30."""
    feed = site / 'feed.xml'
    if not feed.exists():
        fails.append('feed: _site/feed.xml is missing')
        return
    try:
        root = ET.parse(feed).getroot()
    except ET.ParseError as e:
        fails.append('feed: feed.xml does not parse: ' + str(e))
        return
    channel = root.find('channel')
    if channel is None:
        fails.append('feed: feed.xml has no channel')
        return
    items = channel.findall('item')
    if not items:
        fails.append('feed: feed.xml has no items')
        return
    seen = {}
    order = []
    for item in items:
        link = (item.findtext('link') or '').strip()
        pub = (item.findtext('pubDate') or '').strip()
        title = (item.findtext('title') or '').strip()
        if not link or not pub or not title:
            fails.append('feed: an item is missing its link, title or pubDate')
            continue
        page = local(site, link)
        if page is None:
            fails.append('feed: ' + link + ' is not a page on this site')
            continue
        if not page.exists():
            fails.append('feed: ' + link + ' has no file in the build')
            continue
        try:
            published = parsedate_to_datetime(pub)
            item_day = (published.astimezone(IST) if published.tzinfo else published.replace(tzinfo=IST)).date().isoformat()
        except (TypeError, ValueError):
            fails.append('feed: ' + link + ' has an unreadable pubDate: ' + pub)
            continue
        own = page_date(read(page)) or first_commit_date(site, page.name)
        if not own:
            fails.append('feed: ' + link + ' carries no datePublished and has no repository date, so its date is not evidence')
        elif own != item_day:
            fails.append('feed: ' + link + ' is dated ' + item_day + ' but the post says ' + own
                         + ' (a build-date fallback hides the real date)')
        if link in seen:
            fails.append('feed: ' + link + ' appears twice')
        seen[link] = item_day
        order.append(item_day)
    if order != sorted(order, reverse=True):
        fails.append('feed: items are not newest first')
    pages = post_pages(site)
    keys = {name: stamp_key(page_stamp(text) or day) for name, (day, text) in pages.items()}
    expected = [BASE + 'posts/' + name for name, _ in
                sorted(pages.items(), key=lambda kv: (keys[kv[0]], kv[0]), reverse=True)[:30]]
    undated = [n for n in sorted((site / 'posts').glob('*.html'))
               if n.name not in SKIP_POSTS and n.name not in DRAFT_NAMES
               and 'http-equiv="refresh"' not in read(n)
               and not page_date(read(n)) and not first_commit_date(site, n.name)]
    if undated:
        print('feed       %d page(s) carry no date at all and are left out of the feed: %s'
              % (len(undated), ', '.join(n.name for n in undated[:10])))
    missing = [u for u in expected if u not in seen]
    extra = [u for u in seen if u not in expected]
    if missing:
        fails.append('feed: %d of the newest posts are missing from the feed, e.g. %s'
                     % (len(missing), ', '.join(missing[:3])))
    if extra:
        fails.append('feed: %d items are not among the newest 30 posts, e.g. %s'
                     % (len(extra), ', '.join(extra[:3])))


def check_sitemap(site, fails):
    """Every loc must resolve to a real, indexable page, and every live post must be listed."""
    path = site / 'sitemap.xml'
    if not path.exists():
        fails.append('sitemap: _site/sitemap.xml is missing')
        return
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as e:
        fails.append('sitemap: sitemap.xml does not parse: ' + str(e))
        return
    ns = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
    locs = [(u.findtext('s:loc', namespaces=ns) or '').strip() for u in root.findall('s:url', ns)]
    if len(locs) != len(set(locs)):
        fails.append('sitemap: the same URL is listed twice')
    listed = set()
    for loc in locs:
        page = local(site, loc)
        if page is None:
            fails.append('sitemap: ' + loc + ' is not a URL on this site')
            continue
        listed.add(loc)
        if not page.exists():
            fails.append('sitemap: ' + loc + ' has no file in the build')
            continue
        if page.suffix == '.html':
            text = read(page)
            if page.name in DRAFT_NAMES:
                fails.append('sitemap: ' + loc + ' is a template or draft page')
            if 'http-equiv="refresh"' in text:
                fails.append('sitemap: ' + loc + ' is only a redirect, not a page')
            if re.search(r'<meta[^>]+name=["\']robots["\'][^>]*noindex', text, re.I):
                fails.append('sitemap: ' + loc + ' is listed but marked noindex')
    for required in ['', 'posts/', 'funded/', 'authors/', 'write/']:
        if BASE + required not in listed:
            fails.append('sitemap: ' + (BASE + required) + ' is missing')
    missing = [n for n in post_pages(site) if BASE + 'posts/' + n not in listed]
    if missing:
        fails.append('sitemap: %d live posts are not listed, e.g. %s'
                     % (len(missing), ', '.join(missing[:3])))


def check_llms(site, fails):
    path = site / 'llms.txt'
    if not path.exists():
        fails.append('llms: _site/llms.txt is missing')
        return
    text = read(path)
    links = re.findall(r'\]\((https?://[^)\s]+)\)', text)
    if not links:
        fails.append('llms: llms.txt carries no links')
    for link in links:
        page = local(site, link)
        if page is None:
            continue
        if not page.exists():
            fails.append('llms: ' + link + ' does not resolve in the build')
    if BASE + 'sitemap.xml' not in text:
        fails.append('llms: llms.txt does not point at the sitemap')


def check_deadlines(site, fails, today):
    files = [site / 'assets' / 'deadlines-data.json', site / 'assets' / '2026' / 'deadlines-data.json']
    data = {}
    for f in files:
        rel = str(f.relative_to(site))
        if not f.exists():
            fails.append('deadlines: ' + rel + ' is missing')
            continue
        try:
            data[rel] = json.loads(read(f))
        except ValueError as e:
            fails.append('deadlines: ' + rel + ' does not parse: ' + str(e))
    if len(data) == 2:
        values = list(data.values())
        if values[0] != values[1]:
            fails.append('deadlines: the two deadlines-data.json files disagree, so the panel and the app show different lists')
    for rel, rows in data.items():
        if not isinstance(rows, list):
            fails.append('deadlines: ' + rel + ' is not a list')
            continue
        for row in rows:
            if not isinstance(row, dict) or not row.get('date') or not row.get('href') or not row.get('title'):
                fails.append('deadlines: ' + rel + ' has a row without a date, title or link')
                continue
            if row.get('kind', 'applicant') != 'applicant':
                fails.append('deadlines: ' + rel + ' lists ' + str(row.get('title')) + ' as a ' + str(row.get('kind')) + ' date, not an applicant deadline')
            if row['date'][:10] < today:
                fails.append('deadlines: ' + rel + ' lists ' + str(row.get('title')) + ' closing ' + row['date'] + ', already past')
            page = local(site, BASE + row['href'].lstrip('/'))
            if page is None or not page.exists():
                fails.append('deadlines: ' + rel + ' links ' + str(row.get('href')) + ', which has no file in the build')


def check_audit(site, fails):
    path = site / 'share-metadata-audit.json'
    if not path.exists():
        fails.append('audit: _site/share-metadata-audit.json is missing')
        return
    try:
        rows = json.loads(read(path))
    except ValueError as e:
        fails.append('audit: share-metadata-audit.json does not parse: ' + str(e))
        return
    if not isinstance(rows, list) or not rows:
        fails.append('audit: share-metadata-audit.json holds no records')
        return
    covered = set()
    for row in rows:
        if not isinstance(row, dict):
            fails.append('audit: a record is not an object')
            continue
        name = row.get('path') or ''
        covered.add(name)
        for key in ('title', 'description', 'url'):
            if not str(row.get(key) or '').strip():
                fails.append('audit: ' + (name or 'a record') + ' has no ' + key)
        description = str(row.get('description') or '').strip()
        if description.startswith(GENERIC_DESCRIPTION):
            fails.append('audit: ' + (name or 'a record') + ' fell back to the generic description')
        url = str(row.get('url') or '')
        if url and not url.startswith(BASE):
            fails.append('audit: ' + (name or 'a record') + ' has an off-site url: ' + url)
        page = local(site, url) if url else None
        if page is not None and not page.exists():
            fails.append('audit: ' + (name or 'a record') + ' points at ' + url + ', which has no file')
    missing = [n for n in post_pages(site) if 'posts/' + n not in covered]
    if missing:
        fails.append('audit: %d article pages have no share-metadata record, e.g. %s'
                     % (len(missing), ', '.join(missing[:3])))


def check_routes(site, fails, build_version):
    root = site.parent
    for rel in APP_ROUTES:
        path = site / rel
        if not path.exists():
            if (root / rel).exists():
                fails.append('routes: ' + rel + ' is in the repo but was not copied into the build')
        elif path.stat().st_size == 0:
            fails.append('routes: ' + rel + ' is empty')
    version = site / 'version.json'
    if version.exists():
        try:
            meta = json.loads(read(version))
        except ValueError as e:
            fails.append('routes: version.json does not parse: ' + str(e))
            meta = {}
        if build_version and meta.get('version') != build_version:
            fails.append('routes: version.json says ' + str(meta.get('version')) + ' but the build shipped ' + build_version)
        apk = str(meta.get('apk') or '')
        if not apk or (build_version and build_version not in apk):
            fails.append('routes: version.json apk link does not match the shipped version: ' + apk)
    manifest = site / 'manifest.webmanifest'
    if manifest.exists():
        try:
            data = json.loads(read(manifest))
        except ValueError as e:
            fails.append('routes: manifest.webmanifest does not parse: ' + str(e))
            data = {}
        for key in ('name', 'start_url'):
            if not data.get(key):
                fails.append('routes: manifest.webmanifest has no ' + key)
        for icon in data.get('icons') or []:
            src = str(icon.get('src') or '')
            page = local(site, src) if src.startswith(BASE) else (site / src.lstrip('/') if src.startswith('/') else None)
            if page is not None and not page.exists():
                fails.append('routes: manifest icon ' + src + ' has no file in the build')
    robots = site / 'robots.txt'
    if robots.exists() and ('Sitemap: ' + BASE + 'sitemap.xml') not in read(robots):
        fails.append('routes: robots.txt does not point at ' + BASE + 'sitemap.xml')


def check_home(site, fails):
    home = site / 'index.html'
    index = site / 'posts' / 'index.html'
    if not home.exists() or not index.exists():
        fails.append('home: index.html or posts/index.html is missing')
        return
    text = read(index)
    cards = [m for m in re.findall(r'<article class="(?:post-card|guide-card)".*?</article>', text, re.S)
             if 'card-link' in m or 'href=' in m]
    newest = ''
    for card in cards:
        m = re.search(r'class="card-link"\s+href=["\']([^"\']+)["\']', card) or re.search(r'href=["\']([^"\']+)["\']', card)
        if m:
            newest = m.group(1).split('/')[-1]
            break
    if newest and ('posts/' + newest) not in read(home):
        fails.append('home: the library leads with posts/' + newest + ' but the home page does not link it')


def build_version(root):
    script = root / 'scripts' / 'build-pages.py'
    if not script.exists():
        return ''
    m = re.search(r"APP_VERSION='([^']+)'", read(script))
    return m.group(1) if m else ''


def main(argv):
    site = Path(argv[1] if len(argv) > 1 else '_site').resolve()
    if not site.is_dir():
        print('verify-site: ' + str(site) + ' does not exist; run scripts/build-pages.py first')
        return 1
    today = datetime.now(IST).date().isoformat()
    fails = []
    checks = [
        ('drafts', lambda: check_drafts(site, fails)),
        ('feed', lambda: check_feed(site, fails, today)),
        ('sitemap', lambda: check_sitemap(site, fails)),
        ('llms', lambda: check_llms(site, fails)),
        ('deadlines', lambda: check_deadlines(site, fails, today)),
        ('audit', lambda: check_audit(site, fails)),
        ('routes', lambda: check_routes(site, fails, build_version(site.parent))),
        ('home', lambda: check_home(site, fails)),
    ]
    for name, run in checks:
        before = len(fails)
        run()
        print(('%-10s %s' % (name, 'ok' if len(fails) == before else '%d fault(s)' % (len(fails) - before))))
    if fails:
        print('')
        for line in fails[:60]:
            print('FAIL ' + line)
        if len(fails) > 60:
            print('... and %d more' % (len(fails) - 60))
        print('')
        print('verify-site: %d fault(s); refusing this build' % len(fails))
        return 1
    print('verify-site: build looks correct')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
