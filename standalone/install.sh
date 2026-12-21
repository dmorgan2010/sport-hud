#!/bin/sh
# Run from the extracted kit on the matching, parked NBT. No automatic reboot.
set -eu
volume=/fs/sda0
base=$volume/opt/hmi/ID5/data/ro
live=$base/Plugins/SportHUD
archive=$base/SportHUD-backups
prefs=/var/opt/hmi/data/rw/sport-hud.conf
legacy=/var/opt/sport-hud.conf
files='libSportHUD.so sport-hud SportHUD.manifest SportHUD.xml SportHUD_ALL_Texts.zip SportHUD_ALL_Images.zip'
case "$0" in */*) kit=${0%/*};; *) kit=.;; esac
src=$kit/SportHUD
fail() { echo "Sport HUD: $*" >&2; exit 1; }
absent() { test ! -e "$1" && test ! -L "$1"; }
regular() { test -f "$1" && test ! -L "$1" && test -s "$1"; }
readonly_volume() { df -g "$volume" | grep rdonly >/dev/null; }
check_plugin() {
    test -d "$1" && test ! -L "$1" || fail "No regular plugin directory at $1."
    for f in $files; do regular "$1/$f" || fail "Missing or invalid $1/$f"; done
    grep '<name>SportHUD</name>' "$1/SportHUD.manifest" >/dev/null || fail "Unknown plugin at $1."
    # Existing installations may still use the earlier connector. Reject
    # unrelated manifests, including changes to the library or resource paths.
    actual=$(sed 's|<id>210</id>|<id>221</id>|' "$1/SportHUD.manifest")
    expected=$(cat "$kit/SportHUD/SportHUD.manifest")
    test "$actual" = "$expected" || fail "Unrecognized Sport HUD manifest at $1."
    for entry in "$1"/* "$1"/.[!.]* "$1"/..?*; do
        absent "$entry" && continue
        case " $files " in *" ${entry##*/} "*) ;; *) fail "Unexpected file: $entry";; esac
    done
}
check_ids() {
    connector=$(sed -n 's|.*<id>\([0-9][0-9]*\)</id>.*|\1|p' "$src/SportHUD.manifest")
    focus=$(sed -n 's|.*entryButtonFocusID="\([0-9][0-9]*\)".*|\1|p' "$src/SportHUD.xml")
    case "$connector" in 210|221) ;; *) fail "Unknown connector.";; esac
    case "$focus" in 32756|32759) ;; *) fail "Unknown menu entry.";; esac
    for folder in "$base/Plugins"/* "$base/PluginsCoded"/*; do
        test -d "$folder" || continue
        test "$folder" != "$live" || continue
        for manifest in "$folder"/*.manifest; do
            test -f "$manifest" || continue
            # NBT provides sed but lacks tr. Join lines before stripping
            # whitespace so a connector ID on its own line is still detected.
            text=$(sed -e ':join' -e '$!{' -e 'N' -e 'b join' -e '}' \
                -e 's/[[:space:]]//g' "$manifest") || fail "Cannot inspect $manifest."
            case "$text" in *"<id>$connector</id>"*) fail "Connector $connector is in use by $folder.";; esac
        done
        for xml in "$folder"/*.xml; do
            test -f "$xml" || continue
            if grep -E "entryButtonFocusID[[:space:]]*=[[:space:]]*[\"']$focus[\"']" "$xml" >/dev/null; then
                fail "Menu entry $focus is in use by $folder."
            else
                test "$?" = 1 || fail "Cannot inspect $xml."
            fi
        done
    done
}
idle() {
    processes=$(pidin ar) || fail 'Cannot read process list.'
    if echo "$processes" | grep -E '(^|[[:space:]/])([^[:space:]/]*-hud|kombi-player)([[:space:]]|$)' >/dev/null; then
        fail 'A HUD or cluster renderer is running. Leave the old HUD closed and disconnect AA.'
    fi
    for marker in /tmp/idriver-kombi-demo.lock /dev/shmem/nbt-aad-kombi-video.active /dev/shmem/nbt-aad-kombi-nav.shown; do
        absent "$marker" || fail "Shared display is busy ($marker). Leave the lock intact."
    done
    absent "$prefs.new" && absent "$legacy.new" || fail 'A settings write is pending.'
}
action=${1:-}
case "$action" in
    preflight|install|upgrade|remove) test "$#" = 1 || fail 'Unexpected arguments.';;
    rollback)
        test "$#" = 2 || fail 'Specify the backup ID.'
        case "$2" in ''|*[!0-9-]*|-*) fail 'Invalid backup ID.';; esac
        previous=$archive/$2
        test -d "$previous" && test ! -L "$previous" || fail 'Backup not found.'
        src=$previous/SportHUD;;
    *) echo 'Usage: sh install.sh preflight|install|upgrade|remove|rollback BACKUP_ID'; exit 2;;
esac

test "$(uname -s)" = QNX && test "$(uname -n)" = hu-omap || fail 'Expected QNX hu-omap.'
identity=$(pidin -p $$ users | sed -n '2p')
set -- $identity
test "$#" -ge 5 && test "$1" = "$$" && test "$3" = 0 && test "$5" = 0 || fail 'Expected root on OMAP.'
test -d "$base" && test ! -L "$base" && test ! -L "$archive" || fail 'Unexpected HMI path.'
absent "$base/Plugins" || { test -d "$base/Plugins" && test ! -L "$base/Plugins"; } || fail 'Unexpected plugin path.'
readonly_volume || fail 'Expected read-only /fs/sda0.'
test -d /var/opt/hmi/data/rw || fail 'HMI settings directory unavailable.'
for path in "$prefs" "$legacy"; do
    absent "$path" || regular "$path" || fail "Check settings at $path."
done
if absent "$live"; then
    echo 'Sport HUD is absent.'
    case "$action" in preflight|install|rollback) ;; *) fail 'Expected the prior installation.';; esac
    installed=0
else
    check_plugin "$live"
    installed=1
    test "$action" != install || fail 'Sport HUD already installed. Use upgrade.'
    echo 'Current Sport HUD files:'
    for f in $files; do wc -c "$live/$f"; done
fi
# Removal must remain available after an HMI software update.
if test "$action" != remove; then
    regular "$kit/hud-check" && test -x "$kit/hud-check" || fail 'Missing executable hud-check.'
    "$kit/hud-check" || fail 'Library check failed. No changes made.'
    check_plugin "$src"
    check_ids
fi
if test "$action" = preflight; then
    for path in "$prefs" "$legacy"; do
        if regular "$path"; then echo "Found $path"; fi
    done
    df -k "$volume" /var/opt
    idle
    echo 'Sport HUD preflight passed. No changes made.'
    exit 0
fi
if test "$action" = rollback; then
    regular "$previous/saved.conf" || regular "$previous/no-settings" || fail 'Missing settings snapshot.'
fi
idle

# Keep the old directory intact until the replacement is checked on the same
# filesystem. Never overwrite the library currently mapped by HmiMain3D.
id=$(date +%Y%m%d-%H%M%S)-$$
snapshot=$archive/$id
staged=$snapshot/new
saved=$snapshot/SportHUD
tmpconf=$prefs.$id
absent "$snapshot" && absent "$tmpconf" || fail 'Staging path occupied.'
echo "Sport HUD transaction $id at $snapshot"
switching=0
settings_changed=0
finish() {
    rc=$?
    trap - 0
    trap '' 1 2 15
    set +e
    if test "$rc" != 0 && test "$switching" = 1; then
        echo "Swap failed. Recovering from $snapshot" >&2
        if test -d "$saved" || test "$installed" = 0; then
            if test -d "$live"; then mv "$live" "$snapshot/rejected"; fi
            if test "$installed" = 1; then
                absent "$live" && mv "$saved" "$live" || echo "Check $saved before restart!" >&2
            fi
        fi
        if test "$settings_changed" = 1; then
            if regular "$snapshot/saved.conf"; then
                cp -p "$snapshot/saved.conf" "$tmpconf" && mv "$tmpconf" "$prefs" || echo 'Check settings before restart!' >&2
            elif test -f "$prefs"; then
                mv "$prefs" "$prefs.rejected-$id" || echo 'Check settings before restart!' >&2
            fi
        fi
    fi
    if ! mount -ur "$volume" || ! readonly_volume; then
        echo 'Read-only remount unconfirmed. Check /fs/sda0 before restarting.' >&2
        rc=1
    fi
    exit "$rc"
}
trap finish 0
trap 'exit 1' 1 2 15
mount -uw "$volume"
if absent "$base/Plugins"; then mkdir "$base/Plugins"; chmod 755 "$base/Plugins"; fi
mkdir -p "$archive"
mkdir "$snapshot"
chmod 700 "$snapshot"
if test "$action" != remove; then
    mkdir "$staged"
    chmod 755 "$staged"
    for f in $files; do
        cp "$src/$f" "$staged/$f"
        diff -q "$src/$f" "$staged/$f"
        chmod 644 "$staged/$f"
    done
    chmod 755 "$staged/sport-hud" "$staged/libSportHUD.so"
fi
if regular "$prefs"; then
    cp -p "$prefs" "$snapshot/saved.conf"
    diff -q "$prefs" "$snapshot/saved.conf"
else
    echo absent > "$snapshot/no-settings"
fi
if regular "$legacy"; then
    cp -p "$legacy" "$snapshot/legacy.conf"
    diff -q "$legacy" "$snapshot/legacy.conf"
fi
idle
switching=1
if test "$installed" = 1; then mv "$live" "$saved"; fi
if test "$action" != remove; then
    absent "$live" || fail 'Plugin target still occupied.'
    mv "$staged" "$live"
    for f in $files; do diff -q "$src/$f" "$live/$f"; done
    test -x "$live/sport-hud" && test -x "$live/libSportHUD.so" || fail 'Invalid executable modes.'
fi
# The new reader accepts the original two-number format. Never overwrite a
# current preference file during upgrade. Legacy files remain in place.
restore_from=
case "$action" in
    upgrade|install)
        if absent "$prefs" && regular "$legacy"; then restore_from=$legacy; fi;;
    rollback)
        if regular "$previous/saved.conf"; then
            restore_from=$previous/saved.conf
        elif regular "$prefs"; then
            settings_changed=1
            mv "$prefs" "$prefs.before-$id"
        fi;;
esac
if test -n "$restore_from"; then
    cp -p "$restore_from" "$tmpconf"
    diff -q "$restore_from" "$tmpconf"
    settings_changed=1
    mv "$tmpconf" "$prefs"
    diff -q "$restore_from" "$prefs"
fi
if test "$installed" = 1; then echo "Recovery ID: $id"; fi
echo 'Restart iDrive only after a successful exit. No restart requested.'
