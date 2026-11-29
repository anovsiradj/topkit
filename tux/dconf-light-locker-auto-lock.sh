#!/bin/sh
#
# dconf-light-locker-auto-lock.sh
# Turn the automatic screen lock of light-locker on and off on Debian 13
# (trixie) / XFCE 4.20 / X11 - the one the XFCE Settings Manager cannot reach.
#
# ---------------------------------------------------------------------------
# VISION
# ---------------------------------------------------------------------------
# One script to decide *if* and *how long* it takes before the screen locks
# itself. `disable` = never locks while you are away; `enable 10` = locks
# again after 10 minutes of idle. Manual locking always stays available.
#
# ---------------------------------------------------------------------------
# MISSION (what this script really does)
# ---------------------------------------------------------------------------
# The real screen locker on this box is `light-locker`, and no GUI ships with
# it on Debian XFCE:
#   * xfce4-screensaver is NOT installed, so there is no "Screensaver" panel
#   * light-locker reads its settings from dconf (/apps/light-locker/*),
#     while the Power Manager GUI writes to xfce / xfconf instead
# That is why disabling everything in "Settings Manager" did not work: the
# auto-lock lives in three dconf keys that nothing else exposes.
#
# The three keys this script manages (user level, no sudo, idempotent):
#
#   /apps/light-locker/lock-after-screensaver   seconds of X11 screensaver
#                                              idle before the lock fires
#   /apps/light-locker/lock-on-suspend          lock when the system resumes
#                                              from suspend
#   /apps/light-locker/lock-on-lid              lock when the lid is closed
#
# What it looked like a "logout": light-locker does not draw a lock window over
# your desktop, it switches to another VT and hands you the LightDM greeter,
# so you only saw the login screen. The session and every app stay alive.
#
# ---------------------------------------------------------------------------
# usage
# ---------------------------------------------------------------------------
#   ./tux/dconf-light-locker-auto-lock.sh enable [minutes]   turn auto-lock on
#   ./tux/dconf-light-locker-auto-lock.sh disable           turn auto-lock off
#   ./tux/dconf-light-locker-auto-lock.sh --help
#
#   enable [minutes]  -> lock-after-screensaver = minutes * 60 seconds
#                        (default 10 minutes when the number is omitted),
#                        lock-on-suspend = true, lock-on-lid = true
#   disable           -> lock-after-screensaver = 0,
#                        lock-on-suspend = false, lock-on-lid = false
#
# both forms ask for confirmation and always show the BEFORE/AFTER values.
#   -y, --yes         skip the confirmation prompt
#
# notes:
#   * no sudo and no daemon restart: light-locker picks the new dconf values
#     up immediately (verified by hand on the HP EliteBook 845 G8)
#   * manual locking still works:  light-locker-command -l

set -u

DEFAULT_MINUTES=30

# dconf needs a session bus; fall back to this user's bus if not exported
if [ -z "${DBUS_SESSION_BUS_ADDRESS:-}" ]; then
    DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$(id -u)/bus"
    export DBUS_SESSION_BUS_ADDRESS
fi

KEY_LAS="/apps/light-locker/lock-after-screensaver"
KEY_SUS="/apps/light-locker/lock-on-suspend"
KEY_LID="/apps/light-locker/lock-on-lid"

usage() {
    cat <<EOF
Usage: $(basename "$0") <enable|disable> [minutes] [-y]

  (no argument)    show this help and change nothing
  enable [minutes]  turn the auto-lock back on after <minutes> of idle
                    (default $DEFAULT_MINUTES minutes when omitted)
                    -> lock-after-screensaver = minutes * 60 seconds
                       lock-on-suspend = true, lock-on-lid = true
  disable           turn the auto-lock off
                    -> lock-after-screensaver = 0,
                       lock-on-suspend = false, lock-on-lid = false
  -y, --yes         skip the confirmation prompt
  -h, --help        show this help

Example: $(basename "$0") enable 15 -y
EOF
}

mode=""
minutes=""
assume_yes=0

