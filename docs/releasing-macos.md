# Releasing Wemute for macOS

Wemute's release scripts build an Apple Silicon application, audit embedded
code and licenses, sign every Mach-O item inside-out, enable Hardened Runtime,
notarize both the app and its DMG, staple tickets, and produce SHA-256 files.

## One-time Apple setup

1. Join the Apple Developer Program and install a **Developer ID Application**
   certificate in the login keychain.
2. Confirm the identity with `security find-identity -p codesigning -v`.
3. Store notarization credentials in Keychain; never put the password in this
   repository:

   ```sh
   xcrun notarytool store-credentials "wemute-notary" \
     --apple-id "you@example.com" \
     --team-id "YOUR_TEAM_ID" \
     --password "APP_SPECIFIC_PASSWORD"
   ```

4. Generate a Sparkle EdDSA update key. Keep the private key in Keychain and
   back it up securely; the printed public key is used at build time:

   ```sh
   scripts/build-sparkle-macos.sh
   build/runtime/sparkle/bin/generate_keys --account wemute
   ```

## Local package test

This creates an ad-hoc signed DMG without contacting Apple:

```sh
scripts/package-macos.sh --local
```

## Public release

```sh
export WEMUTE_SIGN_IDENTITY="Developer ID Application: Your Name (TEAMID)"
export WEMUTE_NOTARY_PROFILE="wemute-notary"
export WEMUTE_SPARKLE_PUBLIC_KEY="PUBLIC_KEY_PRINTED_BY_GENERATE_KEYS"
scripts/package-macos.sh
```

Outputs are written to `dist/releases`. A public release must not bypass
`scripts/audit-macos-bundle.sh`; it rejects Homebrew-linked code, GPL/nonfree
FFmpeg configurations, x265, missing notices, invalid signatures, and missing
notarization tickets.

The release should still be installed and exercised from the DMG in a fresh
macOS account with no Homebrew, Python, or model cache before publishing.

Double-clicking Wemute on the disk image installs it: `src/wemute/relocate.py` hands over to a
small native window (`packaging/mover/Mover.swift`) before the rest of the app loads. It copies the
app into Applications, checks the signature, opens it and ejects the image.
To try it without touching the installed copy, set `WEMUTE_INSTALL_INTO=<folder>` and start
`Contents/MacOS/Wemute` on the mounted image. `Mover --render <folder>` draws every state.

The installer window is laid out by `packaging/dmg_settings.py` (dmgbuild, run through
`uv tool run`). After editing `packaging/dmg-background.html`, run
`scripts/render-dmg-background.sh`. Do not turn on `hide_extensions`: it writes Finder
info onto the app and `codesign --verify --strict` then fails.

`appcast.xml` is emitted beside the release archives and is itself backed by
EdDSA-signed update archives. Upload it as a GitHub Release asset so the stable
feed URL remains constant. Name the release tag `v<version>` so the generated
archive URLs resolve. Also upload `Wemute.dmg`, the same DMG under a fixed name: the
website's **Download for Mac** button links to
`releases/latest/download/Wemute.dmg`, which downloads it directly. Sparkle retains the latest three versions in its
feed; rollback is performed as a fix-forward release of the last known-good
source with a higher build number, because secure clients correctly reject
downgrades.

Mirrors. A Worker copies each release's `Wemute.dmg` and zip to R2
(`https://dl.entropinia.com/wemute/latest.json`). `.github/workflows/modelscope.yml`
(`tools/mirror_modelscope.py`) copies them to the ModelScope repo
`oulasong/Wemute-Releases` when a release is published, and again every hour until it
has. It needs the `MODELSCOPE_TOKEN` secret. From the release's `appcast.xml` it also
writes `appcast.xml` (downloads on ModelScope) and `appcast-r2.xml` (downloads on R2)
there. Only the enclosure URLs change, so every item keeps its EdDSA signature.
The website's download button uses ModelScope then R2 in mainland China, R2 elsewhere,
and GitHub when a mirror does not answer. In the app, Macs in a mainland China time
zone (or with `WEMUTE_REGION=cn`; `WEMUTE_REGION=global` turns it off) read those two
feeds before the Info.plist feed (`src/wemute/update_feeds.py`). Sparkle still checks
every download against `SUPublicEDKey`. Other Macs read only the Info.plist feed.

Homebrew. After publishing, set `version` and `sha256` (of the release zip) in
`packaging/homebrew/wemute.rb` and copy it to `Casks/` in `realAllenSong/homebrew-tap`.

How updates reach people (`src/wemute/updater.py`, the way ASMO does it). A quiet check
8 seconds after launch and every 4 hours; Sparkle downloads and checks the update in the
background (`SUAutomaticallyUpdate`, `SUEnableAutomaticChecks` and
`SUScheduledCheckInterval` are set by `scripts/build-macos.sh`). When it is ready, the
`updater:willInstallUpdateOnQuit:immediateInstallationBlock:` delegate shows
「重启以更新 / Restart to Update」 in the title bar instead of Sparkle's alert. Clicked, it
installs and reopens; not clicked, it installs when Wemute quits. It waits while files
are converting or a model is installing. Settings ▸ General ▸ Check now still shows
Sparkle's own window.

Rollback (`src/wemute/rollback.py`). When an update is ready Wemute clones itself into
its data folder (`rollback/`, an APFS clone). Just before Sparkle installs,
`assets/rollback-watch.sh` starts in its own session; once the new version is in place it
starts it with `--startup-check` (offscreen, updates off, empty data folders). If that
fails twice it puts the copy back, reopens Wemute if it was restarting, and writes the
version to `rollback/skipped-versions`, which the updater then passes over until a newer
version comes. Its log is `rollback/watch.log`. Keep `--startup-check` in every version.
A bad release is still yanked (pre-release or delete the assets, point the mirrors back)
and fixed forward.

What's new. Every release gets a short `### Highlights` part in `CHANGELOG.md` and
`### 亮点` in `CHANGELOG.zh.md`: two to four lines a person would care about, in plain
words. `scripts/whats-new.py` turns them into `src/wemute/assets/whats_new.json`
(`scripts/build-macos.sh` runs it, and a test fails when it falls behind). After an
update the app shows them once, in its language, when nothing is converting
(`src/wemute/whats_new.py`); a new install shows nothing.

To test an update end to end, build and sign a version, copy it with a higher
`CFBundleShortVersionString`/`CFBundleVersion`, re-sign the copy, zip it, run
`generate_appcast` on that folder with `--download-url-prefix http://127.0.0.1:PORT/`,
serve the folder on 127.0.0.1, and start the older app with
`WEMUTE_UPDATE_FEED=http://127.0.0.1:PORT/appcast.xml` (only https or loopback
URLs are accepted; EdDSA checks still apply). `--qa-restart-when-ready` does what a
click on Restart to Update does.

For an emergency rollback, rebuild the last known-good source with a higher
`WEMUTE_BUILD_NUMBER` (for example `2026081901`) while keeping the user-facing
version intentional. Sparkle then treats it as a forward, signed recovery
instead of accepting an attacker-friendly downgrade.
