#!/bin/zsh
set -euo pipefail

SCRIPT_DIR="${0:A:h}"
PROJECT_DIR="${SCRIPT_DIR:h}"
APP_PATH="${PROJECT_DIR}/dist/Wemute.app"
LOCAL_ONLY=0
SKIP_BUILD=0
DMG_ONLY=0

for argument in "$@"; do
  case "$argument" in
    --local) LOCAL_ONLY=1 ;;
    --skip-build) SKIP_BUILD=1 ;;
    # The app in dist/ is signed and notarized already: only the disk image and the feed are left.
    --dmg-only) SKIP_BUILD=1; DMG_ONLY=1 ;;
    *)
      echo "Usage: $0 [--local] [--skip-build] [--dmg-only]" >&2
      exit 2
      ;;
  esac
done

if [[ "$LOCAL_ONLY" != "1" ]]; then
  for required_variable in WEMUTE_SIGN_IDENTITY WEMUTE_NOTARY_PROFILE WEMUTE_SPARKLE_PUBLIC_KEY; do
    if [[ -z "${(P)required_variable:-}" ]]; then
      echo "Set $required_variable before creating a public release." >&2
      exit 1
    fi
  done
fi

if [[ "$SKIP_BUILD" != "1" ]]; then
  "$PROJECT_DIR/scripts/build-macos.sh"
fi
"$PROJECT_DIR/scripts/audit-macos-bundle.sh" "$APP_PATH" local

VERSION="$(/usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' "$APP_PATH/Contents/Info.plist")"
BUILD_NUMBER="$(/usr/libexec/PlistBuddy -c 'Print :CFBundleVersion' "$APP_PATH/Contents/Info.plist")"
RELEASE_STEM="Wemute-${VERSION}"
if [[ "$BUILD_NUMBER" != "$VERSION" ]]; then
  RELEASE_STEM="${RELEASE_STEM}-${BUILD_NUMBER}"
fi
RELEASE_DIR="${PROJECT_DIR}/dist/releases"
mkdir -p "$RELEASE_DIR"
# A build that stops half way must not leave the last release under the fixed name.
rm -f "$RELEASE_DIR/Wemute.dmg"

create_dmg() {
  local suffix="$1"
  local dmg_path="${RELEASE_DIR}/${RELEASE_STEM}-macos-arm64${suffix}.dmg"
  local work; work="$(mktemp -d)"
  # Laid out under a one-time volume name and renamed at the end: once Wemute has run from
  # /Volumes/Wemute, macOS (App Management) refuses to write an app to that path again.
  local once="Wemute-$(openssl rand -hex 4)"
  # dmgbuild lays the window out itself, without opening Finder.
  uv tool run --from "dmgbuild==1.6.5" dmgbuild -s "$PROJECT_DIR/packaging/dmg_settings.py" \
    -D app="$APP_PATH" -D root="$PROJECT_DIR" \
    -D icon="$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIconFile' "$APP_PATH/Contents/Info.plist")" \
    "$once" "$work/draft.dmg" >&2
  hdiutil attach -quiet -nobrowse -noautoopen -readwrite "$work/draft.dmg" >&2
  local device; device="$(diskutil info -plist "/Volumes/$once" | plutil -extract DeviceIdentifier raw -)"
  diskutil rename "$device" Wemute >&2
  hdiutil detach "$device" >&2
  rm -f "$dmg_path"
  hdiutil convert "$work/draft.dmg" -quiet -format ULFO -o "$dmg_path" >&2  # LZFSE: opens faster
  # dmgbuild ignores a failed copy, and Apple notarizes an empty image without a word. The image
  # must hold the very app that was built, with its seal intact.
  mkdir "$work/mount"
  hdiutil attach -quiet -nobrowse -noautoopen -readonly -mountpoint "$work/mount" "$dmg_path" >&2
  local good=1
  diff -rq --no-dereference "$APP_PATH" "$work/mount/Wemute.app" >&2 || good=0
  codesign --verify --deep --strict "$work/mount/Wemute.app" >&2 || good=0
  hdiutil detach "$work/mount" >&2
  rm -rf "$work"
  if [[ "$good" != "1" ]]; then
    rm -f "$dmg_path"
    echo "The app on the disk image is not the app that was built." >&2
    exit 1
  fi
  print -r -- "$dmg_path"
}