# no arguments at all: just show the usage and leave the settings untouched
if [ $# -eq 0 ]; then
    usage
    exit 0
fi

while [ $# -gt 0 ]; do
    case "$1" in
        enable|disable)
            if [ -n "$mode" ]; then
                echo "error: only one of enable / disable may be given" >&2
                usage; exit 1
            fi
            mode="$1"
            ;;
        -y|--yes) assume_yes=1 ;;
        -h|--help) usage; exit 0 ;;
        -*) echo "error: unknown option: $1" >&2; usage; exit 1 ;;
        *)
            if [ -n "$minutes" ]; then
                echo "error: unexpected argument: $1" >&2
                usage; exit 1
            fi
            minutes="$1"
            ;;
    esac
    shift
done

if [ -z "$mode" ]; then
    echo "error: you must choose enable or disable" >&2
    usage
    exit 1
fi

# resolve the values that will be written
if [ "$mode" = "enable" ]; then
    [ -n "$minutes" ] || minutes=$DEFAULT_MINUTES
    case "$minutes" in
        *[!0-9]*|'')
            echo "error: minutes must be a whole number, got: $minutes" >&2
            exit 1 ;;
    esac
    if [ "$minutes" -lt 1 ]; then
        echo "error: minutes must be 1 or more (use 'disable' to turn the auto-lock off)" >&2
        exit 1
    fi
    VAL_LAS="uint32 $((minutes * 60))"
    VAL_SUS="true"
    VAL_LID="true"
else
    if [ -n "$minutes" ]; then
        echo "error: minutes are not used with disable" >&2
        usage; exit 1
    fi
    VAL_LAS="uint32 0"
    VAL_SUS="false"
    VAL_LID="false"
fi

# read the current value of a dconf key, or "(unset)" when nothing is written
current_value() {
    v=$(dconf read "$1" 2>/dev/null)
    if [ -n "$v" ]; then echo "$v"; else echo "(unset)"; fi
}

# snapshot BEFORE anything is written so the comparison is always honest
b_las=$(current_value "$KEY_LAS")
b_sus=$(current_value "$KEY_SUS")
b_lid=$(current_value "$KEY_LID")

echo "dconf / light-locker auto-lock: $mode"
echo
echo "BEFORE:"
printf '  %-44s %-14s\n' "$KEY_LAS" "$b_las"
printf '  %-44s %-14s\n' "$KEY_SUS" "$b_sus"
printf '  %-44s %-14s\n' "$KEY_LID" "$b_lid"
echo
echo "AFTER (what will be applied):"
printf '  %-44s %-14s\n' "$KEY_LAS" "$VAL_LAS"
printf '  %-44s %-14s\n' "$KEY_SUS" "$VAL_SUS"
printf '  %-44s %-14s\n' "$KEY_LID" "$VAL_LID"
echo

if [ "$assume_yes" -eq 0 ]; then
    printf 'Apply these changes? [y/N] '
    read ans || ans=""
    case "$ans" in
        y|Y|yes|YES) ;;
        *) echo "aborted - nothing changed"; exit 0 ;;
    esac
fi

dconf write "$KEY_LAS" "$VAL_LAS"
dconf write "$KEY_SUS" "$VAL_SUS"
dconf write "$KEY_LID" "$VAL_LID"

# re-read AFTER the write so the table shows the real state, not our intent
a_las=$(current_value "$KEY_LAS")
a_sus=$(current_value "$KEY_SUS")
a_lid=$(current_value "$KEY_LID")

echo
echo "BEFORE -> AFTER:"
printf '  %-44s %-14s -> %s\n' "$KEY_LAS" "$b_las" "$a_las"
printf '  %-44s %-14s -> %s\n' "$KEY_SUS" "$b_sus" "$a_sus"
printf '  %-44s %-14s -> %s\n' "$KEY_LID" "$b_lid" "$a_lid"
echo
echo "effective light-locker settings now:"
dconf dump /apps/light-locker/ | sed 's/^/  /'
echo
echo "manual lock still available:  light-locker-command -l"