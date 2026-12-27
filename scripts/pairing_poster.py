#!/usr/bin/env python3
"""Give the Telegram pairing step a poster path nothing has fetched yet.

    python3 scripts/pairing_poster.py --assets assets/rc [--slug <post-slug>]

Copies channel-square-1080.png to poster-square-1080.png in the same folder and
prints the URL to post. A 200 from curl does not clear a poster for Telegram:
its fetcher can land on an edge node that still holds a pinned 404 for that
path, so the pairing step needs a filename that has never been requested. A new
filename is a new cache key. Retrying the same URL does not help, and neither
does a query string, which GitHub Pages ignores when it keys its cache.

Run it before staging, so both files go into the same commit. The copy is a
byte copy. If the target already exists with different bytes, the script stops
instead of overwriting it.
"""
import argparse
import struct
import sys
from pathlib import Path

SITE = 'https://aicon-hub.github.io'
SOURCE = 'channel-square-1080.png'
TARGET = 'poster-square-1080.png'


def png_size(path):
    head = Path(path).read_bytes()[:24]
    if len(head) < 24 or head[:8] != b'\x89PNG\r\n\x1a\n':
        return None
    return struct.unpack('>II', head[16:24])


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument('--assets', required=True, help='asset folder for the post, e.g. assets/rc')
    ap.add_argument('--slug', help='post slug, only used in the printed lines')
    args = ap.parse_args(argv)

    folder = Path(args.assets)
    source = folder / SOURCE
    target = folder / TARGET
    if not source.exists():
        print('missing %s: copy the square poster into %s first' % (SOURCE, folder))
        return 2
    if png_size(source) != (1080, 1080):
        print('%s is not a 1080x1080 PNG (got %s)' % (source, png_size(source)))
        return 2

    data = source.read_bytes()
    if target.exists():
        if target.read_bytes() == data:
            state = 'already a byte copy'
        else:
            print('%s exists with different bytes; not overwriting it' % target)
            return 2
    else:
        target.write_bytes(data)
        state = 'copied'

    for path in (source, target):
        if path.is_absolute():
            print('%s' % path)
        else:
            print('%s: %s/%s' % (path, SITE, path.as_posix()))
    print('pairing poster: %s (%s)' % (target.as_posix(), state))
    print('post the %s URL above, not %s' % (TARGET, SOURCE))
    if args.slug:
        print('post: %s/posts/%s.html' % (SITE, args.slug))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
