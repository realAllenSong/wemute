#!/bin/sh
# After an update: does the new Wemute open? If not, put the previous one back.
#
#   rollback-watch.sh BUNDLE PREVIOUS OLD_VERSION WEMUTE_PID STATE_DIR
#
# Started by wemute.rollback (from a copy in STATE_DIR) as soon as an update is ready, in
# its own session so it outlives Wemute. It waits for Wemute to quit (Restart to Update,
# quitting, logging out), then for Sparkle to put the new version in place, then starts
# it with --startup-check (offscreen, updates off, empty data folders): directly, and if
# that fails twice, through LaunchServices the way Sparkle opens it. Only when every try
# fails does it swap the previous copy back, write the version to skipped-versions (the
# updater passes it over until a newer one comes) and reopen Wemute if it was restarting
# (STATE_DIR/relaunch).
set -u

bundle=$1
previous=$2
old=$3
wemute=$4
state=$5
install_wait=${WEMUTE_ROLLBACK_INSTALL_WAIT:-900}
check_wait=${WEMUTE_ROLLBACK_CHECK_WAIT:-180}
poll=${WEMUTE_ROLLBACK_POLL:-5}

log() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*"; }
version_of() { /usr/libexec/PlistBuddy -c "Print :CFBundleShortVersionString" "$1/Contents/Info.plist" 2>/dev/null; }

log "watching $bundle ($old, Wemute $wemute)"

# 1. Wait for Wemute to quit, then for Sparkle to put the new version in place.
while kill -0 "$wemute" 2>/dev/null; do
    sleep "$poll"
done
waited=0
while :; do
    now=$(version_of "$bundle")
    if [ -n "$now" ] && [ "$now" != "$old" ]; then
        break
    fi
    if [ "$waited" -ge "$install_wait" ]; then
        log "still $old ${install_wait}s after Wemute quit: no update was installed"
        rm -rf "$previous" "$state/relaunch"
        exit 0
    fi
    sleep 2
    waited=$((waited + 2))
done
sleep 3 # the installer finishes (attributes, the relaunch)
log "$old -> $now installed"

# 2. Does it open? It writes RESULT once its window has loaded.
finish() { # pid scratch: wait for the program, at most check_wait seconds
    waited=0
    while kill -0 "$1" 2>/dev/null; do
        if [ "$waited" -ge "$check_wait" ]; then
            kill -9 "$1" 2>/dev/null
            echo "no answer after ${check_wait}s" >>"$2/out.log"
            break
        fi
        sleep 1
        waited=$((waited + 1))
    done
    wait "$1" 2>/dev/null
}
opens() { # direct | launchservices
    scratch=$(mktemp -d "${TMPDIR:-/tmp}/wemute-startup-check.XXXXXX") || return 1
    if [ "$1" = direct ]; then
        # A clean environment: nothing of the old Wemute's.
        env -i HOME="$HOME" USER="${USER:-}" PATH=/usr/bin:/bin:/usr/sbin:/sbin TMPDIR="${TMPDIR:-/tmp}" \
            WEMUTE_DATA_DIR="$scratch/data" WEMUTE_CACHE_DIR="$scratch/cache" \
            WEMUTE_STARTUP_CHECK_RESULT="$scratch/result" \
            "$bundle/Contents/MacOS/Wemute" --startup-check >"$scratch/out.log" 2>&1 &
    else
        open -n -g -j -W --stdout "$scratch/out.log" --stderr "$scratch/out.log" \
            --env WEMUTE_DATA_DIR="$scratch/data" --env WEMUTE_CACHE_DIR="$scratch/cache" \
            --env WEMUTE_STARTUP_CHECK_RESULT="$scratch/result" \
            "$bundle" --args --startup-check >>"$scratch/out.log" 2>&1 &
    fi
    finish $! "$scratch"
    if [ -s "$scratch/result" ]; then
        rm -rf "$scratch"
        log "$now opens ($1)"
        return 0
    fi
    log "start check failed ($1):"
    grep -v "QString::arg" "$scratch/out.log" | tail -3 | cut -c1-300
    rm -rf "$scratch"
    return 1
}
launchservices=${WEMUTE_ROLLBACK_LAUNCHSERVICES:-1} # 0 only in Wemute's own tests
if opens direct || opens direct ||
    { [ "$launchservices" = 1 ] && { opens launchservices || opens launchservices; }; }; then
    rm -rf "$previous" "$state/relaunch"
    log "the copy of $old is no longer needed"
    exit 0
fi

# 3. Put the previous version back, if the copy is intact and properly signed.
if [ ! -d "$previous" ] || ! codesign --verify --deep --strict "$previous" 2>/dev/null; then
    log "$now does not open, and the copy of $old is missing or damaged: left as it is"
    rm -f "$state/relaunch"
    exit 1
fi
log "$now does not open: putting $old back"

# Sparkle may have reopened the new version: stop exactly that program.
for pid in $(pgrep -x Wemute); do
    case "$(ps -o command= -p "$pid")" in
    "$bundle/Contents/MacOS/Wemute"*) kill "$pid" 2>/dev/null ;;
    esac
done
sleep 1

failed="$bundle.failed-$now"
rm -rf "$failed"
if ! mv "$bundle" "$failed"; then
    log "could not move $bundle aside"
    exit 1
fi
if ! mv "$previous" "$bundle"; then
    mv "$failed" "$bundle"
    log "could not put $old back"
    exit 1
fi
rm -rf "$failed"
printf '%s\n' "$now" >>"$state/skipped-versions"
log "back on $old; $now is skipped until a newer version comes"
if [ -e "$state/relaunch" ]; then
    rm -f "$state/relaunch"
    open "$bundle"
fi
exit 0
