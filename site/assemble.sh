#!/bin/sh
# Assemble the published site in $1: the rendered pages from docs/ plus the released files in pdf/.
# Run from the repository root. Used by .github/workflows/pages.yml and for local previews.
# pdf/ holds only files whose release time has passed: site/release.py is the only thing that
# writes to it.
set -e
out="${1:?usage: site/assemble.sh <output-dir>}"
rm -rf "$out"
mkdir -p "$out/pdf"
cp -R docs/. "$out/"
find pdf -type f ! -name .gitkeep -exec cp {} "$out/pdf/" \;
echo "assembled $(find "$out/pdf" -type f | wc -l | tr -d ' ') released files in $out"
