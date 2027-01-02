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
# a byline must carry the checked wording
grep -q 'Sources checked' "$P" || { echo "FAIL byline has no Sources checked wording"; fail=1; }
[ "$fail" -eq 0 ] && echo "prepublish ok"
exit $fail
