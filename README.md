# botwatch

**A 150-line watchdog for unattended trading bots.** Catches crashes, hangs, duplicate instances, and silent logger death — and tells your phone before your P&L does.

One Python file. Zero dependencies. Python 3.9+.

## Why this exists

My trading engine once hung for **26+ hours** while I thought it was running. The process existed — `pgrep` said it was fine — but it was asleep at low priority, doing nothing. Worse: every "restart" layered a *new* instance on top of the hung one. Generic uptime tools can't see any of this, because the process was *up*. It just wasn't *working*.

botwatch checks the three things that actually matter for an unattended bot, once a minute:

1. **Is the process alive — and is there exactly ONE of it?** Duplicate instances mean duplicate orders.
2. **Is it doing work?** Your bot touches a heartbeat file every loop; if the file goes stale while the PID still exists, that's a **hang**, not a crash — and the alert tells you how to capture a stack sample *before* you kill it.
3. **Is it still telling you the truth?** If the log stops growing while everything else looks fine, your logger silently died and you're flying blind.

## Setup (5 minutes)

**1.** Download `botwatch.py` and edit the SETTINGS block at the top — your bot's process pattern, heartbeat path, log path, and an [ntfy](https://ntfy.sh) topic (free app, no account; pick a long random topic name, it's effectively your password).

**2.** Make your bot touch a heartbeat file each loop (2 lines):

    from pathlib import Path
    import time
    # inside your main loop:
    Path("heartbeat.txt").write_text(str(time.time()))

No heartbeat? Skip it — the process and log checks work with zero changes to your bot.

**3.** Test your phone gets alerts, then run it:

    python3 botwatch.py test    # buzz your phone
    nohup python3 botwatch.py >> watch.log 2>&1 &

## What alerts look like

    CRIT: mybot: hang_suspected — Process alive (pids [39346]) but
    heartbeat is 1860s old. This is a HUNG process, not a crashed one —
    restarting will stack a second instance. First capture evidence:
    /usr/bin/sample 39346 10 -file ~/Downloads/hang.txt

    OK: mybot: hang_suspected resolved — Recovered after 12m.

Anti-spam built in: one problem = one alert, a reminder every 30 minutes while it persists, and a recovery notice when it heals. Never a storm.

## Design principles

- **Fail closed.** If botwatch can't check something, that's an alert — never silence.
- **The watchdog's own errors are alerted**, not swallowed, and alert-delivery failures can never crash the watch loop.
- **No cloud, no account, no data leaves your machine** except the alert text you configured.

## License

MIT. Built by a solo founder who runs her own bot on a MacBook. Issues and PRs welcome — this tool found five real bugs in my own engine in its first four days, and I want to hear what it finds in yours.
