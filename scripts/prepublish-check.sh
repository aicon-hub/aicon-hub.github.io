#!/bin/sh
# Pre-publish pass for an AiCoN package page. Run before anything is copied into the repo.
# Usage: prepublish-check.sh <page.html> <pkgfolder>
P="$1"; PKG="$2"
fail=0
chip=$(grep -c 'class="chip"' "$P")
meta=$(grep -c 'class="meta"' "$P")
h1=$(grep -c '<h1' "$P")
[ "$chip" -eq 1 ] || { echo "FAIL chip: found $chip"; fail=1; }
[ "$meta" -eq 1 ] || { echo "FAIL byline: found $meta"; fail=1; }
[ "$h1" -eq 1 ] || { echo "FAIL h1: found $h1"; fail=1; }
# Every asset folder the page points at must exist inside this package, or be a shared
# site folder. Only relative src and href values count: an absolute URL on another host
# is somebody else's path, and a vendor URL such as .../assets/pdfs/booklet.pdf is not a
# folder of ours. Reading those as local folders failed a correct package once.
for f in $(python3 - "$P" <<'PY'
import re, sys
html = open(sys.argv[1], encoding='utf-8', errors='ignore').read()
vals = re.findall(r'(?:src|href)\s*=\s*["\']([^"\']+)["\']', html, re.I)
folders = set()
for v in vals:
    v = v.strip()
    if re.match(r'^(?:[a-z][a-z0-9+.-]*:)?//', v, re.I):   # absolute URL, another host
        continue
    m = re.match(r'^(?:\.\./|\./|/)*assets/([a-z0-9]+)/', v)
    if m:
        folders.add(m.group(1))
print(' '.join(sorted(folders)))
PY
); do
  case "$f" in
    2026|og|la|evidence) ;;                 # shared site folders, allowed
    *) [ -d "$PKG/assets/$f" ] || { echo "FAIL foreign asset folder: $f (not in $PKG/assets)"; fail=1; } ;;
  esac
done
# Posters are part of the publish, not a nice-to-have: the Telegram slot cannot post
# without them. The package carries them at its root as <name>-1080x1080.png and
# <name>-1080x1920.png, and they belong in the repo at assets/<code>/poster-1080.png and
# poster-1920.png. Compare against the repo copy, never against the zip alone: a hash
# checked on the package passes while the repo file is missing, which is how the 10:00
# BitLocker slot went out without posters on 2 January 2027.
# Find the repo root: the nearest ancestor of the page or of the working directory that
# holds scripts/build-pages.py. If there is none, the repo copy of the posters cannot be
# checked at all, and saying so is better than passing a package that was never compared.
ROOT=
d=$(cd "$(dirname "$P")" 2>/dev/null && pwd)
while [ -n "$d" ] && [ "$d" != "/" ]; do
  [ -f "$d/scripts/build-pages.py" ] && { ROOT="$d"; break; }
  d=$(dirname "$d")
done
if [ -z "$ROOT" ]; then
  d=$(pwd)
  while [ -n "$d" ] && [ "$d" != "/" ]; do
    [ -f "$d/scripts/build-pages.py" ] && { ROOT="$d"; break; }
    d=$(dirname "$d")
  done
fi
code=$(python3 - "$P" "$PKG" <<'CODE'
import os, re, sys
html = open(sys.argv[1], encoding='utf-8', errors='ignore').read()
vals = re.findall(r'(?:src|href)\s*=\s*["\']([^"\']+)["\']', html, re.I)
for v in vals:
    v = v.strip()
    if re.match(r'^(?:[a-z][a-z0-9+.-]*:)?//', v, re.I):   # absolute URL, another host
        continue
    m = re.match(r'^(?:\.\./|\./|/)*assets/([a-z0-9]+)/', v)
    if m and os.path.isdir(os.path.join(sys.argv[2], 'assets', m.group(1))):
        print(m.group(1))
        break
CODE
)
sq=$(ls "$PKG"/*1080x1080*.png 2>/dev/null | head -1)
tl=$(ls "$PKG"/*1080x1920*.png 2>/dev/null | head -1)
if [ -z "$ROOT" ]; then
  echo "FAIL posters: no repo root found, so the repo copy cannot be checked; run this from the repo with the page in place"; fail=1
elif [ -z "$code" ]; then
  echo "FAIL posters: no package asset folder found to hold them"; fail=1
elif [ -z "$sq" ] || [ -z "$tl" ]; then
  echo "FAIL posters: package has no root 1080x1080 and 1080x1920 poster pair"; fail=1
else
  [ -f "$ROOT/assets/$code/poster-1080.png" ] || { echo "FAIL poster-1080: missing at assets/$code/poster-1080.png"; fail=1; }
  [ -f "$ROOT/assets/$code/poster-1920.png" ] || { echo "FAIL poster-1920: missing at assets/$code/poster-1920.png"; fail=1; }
  [ -f "$ROOT/assets/$code/poster-1080.png" ] && { cmp -s "$sq" "$ROOT/assets/$code/poster-1080.png" || { echo "FAIL poster-1080: repo copy differs from the package square poster"; fail=1; }; }
  [ -f "$ROOT/assets/$code/poster-1920.png" ] && { cmp -s "$tl" "$ROOT/assets/$code/poster-1920.png" || { echo "FAIL poster-1920: repo copy differs from the package tall poster"; fail=1; }; }
fi
# a byline must carry the checked wording
grep -q 'Sources checked' "$P" || { echo "FAIL byline has no Sources checked wording"; fail=1; }
[ "$fail" -eq 0 ] && echo "prepublish ok"
exit $fail
