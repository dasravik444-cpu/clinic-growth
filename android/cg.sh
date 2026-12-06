#!/usr/bin/env bash
# The  cg  command in Termux (made by android/setup.sh). Type  cg  alone for this list.
#
#   cg on / cg off        start the robot (it then works by itself, every day) / stop it
#   cg restart            stop it and start it again in one step (after an update; it is never left off)
#   cg status             is it running, the mailboxes' warm-up, leads, e-mails, replies
#   cg log [LINES]        the end of today's log
#   cg settings           open your settings (settings.txt)
#   cg getkey             copy your Google key file (.json) from the Download folder
#   cg check              test the settings, the Sheet, every mailbox and our own e-mails
#   cg preview [KIND]     show the e-mails a clinic would get (dental, skin, eye, doctor ...)
#   cg test A@x B@y       spam test: the next first e-mail from every mailbox, only to your own addresses
#   cg emails --dry-run   prepare the e-mails into the Sheet's "Email Preview" tab, send nothing
#   cg emails --max 2 --copy-to you@x.com     two real e-mails now, with a copy to you
#   cg report             e-mails per day, bounces, replies and who is waiting for your answer
#   cg resume             end a sending pause now
#   cg outlook-login N    sign an Outlook mailbox in, once
#   cg whatsapp           today's WhatsApp messages, one tap each in WhatsApp Business
#   cg leads / cg hunt    run the lead search / the e-mail hunt now
#   cg research           read the doctors' own websites (degrees, experience, hospitals) into the doctor tables
#   cg run JOB            one of the robot's jobs now: emails, leads, hunt, update or backup
#   cg update             the newest version
#
# It keeps itself running: after a restart of the tablet (Termux:Boot app) and, every 15 minutes, if Android closed
# it (Termux:API app). Your other robots are never touched: this one has its own Ubuntu (clinicgrowth), its own
# folder (~/.clinicgrowth), its own job number (7821) and its own start-up file. Termux's keep-awake lock is shared
# with them, so it is taken here but never released.
#
# Two robots, one Google Sheet: cg (India, folder clinicgrowth, job 7821) and cgw (every other country, folder
# clinicgrowth-intl, job 7822). Each has its own settings, mailbox, memory, switch and start-up file; which one this
# is follows from the folder this script sits in.
NAME=clinicgrowth
SELF="$(readlink -f "${BASH_SOURCE[0]}")"
HOST_DIR="$(dirname "$(dirname "$SELF")")"          # the same folder, seen from Termux
case "$(basename "$HOST_DIR")" in
  *-intl) ROBOT=intl; CMD=cgw; DIR=/root/clinicgrowth-intl; HOME_DIR="$HOME/.clinicgrowth-intl"; JOB_ID=7822
          BOOT=clinicgrowth-intl ;;
  *)      ROBOT=india; CMD=cg; DIR=/root/clinicgrowth; HOME_DIR="$HOME/.clinicgrowth"; JOB_ID=7821
          BOOT=clinicgrowth ;;
esac
PIDFILE="$HOME_DIR/robot.pid"
STOPFLAG="$HOME_DIR/stopped"                        # cg off: stays off, also after a restart of the tablet
LOGF="$HOME_DIR/service.log"
STATUS="$HOST_DIR/data/robot-status.json"
WAIT=${WR_WAIT_SECONDS:-60}

inside() { proot-distro login "$NAME" -- bash "$DIR/android/inside.sh" "$@"; }

# A notification on the tablet (Termux:API app + pkg install termux-api) when a robot stops or keeps failing
# (both robots: the owner, 30 Nov 2026). When Termux itself is gone, the watchdog in the Google Sheet e-mails you
# instead (docs/WATCHDOG.md).
notify() {
  command -v termux-notification >/dev/null 2>&1 || return 0
  timeout 20 termux-notification --id "$BOOT" --priority high --title "$1" --content "$2" >/dev/null 2>&1 || true
}
stamp() { date '+%F %T'; }

