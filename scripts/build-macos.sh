#!/bin/zsh
set -euo pipefail

SCRIPT_DIR="${0:A:h}"
PROJECT_DIR="${SCRIPT_DIR:h}"
cd "$PROJECT_DIR"

uv sync --dev
"$PROJECT_DIR/scripts/build-macos-icon.sh"
if [[ "${WEMUTE_SKIP_BUNDLED_FFMPEG:-0}" != "1" ]]; then
  "$PROJECT_DIR/scripts/build-ffmpeg-macos.sh"
fi
if [[ "${WEMUTE_SKIP_SPARKLE:-0}" != "1" ]]; then
  "$PROJECT_DIR/scripts/build-sparkle-macos.sh"
fi
uv run python scripts/whats-new.py
APP_VERSION="$(uv run python -c 'from wemute import __version__; print(__version__)')"
APP_BUILD_NUMBER="${WEMUTE_BUILD_NUMBER:-$APP_VERSION}"
uv run pyinstaller \
  --noconfirm \
  --clean \
  --windowed \
  --name Wemute \
  --icon build/WemuteApp.icns \
  --osx-bundle-identifier com.wemute.app \
  --paths src \
  --additional-hooks-dir scripts/pyinstaller-hooks \
  --runtime-hook packaging/mover/runtime_hook.py \
  --exclude-module PySide6.QtWebEngineCore \
  --exclude-module PySide6.QtWebEngineQuick \
  --exclude-module PySide6.QtWebEngineWidgets \
  --add-data "src/wemute/qml:wemute/qml" \
  --add-data "src/wemute/assets:wemute/assets" \
  src/wemute/__main__.py

/usr/libexec/PlistBuddy -c "Add :LSMinimumSystemVersion string 14.0" dist/Wemute.app/Contents/Info.plist 2>/dev/null || \
  /usr/libexec/PlistBuddy -c "Set :LSMinimumSystemVersion 14.0" dist/Wemute.app/Contents/Info.plist
/usr/libexec/PlistBuddy -c "Add :NSHighResolutionCapable bool true" dist/Wemute.app/Contents/Info.plist 2>/dev/null || true
/usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString $APP_VERSION" dist/Wemute.app/Contents/Info.plist
/usr/libexec/PlistBuddy -c "Add :CFBundleVersion string $APP_BUILD_NUMBER" dist/Wemute.app/Contents/Info.plist 2>/dev/null || \
  /usr/libexec/PlistBuddy -c "Set :CFBundleVersion $APP_BUILD_NUMBER" dist/Wemute.app/Contents/Info.plist
/usr/libexec/PlistBuddy -c "Add :CFBundleDisplayName string Wemute" dist/Wemute.app/Contents/Info.plist 2>/dev/null || \
  /usr/libexec/PlistBuddy -c "Set :CFBundleDisplayName Wemute" dist/Wemute.app/Contents/Info.plist
/usr/libexec/PlistBuddy -c "Add :LSApplicationCategoryType string public.app-category.utilities" dist/Wemute.app/Contents/Info.plist 2>/dev/null || \
  /usr/libexec/PlistBuddy -c "Set :LSApplicationCategoryType public.app-category.utilities" dist/Wemute.app/Contents/Info.plist
/usr/libexec/PlistBuddy -c "Add :NSHumanReadableCopyright string 'Copyright © 2026 Zhiyuan Song. Free software under the GNU AGPL-3.0.'" dist/Wemute.app/Contents/Info.plist 2>/dev/null || \
  /usr/libexec/PlistBuddy -c "Set :NSHumanReadableCopyright 'Copyright © 2026 Zhiyuan Song. Free software under the GNU AGPL-3.0.'" dist/Wemute.app/Contents/Info.plist

SPARKLE_PUBLIC_KEY="${WEMUTE_SPARKLE_PUBLIC_KEY:-}"
SPARKLE_FEED_URL="${WEMUTE_SPARKLE_FEED_URL:-https://github.com/realAllenSong/wemute/releases/latest/download/appcast.xml}"
if [[ -n "$SPARKLE_PUBLIC_KEY" ]]; then
  /usr/libexec/PlistBuddy -c "Add :SUPublicEDKey string $SPARKLE_PUBLIC_KEY" dist/Wemute.app/Contents/Info.plist
  /usr/libexec/PlistBuddy -c "Add :SUFeedURL string $SPARKLE_FEED_URL" dist/Wemute.app/Contents/Info.plist
  /usr/libexec/PlistBuddy -c "Add :SUAllowsAutomaticUpdates bool true" dist/Wemute.app/Contents/Info.plist
  /usr/libexec/PlistBuddy -c "Add :SUSendsSystemProfile bool false" dist/Wemute.app/Contents/Info.plist
  # Updates as ASMO does them (src/wemute/updater.py): checked quietly, downloaded in the
  # background, installed on 「重启以更新」 or quit. No permission prompt, no alert.
  /usr/libexec/PlistBuddy -c "Add :SUEnableAutomaticChecks bool true" dist/Wemute.app/Contents/Info.plist
  /usr/libexec/PlistBuddy -c "Add :SUAutomaticallyUpdate bool true" dist/Wemute.app/Contents/Info.plist
  /usr/libexec/PlistBuddy -c "Add :SUScheduledCheckInterval integer 14400" dist/Wemute.app/Contents/Info.plist
fi

RUNTIME_DIR="$PROJECT_DIR/build/runtime/macos-arm64"
if [[ -d "$RUNTIME_DIR" ]]; then
  mkdir -p dist/Wemute.app/Contents/Resources/wemute/runtime
  ditto "$RUNTIME_DIR" dist/Wemute.app/Contents/Resources/wemute/runtime
fi
SPARKLE_RUNTIME="$PROJECT_DIR/build/runtime/sparkle"
if [[ -d "$SPARKLE_RUNTIME/Sparkle.framework" ]]; then
  ditto "$SPARKLE_RUNTIME/Sparkle.framework" dist/Wemute.app/Contents/Frameworks/Sparkle.framework
  mkdir -p dist/Wemute.app/Contents/Resources/wemute/sparkle
  cp "$SPARKLE_RUNTIME/LICENSE.txt" "$SPARKLE_RUNTIME/BUILD_INFO.txt" dist/Wemute.app/Contents/Resources/wemute/sparkle/
fi
# The window that moves Wemute out of the disk image (src/wemute/relocate.py).
xcrun swiftc -O -parse-as-library -target arm64-apple-macos14.0 \
  packaging/mover/Mover.swift -o dist/Wemute.app/Contents/MacOS/Mover
strip -x dist/Wemute.app/Contents/MacOS/Mover
codesign --force --deep --sign - dist/Wemute.app
# PyInstaller and codesign rewrite Mach-O load commands/signatures after wheel
# installation, so mlx-audio-io's original RECORD digest is intentionally no
# longer correct. Seal the signed binary's digest, then re-sign only the outer
# bundle so runtime tamper verification and the app resource seal both agree.
uv run python "$PROJECT_DIR/scripts/refresh-mlx-audio-record.py" dist/Wemute.app
codesign --force --sign - dist/Wemute.app

echo "Built $PROJECT_DIR/dist/Wemute.app"
