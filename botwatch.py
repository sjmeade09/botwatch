#!/usr/bin/env python3
"""botwatch (single-file) — watchdog for an unattended trading bot."""

import subprocess
import sys
import time
import urllib.request
from pathlib import Path

# ======================= SETTINGS ==========================
BOT_NAME = "tendiestak"
PROCESS_PATTERN = "run.py"
HEARTBEAT_FILE = "~/Documents/trading_engine/heartbeat.txt"
HEARTBEAT_MAX_AGE = 1800
LOG_FILE = "~/Documents/trading_engine/logs/engine_stdout.log"
LOG_MAX_AGE = 1800
NTFY_TOPIC = "sarahstrading2026"
POLL_SECONDS = 60
COOLDOWN = 1800
# ===========================================================

open_incidents = {}


def send_alert(severity, title, message):
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{stamp}] {severity} {title} - {message}", flush=True)
    try:
        req = urllib.request.Request(
            f"https://ntfy.sh/{NTFY_TOPIC}",
            data=message.encode(),
            headers={
                "Title": f"{severity}: {title}",
                "Priority": "urgent" if severity == "CRIT" else "default",
                "Tags": {"CRIT": "rotating_light", "WARN": "warning"}.get(
                    severity, "white_check_mark"),
            },
            method="POST",
        )
        urllib.request.urlopen(req, timeout=15).read()
    except Exception as exc:
        print(f"[botwatch] ntfy delivery FAILED: {exc}", file=sys.stderr, flush=True)


def matching_pids():
    out = subprocess.run(["ps", "-axo", "pid=,command="],
                         capture_output=True, text=True, timeout=10).stdout
    me = str(Path(__file__).name)
    pids = []
    for line in out.splitlines():
        line = line.strip()
        pid, _, cmd = line.partition(" ")
        if PROCESS_PATTERN in cmd and me not in cmd and pid.isdigit():
            pids.append(int(pid))
    return pids


def file_age(path):
    p = Path(path).expanduser()
    try:
        return time.time() - p.stat().st_mtime
    except FileNotFoundError:
        return None


def run_checks():
    problems = {}
    try:
        pids = matching_pids()
    except Exception as exc:
        problems["check_error"] = ("CRIT",
            f"Watchdog couldn't check processes ({exc}). Don't assume the bot is fine.")
        pids = None
    else:
        if not pids:
            problems["process_down"] = ("CRIT",
                f"No process matching '{PROCESS_PATTERN}' is running.")

    hb_age = file_age(HEARTBEAT_FILE)
    if hb_age is None:
        problems["heartbeat_missing"] = ("CRIT",
            f"Heartbeat file {HEARTBEAT_FILE} does not exist.")
    elif hb_age > HEARTBEAT_MAX_AGE:
        if pids:
            problems["hang_suspected"] = ("CRIT",
                f"Process alive (pids {pids}) but heartbeat is {int(hb_age)}s old. "
                f"This is a HUNG process, not a crashed one - restarting will stack "
                f"a second instance. First capture evidence: "
                f"/usr/bin/sample {pids[0]} 10 -file ~/Downloads/hang.txt")
        else:
            problems["heartbeat_stale"] = ("CRIT",
                f"Heartbeat is {int(hb_age)}s old (limit {HEARTBEAT_MAX_AGE}s).")

    log_age = file_age(LOG_FILE)
    if log_age is None:
        problems["log_missing"] = ("WARN", f"Log file {LOG_FILE} does not exist.")
    elif log_age > LOG_MAX_AGE:
        problems["log_stale"] = ("WARN",
            f"Log last grew {int(log_age)}s ago - logger may have silently died.")

    return problems


def poll_once():
    now = time.time()
    problems = run_checks()
    for key, (sev, msg) in problems.items():
        state = open_incidents.get(key)
        if state is None:
            open_incidents[key] = {"first": now, "alerted": now}
            send_alert(sev, f"{BOT_NAME}: {key}", msg)
        elif now - state["alerted"] >= COOLDOWN:
            state["alerted"] = now
            mins = int((now - state["first"]) / 60)
            send_alert(sev, f"{BOT_NAME}: {key} (still open, {mins}m)", msg)
    for key in list(open_incidents):
        if key not in problems:
            state = open_incidents.pop(key)
            mins = int((now - state["first"]) / 60)
            send_alert("OK", f"{BOT_NAME}: {key} resolved", f"Recovered after {mins}m.")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        send_alert("OK", "botwatch test alert",
                   "If you can read this, your alert channel works.")
        return
    send_alert("OK", "botwatch started",
               f"Watching '{BOT_NAME}' every {POLL_SECONDS}s.")
    while True:
        try:
            poll_once()
        except Exception as exc:
            send_alert("CRIT", "botwatch internal error",
                       f"{type(exc).__name__}: {exc}")
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
