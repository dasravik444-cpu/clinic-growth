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

## Set up the watchdog in the Sheet (once, 5 minutes)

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

## Optional: healthchecks.io

Make a free account at healthchecks.io, add a check with period 10 minutes and grace 30 minutes, copy its ping URL,
and on the tablet:

    cgw set HEALTHCHECK_URL https://hc-ping.com/your-check-id

healthchecks.io can also push to its phone app or Telegram.