supervisor() {
  [ -n "$1" ] && kill -0 "$1" 2>/dev/null || return 1
  [ -r "/proc/$1/cmdline" ] || return 0
  tr '\0' ' ' < "/proc/$1/cmdline" | grep -q 'cg\.sh supervise'
}
running() { supervisor "$(cat "$PIDFILE" 2>/dev/null)"; }

# The robot itself (inside Ubuntu) reported in during the last 3 minutes.
robot_alive() {
  local beat
  beat="$(grep -o '"heartbeat": *[0-9]*' "$STATUS" 2>/dev/null | head -n 1 | grep -o '[0-9]*$')"
  [ -n "$beat" ] && [ "$beat" -gt $(( $(date +%s) - 180 )) ]
}

# One supervisor at a time (cg on and the 15-minute check can start at the same moment).
mine() {
  local pid
  pid="$(cat "$PIDFILE" 2>/dev/null)"
  [ "$pid" = "$$" ] && return 0
  supervisor "$pid" && return 1
  echo $$ > "$PIDFILE"
  sleep 1
  [ "$(cat "$PIDFILE" 2>/dev/null)" = "$$" ]
}

supervise() {
  mkdir -p "$HOME_DIR"
  mine || exit 0
  command -v termux-wake-lock >/dev/null 2>&1 && termux-wake-lock
  child=""
  trap 'touch "$STOPFLAG"; touch "$HOST_DIR/data/robot.stop" 2>/dev/null' TERM INT
  fails=0
  while [ ! -f "$STOPFLAG" ] && mine; do
    if robot_alive; then sleep "$WAIT"; continue; fi
    started=$(date +%s)
    echo "$(stamp) robot starting" >> "$LOGF"
    inside robot serve >> "$LOGF" 2>&1 &
    child=$!
    wait "$child"; code=$?
    while kill -0 "$child" 2>/dev/null; do wait "$child"; code=$?; done
    echo "$(stamp) robot stopped (exit code $code)" >> "$LOGF"
    [ -f "$STOPFLAG" ] && break
    case "$code" in 0|10|75) ;; *) notify "Clinic Growth ($CMD): robot stopped" "Exit code $code - it restarts by itself. If this repeats:  $CMD log" ;; esac
    if [ "$code" = 75 ]; then fails=0; sleep "$WAIT"; continue; fi   # another copy runs: look again later
    if [ "$code" = 10 ]; then fails=0; sleep 2; continue; fi         # updated itself: start the new version now
    if [ $(( $(date +%s) - started )) -lt 120 ]; then fails=$((fails + 1)); else fails=0; fi
    if [ "$fails" -ge 5 ]; then
      echo "$(stamp) it keeps stopping - next try in 10 minutes ($CMD log shows why)" >> "$LOGF"
      notify "Clinic Growth ($CMD): robot keeps stopping" "No e-mails go out. Open Termux and type:  $CMD log"
      sleep 600
    else
      sleep 20
    fi
  done
  if [ "$(cat "$PIDFILE" 2>/dev/null)" = "$$" ]; then rm -f "$PIDFILE"; echo "$(stamp) robot off" >> "$LOGF"; fi
}

start() {
  mkdir -p "$HOME_DIR" "$HOST_DIR/data"
  rm -f "$STOPFLAG" "$HOST_DIR/data/robot.stop"
  if running; then echo "The robot is already on."; return 0; fi
  if command -v setsid >/dev/null 2>&1; then
    setsid nohup bash "$SELF" supervise > /dev/null 2>&1 < /dev/null &
  else
    nohup bash "$SELF" supervise > /dev/null 2>&1 < /dev/null &
  fi
  for _ in $(seq 1 15); do running && break; sleep 1; done
  if running; then echo "The robot is on. It works by itself from now on ($CMD status shows what it does)."
  else echo "Could not start the robot - see $LOGF"; return 1; fi
}

