# Being told when a robot stops

The robots run on the tablet. If the tablet turns off, Termux is closed, the internet drops or a robot crashes,
nothing on the tablet can tell you. So the warning comes from three places:

| What | Where it runs | What you get |
|---|---|---|
| The watchdog in the Google Sheet | Google's servers, every 15 minutes, whether the tablet is on or not | An e-mail when a robot has been silent for 45 minutes, and one when it is back |
| The robot's own restart check | The tablet, every 15 minutes (Termux:API app) | A phone notification when Android closed the robot and it was started again, or when it keeps crashing (both robots) |
| healthchecks.io (optional) | healthchecks.io's servers | An e-mail or a phone push when the pings stop |

Both robots (`cg` for India and `cgw` for the world) write a row into the Sheet's **Robot Health** tab every 10 minutes: when it last reported,
what it is doing, the last e-mail run and the last lead search. The watchdog script reads that tab.
A robot switched off by hand (`cg off` / `cgw off`) writes "off:" in its row and is not reported.

## The easiest way: healthchecks.io (3 minutes, on your phone, nothing on the tablet but one command)

The robot already reports "I am alive" every 10 minutes. healthchecks.io is a free website that waits for those
reports and e-mails you when they stop - whatever the reason: Termux closed, the tablet off, no internet, a crash.
No Termux:API, no script.

1. On your phone, open **healthchecks.io** and sign up with **your own Gmail** (free; it e-mails you a link to
   log in).
2. It shows a check (or tap **Add Check**). Name it `Clinic Growth India`.
3. Tap the schedule and set **Period: 10 minutes**, **Grace time: 30 minutes**. Save.
4. Copy the check's **ping URL** (it starts with `https://hc-ping.com/`).
5. In Termux, in the `cg` session:

       cg set HEALTHCHECK_URL https://hc-ping.com/paste-yours-here

6. `cg check` now shows "alarm: the robot reports to healthchecks.io every 10 minutes".

After about 10 minutes the check turns green on the website. From then on, if the robot is silent for 40 minutes you
get an e-mail ("DOWN"), and another when it is back ("UP"). If you switch the robot off on purpose ( cg off ), you get
the DOWN e-mail too - just ignore it.

For the world robot: a second check (`Clinic Growth World`) and  `cgw set HEALTHCHECK_URL ...`  with its own URL.

The phone notifications from the tablet (Termux:API) are optional: skip them if they are a bother.

## The watchdog in the Sheet (once, 5 minutes) - also brings your morning summaries

Since 6 Dec 2026 this script also e-mails you each robot's summary of the day before, at 8:00 India time to the
minute. From 7:20 the robots write it into the Sheet's **Daily Summary** tab, marked "Send at 08:00"; the script
checks every minute from 7:59 and mails it through Google's own mail service, so it reaches your inbox (the copy sent
from the robots' outreach Gmails often lands in Spam). If a robot wrote nothing by 8:45 (it was off), you get a mail
saying so. To find the Sheet: `cgw sheet` (or `cg sheet`) prints its ID and link. Set it up even if you use healthchecks.io.
If you set it up before, paste the new version over the old one and run **setup** again.

On Android this needs the browser, not the Sheets app.

1. On the tablet, open Chrome, open the Google Sheet, tap the three dots and tick **Desktop site**.
2. Menu **Extensions → Apps Script**.
3. Delete what is in the editor. Paste the whole of `scripts/robot_watchdog.gs` (open
   https://github.com/dasravik444-cpu/clinic-growth/blob/main/scripts/robot_watchdog.gs, tap **Raw**, select all, copy).
4. In the line `var ALERT_TO = 'your.address@gmail.com';` put your own e-mail address between the quotes.
5. Tap **Save** (the disk icon).
6. In the bar at the top, choose the function **setup** and tap **Run**. Google asks for permission: choose your
   account, **Advanced**, **Go to ... (unsafe)**, **Allow**. (It is your own script; Google says "unsafe" for every
   script it has not reviewed.)
7. You get an e-mail "Clinic Growth watchdog is on". Done.

## Phone notifications from the tablet

Install the **Termux:API** app (from F-Droid, like Termux), then in Termux:

    pkg install termux-api

## Phone push instead of e-mail (optional)

healthchecks.io can also notify a phone app or Telegram: in the check's project, **Integrations**.
