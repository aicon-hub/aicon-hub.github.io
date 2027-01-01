import re, sys, html
from pathlib import Path

ROOT = Path('/downloads/aicon-cp')
TEMPLATE = ROOT/'assets/og/aadhaar-biometric-lock-unlock.svg'
CAT = {'apps':'APPS','ai':'AI TOOLS','ai-dev':'AI DEV','safety':'DIGITAL SAFETY','scholarships':'SCHOLARSHIPS',
       'government':'GOVERNMENT','learning':'LEARNING','events':'EVENTS','offers':'OFFERS','pc-tools':'PC TOOLS',
       'linux':'LINUX','github':'GITHUB','local-llm':'LOCAL LLM','education':'EDUCATION','other':'MORE'}


def title_of(page):
    s = page.read_text(encoding='utf-8')
    m = re.search(r'<h1[^>]*>(.*?)</h1>', s, re.S)
    return ' '.join(html.unescape(re.sub('<[^>]+>', ' ', m.group(1))).split())


def chip_of(page):
    s = page.read_text(encoding='utf-8')
    m = re.search(r'class="chip">([^<]*)<', s)
    return ' '.join(html.unescape(m.group(1)).split()) if m else ''


def category_of(slug):
    """Read the category from the page's own library card in posts/index.html.

    The library uses two card shapes: <article class="post-card"> and
    <div class="guide-card">. Find the card that links to this page, then read
    data-categories from that same element's opening tag. Falling back to the
    page's own chip keeps the label true if the card is missing.
    """
    s = (ROOT/'posts/index.html').read_text(encoding='utf-8')
    i = s.find('/posts/' + slug + '.html')
    if i > 0:
        start = max(s.rfind('<article', 0, i), s.rfind('<div class="guide-card"', 0, i))
        if start >= 0:
            tag = s[start:s.find('>', start) + 1]
            m = re.search(r'data-categories="([^"]*)"', tag)
            if m and m.group(1).strip():
                first = m.group(1).split()[0]
                return CAT.get(first, first.upper())
    return chip_of(ROOT/'posts'/(slug + '.html')) or 'GUIDE'


def wrap(title, size, width=1040):
    per = max(10, int(width / (size * 0.53)))
    words = title.split()
    lines, cur = [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if len(t) <= per:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def build(slug):
    page = ROOT/'posts'/(slug + '.html')
    title = title_of(page)
    cat = category_of(slug)
    best = None
    for size in (66, 60, 54, 48):
        lines = wrap(title, size)
        if len(lines) > 3:
            continue
        if len(lines) > 1 and len(lines[-1].split()) == 1:
            # avoid a single word stranded on the last line; keep looking
            if best is None:
                best = (size, lines)
            continue
        best = (size, lines)
        break
    size, lines = best
    tpl = TEMPLATE.read_text(encoding='utf-8')
    head = tpl.split('<rect width="1200" height="630"')[0]
    shapes = '<rect width="1200" height="630"' + tpl.split('<rect width="1200" height="630"', 1)[1].split('<text')[0]
    y0 = {1: 330, 2: 300, 3: 258}.get(len(lines), 258)
    step = int(size * 1.16)
    parts = [head, shapes,
             '<text x="80" y="100" font-size="34">AiCoN</text>',
             '<text x="80" y="180" font-size="23" letter-spacing="3">%s</text>' % html.escape(cat)]
    for i, line in enumerate(lines):
        parts.append('<text x="80" y="%d" font-size="%d">%s</text>' % (y0 + i * step, size, html.escape(line)))
    ry = y0 + (len(lines) - 1) * step + 70
    parts.append('<path d="M80 %dH510" stroke="#90cea1" stroke-width="3"/>' % ry)
    parts.append('<text x="80" y="%d" font-size="24">aicon-hub.github.io</text>' % (ry + 70))
    parts.append('</svg>\n')
    svg = ''.join(parts)
    out_svg = ROOT/'assets/og'/(slug + '.svg')
    out_svg.write_text(svg, encoding='utf-8')
    import cairosvg
    png = Path('/downloads/og-' + slug + '.png')
    cairosvg.svg2png(url=str(out_svg), write_to=str(png), output_width=1200, output_height=630)
    print('%-64s cat=%-14s size=%d lines=%d %d bytes' % (slug[:64], cat, size, len(lines), png.stat().st_size))


if __name__ == '__main__':
    for slug in sys.argv[1:]:
        build(slug)
