#!/usr/bin/env python3
"""AiCoN style linter: flags AI-slop wording, punctuation and headings in a page.

    python3 scripts/style-lint.py write/style-rules.md
    python3 scripts/style-lint.py posts/*.html

It flags and explains; it never rewrites, because a rewrite can change a fact.
Rules come from docs in write/style-rules.md. Exit status is 1 when anything fails.
"""
import html
import re
import sys
from pathlib import Path

# Words and phrases that fail on their own. Plain replacement in the third column.
WORDS = {
    'delve': 'look at, read, check',
    'deep dive': 'look at, read',
    'boasts': 'has, offers',
    'bolster': 'support, add to',
    'crucial': 'important, or cut',
    'pivotal': 'cut',
    'underscore': 'show, or state the fact',
    'a testament to': 'proof of, or cut',
    'tapestry': 'cut',
    'leverage': 'use',
    'seamless': 'cut, or say what runs without a break',
    'holistic': 'complete, or cut',
    'foster': 'help, or name the action',
    'empower': 'help, let, allow',
    'elevate': 'cut, or name the action',
    'unleash': 'cut, or name the action',
    'supercharge': 'cut',
    'streamline': 'simplify, cut steps',
    'meticulous': 'careful',
    'intricate': 'the details',
    'vibrant': 'cut',
    'garner': 'get',
    'interplay': 'how X and Y affect each other',
    'cutting-edge': 'say the version or what it does',
    'state-of-the-art': 'say the version or what it does',
    'best-in-class': 'say what it does',
    'world-class': 'say what it does',
    'game-changer': 'say the measured effect',
    'revolutionary': 'say the measured effect',
    'groundbreaking': 'say what changed',
    'transformative': 'say what changed',
    'unparalleled': 'cut',
    'look no further': 'cut',
    'and much more': 'cut, or name the last item',
    'everything you need to know': 'cut, or say what the page answers',
    'in today\'s fast-paced': 'cut the clause',
    'ever-evolving': 'cut the clause',
    'when it comes to': 'for, with, in',
    'the world of': 'cut',
    'in the realm of': 'cut',
    'a wide range of': 'the number, or the list',
    'a wide variety of': 'the number, or the list',
    'it is important to note': 'cut, or write the note as a fact',
    'it is worth noting': 'cut, or write the note as a fact',
    'should not be confused with': 'is separate from',
    'serves as': 'is',
    'stands as': 'is',
    'acts as': 'is',
    'is designed to': 'does, will',
    'aims to': 'does, will, or "the project says it does"',
    'utilize': 'use',
    'prior to': 'before',
    'in order to': 'to',
    'due to the fact that': 'because',
    'in conclusion': 'cut',
    'in summary': 'cut',
    'to sum up': 'cut',
    'key takeaways': 'cut',
    'final thoughts': 'cut',
}

SHAPES = [
    ('not just X but Y', r'\bnot (just|only)\b[^.!?]{1,80}\bbut\b'),
    ('it is not X, it is Y', r"\b(isn'?t|is not) (just|merely)\b[^.!?]{1,80}\bit'?s\b"),
    ('trailing -ing judgement', r',\s+(highlighting|underscoring|emphasizing|showcasing|reflecting|demonstrating|signalling|signaling|cementing|solidifying)\b'),
    # A quantity or an authority attributed to nobody is the problem. "many users" alone is not:
    # "the note does not say how many users were affected" asserts the absence of a claim, so the
    # bare phrase must not fire. It fires only when the users are made to say something.
    ('vague authority', r'\b(experts say|experts believe|analysts say|studies show|studies suggest|research shows|research suggests|many users (?:say|believe|report|prefer|find|think|agree|expect)|users report|it is widely|widely (regarded|considered))\b'),
    ('stacked hedge', r'\b(could potentially|may potentially|might potentially|it is possible that|is likely to|are likely to)\b'),
    ('summary opener', r"\b(in this (article|guide|post),? we (will|'ll)|let us dive|let's dive in|by the end of this (article|guide|post) you)"),
    ('outline ending', r'\b(despite (these|its) [^.]{0,40},[^.]{0,80}(promise|potential|future|years ahead)|future prospects)\b'),
]

