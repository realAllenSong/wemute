#!/bin/sh
# Run after `npm run build`: copies _headers and _redirects into dist/client,
# with a UTF-8 charset rule for every .txt file (Cloudflare omits the charset).
set -eu
cd "$(dirname "$0")/.."
out=dist/client
[ -f "$out/index.html" ] || { echo "run npm run build first"; exit 1; }
cp cloudflare/_headers cloudflare/_redirects "$out/"
(cd "$out" && find . -type f -name '*.txt' | sed 's|^\.||' | sort) | while read -r f; do
  printf '\n%s\n  Content-Type: text/plain; charset=utf-8\n' "$f" >> "$out/_headers"
done
