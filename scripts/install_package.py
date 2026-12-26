#!/usr/bin/env python3
"""Copy a publish package into the site without deleting anything.

    python3 scripts/install_package.py --post PKG/foo.html --slug my-slug \
        --assets PKG/assets/pg:assets/pg

Writes posts/<slug>.html, copies every file from each asset folder over the
destination (same-named files are overwritten, nothing else is touched), and
prints the exact paths to stage. Stage those paths, never `git add -A <dir>`:
a blanket add turns any file another agent added meanwhile into a deletion.
"""
import argparse
import shutil
from pathlib import Path


def copy_tree(src, dst):
    copied = []
    dst.mkdir(parents=True, exist_ok=True)
    for item in sorted(src.rglob('*')):
        if item.is_dir():
            continue
        target = dst / item.relative_to(src)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item, target)
        copied.append(str(target))
    return copied


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--post', required=True)
    ap.add_argument('--slug', required=True)
    ap.add_argument('--assets', action='append', default=[], help='SRC:DST, repeatable')
    args = ap.parse_args()
    staged = []
    post_dst = Path('posts') / f'{args.slug}.html'
    shutil.copy2(args.post, post_dst)
    staged.append(str(post_dst))
    for pair in args.assets:
        src, dst = pair.split(':', 1)
        staged += copy_tree(Path(src), Path(dst))
    print('stage exactly these paths:')
    for p in staged:
        print(p)


if __name__ == '__main__':
    main()