PUNCT = [
    ('em dash', '\u2014'),
    ('curly double quote', '\u201c'),
    ('curly double quote', '\u201d'),
    ('curly apostrophe', '\u2019'),
    ('curly single quote', '\u2018'),
    ('ellipsis character', '\u2026'),
]


def text_of(path):
    raw = path.read_text(encoding='utf-8', errors='replace')
    if path.suffix in ('.html', '.htm'):
        m = re.search(r'<article[^>]*>(.*?)</article>', raw, re.S)
        body = m.group(1) if m else raw
        body = re.sub(r'<(script|style)[^>]*>.*?</\1>', '', body, flags=re.S)
        body = re.sub(r'</(p|h1|h2|h3|h4|li|div|blockquote|tr)>', '\n', body)
        body = re.sub(r'<[^>]+>', ' ', body)
        return html.unescape(body), raw
    return raw, raw


def sentence_around(t, start, end, width=90):
    a = max(0, start - width)
    b = min(len(t), end + width)
    return ' '.join(t[a:b].split())


def lint(path):
    text, raw = text_of(path)
    low = text.lower()
    fails = []
    # A source's own words are quoted verbatim, so our style rules do not edit them.
    # A code span names a rule or a pattern, so it is a reference too, not prose.
    quoted = [(m.start(), m.end()) for m in re.finditer(r'"[^"\n]{1,400}"', text)]
    quoted += [(m.start(), m.end()) for m in re.finditer(r'`[^`\n]{1,300}`', text)]
    for word, fix in WORDS.items():
        for m in re.finditer(r'\b' + re.escape(word) + r'\w*', low):
            a = m.start()
            while a > 0 and not text[a - 1].isspace():
                a -= 1
            b = m.end()
            while b < len(text) and not text[b].isspace():
                b += 1
            token = text[a:b]
            around = text[max(0, m.start() - 12):m.end()]
            matched = text[m.start():m.end()]
            proper = bool(re.search(r'[A-Z][a-z]+\s+' + re.escape(matched), around)) or (
                len(matched.split()) > 1 and matched == matched.title())
            inside_capitalised = text[m.start()].isupper() and len(matched) > len(word)
            if any(qs <= m.start() < qe for qs, qe in quoted):
                # Inside quotation marks: the words belong to the source, not to us.
                continue
            if '@' in token or '/' in token or '@' in around or '/' in around or proper or inside_capitalised:
                # A company's programme name, its email address and its URL are not style.
                continue
            fails.append((word, 'word', fix, sentence_around(text, m.start(), m.end())))
    for name, pat in SHAPES:
        for m in re.finditer(pat, text, re.I):
            if any(qs <= m.start() < qe for qs, qe in quoted):
                # Same reasoning as the word list: a source's words, or a named pattern, are not ours to edit.
                continue
            fails.append((name, 'shape', 'rewrite as one plain statement', sentence_around(text, m.start(), m.end())))
    for name, ch in PUNCT:
        n = raw.count(ch)
        if n:
            i = raw.find(ch)
            fails.append((name, 'punct', 'use straight quotes and plain punctuation', sentence_around(raw, i, i + 1)))
    for h in re.findall(r'<h[23][^>]*>(.*?)</h[23]>', raw, re.S):
        h = html.unescape(re.sub(r'<[^>]+>', '', h)).strip()
        if re.match(r'^[^\w\s"\'(\[]', h):
            fails.append(('emoji or symbol in heading', 'heading', 'plain heading text', h))
    return fails


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    total = 0
    bad_files = 0
    for name in argv:
        p = Path(name)
        if not p.exists():
            print(f'{name}: not found')
            continue
        fails = lint(p)
        if not fails:
            continue
        bad_files += 1
        print(f'\n{name}: {len(fails)} finding(s)')
        seen = set()
        for rule, kind, fix, ctx in fails:
            key = (rule, ctx[:40])
            if key in seen:
                continue
            seen.add(key)
            total += 1
            print(f'  [{kind}] {rule} -> {fix}')
            print(f'      ...{ctx[:220]}...')
    print(f'\n{total} finding(s) in {bad_files} file(s).')
    return 1 if total else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