if [[ "$LOCAL_ONLY" == "1" ]]; then
  local_dmg="$(create_dmg '-local')"
  hdiutil verify "$local_dmg"
  (cd "$(dirname "$local_dmg")" && shasum -a 256 "$(basename "$local_dmg")") > "${local_dmg}.sha256"
  echo "Created local test DMG: $local_dmg"
  exit 0
fi

APP_ZIP="${RELEASE_DIR}/${RELEASE_STEM}-macos-arm64.zip"
if [[ "$DMG_ONLY" != "1" ]]; then
"$PROJECT_DIR/scripts/sign-macos.sh" "$APP_PATH"

# First notarize and staple the app itself, then place that stapled app inside
# the final disk image. This keeps offline Gatekeeper verification reliable.
ditto -c -k --sequesterRsrc --keepParent "$APP_PATH" "$APP_ZIP"
xcrun notarytool submit "$APP_ZIP" --keychain-profile "$WEMUTE_NOTARY_PROFILE" --wait
xcrun stapler staple "$APP_PATH"
xcrun stapler validate "$APP_PATH"
ditto -c -k --sequesterRsrc --keepParent "$APP_PATH" "$APP_ZIP"
fi
"$PROJECT_DIR/scripts/audit-macos-bundle.sh" "$APP_PATH" notarized

DMG_PATH="$(create_dmg '')"
codesign --force --timestamp --sign "$WEMUTE_SIGN_IDENTITY" "$DMG_PATH"
xcrun notarytool submit "$DMG_PATH" --keychain-profile "$WEMUTE_NOTARY_PROFILE" --wait
xcrun stapler staple "$DMG_PATH"
xcrun stapler validate "$DMG_PATH"
spctl --assess --type open --context context:primary-signature --verbose=2 "$DMG_PATH"
hdiutil verify "$DMG_PATH"
# Bare file names: the checksum file is published, and full paths would show this Mac's folders.
(cd "$RELEASE_DIR" && shasum -a 256 "$(basename "$APP_ZIP")" "$(basename "$DMG_PATH")") \
  > "${RELEASE_DIR}/${RELEASE_STEM}-macos-arm64.sha256"
# The website links to releases/latest/download/Wemute.dmg, so every release
# carries the same DMG under this fixed name too.
ditto "$DMG_PATH" "${RELEASE_DIR}/Wemute.dmg"

APPCAST_DIR="${PROJECT_DIR}/build/appcast-${VERSION}"
rm -rf "$APPCAST_DIR"
mkdir -p "$APPCAST_DIR"
ditto "$APP_ZIP" "$APPCAST_DIR/$(basename "$APP_ZIP")"
if [[ -f "$RELEASE_DIR/appcast.xml" ]]; then
  ditto "$RELEASE_DIR/appcast.xml" "$APPCAST_DIR/appcast.xml"
else
  curl --fail --location --silent --show-error \
    "${WEMUTE_SPARKLE_FEED_URL:-https://github.com/realAllenSong/wemute/releases/latest/download/appcast.xml}" \
    --output "$APPCAST_DIR/appcast.xml" || true
fi
"$PROJECT_DIR/build/runtime/sparkle/bin/generate_appcast" \
  --account "${WEMUTE_SPARKLE_KEY_ACCOUNT:-wemute}" \
  --download-url-prefix "https://github.com/realAllenSong/wemute/releases/download/v${VERSION}/" \
  --link "https://github.com/realAllenSong/wemute" \
  --maximum-versions 3 \
  -o "$APPCAST_DIR/appcast.xml" \
  "$APPCAST_DIR"
ditto "$APPCAST_DIR/appcast.xml" "$RELEASE_DIR/appcast.xml"

echo "Created notarized release: $DMG_PATH"
