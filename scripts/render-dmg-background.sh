#!/bin/zsh
# Renders packaging/dmg-background.html to the installer window's background (needs Chrome).
set -euo pipefail
cd "${0:A:h:h}"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
chrome="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
for scale in 1 2; do
  "$chrome" --headless --user-data-dir="$work/profile" --hide-scrollbars --window-size=660,420 \
    --force-device-scale-factor=$scale --screenshot="$work/$scale.png" "file://$PWD/packaging/dmg-background.html" 2>/dev/null
done
sips -s dpiWidth 144 -s dpiHeight 144 "$work/2.png" >/dev/null
tiffutil -cathidpicheck "$work/1.png" "$work/2.png" -out packaging/dmg-background.tiff