autostart() {
  mkdir -p "$HOME/.termux/boot" "$HOME_DIR"
  printf '#!%s/bin/bash\ntermux-wake-lock\nexec bash "%s" watchdog\n' "$PREFIX" "$SELF" > "$HOME/.termux/boot/$BOOT"
  chmod 700 "$HOME/.termux/boot/$BOOT"
  printf '#!%s/bin/bash\nexec bash "%s" watchdog\n' "$PREFIX" "$SELF" > "$HOME_DIR/watchdog-job.sh"
  chmod 700 "$HOME_DIR/watchdog-job.sh"
  if command -v termux-job-scheduler >/dev/null 2>&1 &&
     timeout 30 termux-job-scheduler --job-id "$JOB_ID" --period-ms 900000 --persisted true --battery-not-low false \
       --script "$HOME_DIR/watchdog-job.sh" >/dev/null 2>&1; then
    echo "Restarts by itself: after a tablet restart and, if Android closes it, within 15 minutes."
  else
    echo "Restarts by itself after a tablet restart (Termux:Boot app). The 15-minute check needs the Termux:API"
    echo "app and package (pkg install termux-api) - not set now."
  fi
}

stop() {
  mkdir -p "$HOME_DIR" "$HOST_DIR/data"
  touch "$STOPFLAG" "$HOST_DIR/data/robot.stop"
  if command -v termux-job-scheduler >/dev/null 2>&1; then
    timeout 30 termux-job-scheduler --cancel --job-id "$JOB_ID" >/dev/null 2>&1 || true
  fi
  if running || robot_alive; then
    echo "Stopping - the job it is on saves its work first (up to 3 minutes)..."
    for _ in $(seq 1 100); do running || robot_alive || break; sleep 2; done
    if running; then kill -TERM "$(cat "$PIDFILE")" 2>/dev/null; sleep 3; fi
  fi
  running || rm -f "$PIDFILE"
  echo "The robot is off. It stays off (also after a restart of the tablet) until:  $CMD on"
}

switch_line() {
  if [ -f "$STOPFLAG" ]; then
    if robot_alive; then echo "Switch: OFF - the robot finishes the step it is on, then stops"
    else echo "Switch: OFF ($CMD on starts it)"; fi
  elif robot_alive; then echo "Switch: ON"
  elif running; then echo "Switch: ON - the robot is starting (if this stays, cg log shows why)"
  else echo "Switch: not running ($CMD on starts it)"; fi
}

case "${1:-help}" in
  on|start)    autostart; start ;;
  off|stop)    stop ;;
  restart)     stop; autostart; start ;;
  status)      switch_line; inside robot status ;;
  log|logs)    shift; inside robot log "$@" ;;
  run)         shift; inside robot run "$@" ;;
  supervise)   supervise ;;
  watchdog)    [ -f "$STOPFLAG" ] || running || { echo "$(stamp) watchdog: not running - starting" >> "$LOGF"
                 notify "Clinic Growth ($CMD): robot was not running" "Android had closed it; it was started again."; start; } ;;
  whatsapp)    shift; exec bash "$HOST_DIR/android/whatsapp.sh" "$@" ;;
  update)      set -o pipefail
               curl -fsSL --retry 5 "https://raw.githubusercontent.com/dasravik444-cpu/clinic-growth/main/android/setup.sh" | bash -s update "$ROBOT" ||
                 { echo "The update stopped - check the internet and type  $CMD update  again."; exit 1; }
               echo "If the robot is on, it takes the new version at its next job (or now:  $CMD restart )." ;;
  leads|emails|hunt|research)
               termux-wake-lock 2>/dev/null; inside "$@" ;;
  help|-h|--help|"")
               if [ "$ROBOT" = intl ]; then echo "The world robot (every country except India). Same commands as cg:"; fi
               sed -n '2,23p' "$SELF" | sed 's/^# \{0,1\}//' | sed "s/\bcg /$CMD /g" ;;
  *)           inside "$@" ;;
esac
