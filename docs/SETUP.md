# Setting up Clinic Growth on the tablet (about 40 minutes, once)

It runs in **Termux**, in its own small Ubuntu, next to your other robots (WorldReach `wr`, Plant Parlour `pp`, the
India review robot). They are not touched: Clinic Growth has its own folder, its own memory, its own Google Sheet,
and one command of its own: `cg`.

## Accounts: keep this project apart from the others

Make new accounts for Clinic Growth; share none with WorldReach or the other robots:

| Account | What it is for |
|---|---|
| **1 new Google account** (the "admin" one) | Owns the Google Sheet and the Google Cloud project with the key file. It never sends e-mails, so a spam complaint can never touch your Sheet or key. |
| **2 or 3 new Gmail accounts** | Only for writing to clinics. Each warms up by itself (50, 100, 200 a day ...). Give each a real name and photo, and send a few normal e-mails from it first. |
| **1 Outlook account** (optional) | A fourth mailbox later; docs/OUTLOOK.md. |

The key file for this project comes from the admin account: console.cloud.google.com → new project
"clinic-growth" → APIs: enable "Google Sheets API" → Service accounts → Create → Keys → Add key → JSON.

Have ready:

| You need | Where it comes from |
|---|---|
| A new, empty **Google Sheet** | sheets.new in the browser. Name it "Clinic Growth". |
| Your **Google key file** (.json) | From the new admin account (above), not the one WorldReach uses. |
| **2 or 3 mailboxes** | Gmail accounts with an app password each, and/or an Outlook address (docs/OUTLOOK.md). Use mailboxes made for this project: not your personal one, and not the ones WorldReach sends from (a spam complaint here would slow those down too). |
| Your **business name** | What doctors should see as the sender, e.g. the name on your overview PDF. |
| Your **postal address** | One line. Needed once you write to the US or Canada; fill it in anyway. |
| Your **WhatsApp Business number** | Shown under every e-mail. |

## Step 1 - One paste installs everything

Open Termux, paste this line (long-press → Paste), press Enter:

```
curl -fsSL https://raw.githubusercontent.com/dasravik444-cpu/clinic-growth/main/android/setup.sh | bash
```

Wait until it says **Done** (10-20 minutes). If it stops with an error (the internet dropped), paste the same
line again: it carries on where it stopped.

## Step 2 - The Google key and the Sheet

1. Download the key file (table above); it lands in the tablet's Download folder. Then type:
   ```
   cg getkey
   ```
   It prints an address ending in `gserviceaccount.com`.
2. Open your new Sheet → **Share** → paste that address → **Editor** → untick "Notify people" → **Share**.

## Step 3 - Your settings

```
cg settings
```

A text editor opens. Move with the arrow keys and type after each `=`:

- `WR_SHEET_ID` - from the Sheet's address, the long part between `/d/` and `/edit`
- `SENDER_NAME` - your name as doctors should see it
- `SENDER_BUSINESS` - your business name
- `SENDER_PHONE` - your WhatsApp number with +91
- `POSTAL_ADDRESS` - your address on one line
- `MAILBOX_1_ADDRESS` and `MAILBOX_1_PASSWORD` - the first Gmail and its 16-letter app password
  (made at myaccount.google.com/apppasswords **while signed in to that Gmail**, 2-Step Verification on)
- the same for `MAILBOX_2` and `MAILBOX_3` (leave a mailbox you do not have empty)
- `MAILBOX_4_ADDRESS` and `MAILBOX_5_ADDRESS` - your two Outlook addresses; they need the steps in docs/OUTLOOK.md
  (you can add them a day later: the Gmail mailboxes work without them)

Leave `LIVE=no` for now. Save: **CTRL** then **o**, Enter. Close: **CTRL** then **x**.

## Step 4 - Check

```
cg check
```

Every line should say `[OK]`. A line with `[!!]` says what to fix (then `cg settings` again).

## Step 5 - Look at what clinics will get

```
cg preview dental
```

shows the first e-mail and the two follow-ups a dental clinic would get (`cg preview skin`, `eye`, `doctor`, ...
for the others). No e-mail offers reviews: in India a doctor may not ask patients for them. To change the words:
tell me, or edit `[texts]` in `config/outreach.toml`.

Your own copies of the overview (with your phone and e-mail) come from the chat as **Aurenflow-Clinics-India-v2.pdf**
and **Aurenflow-Clinics-International-v2.pdf**. Save them into Download and type  `cg pdf` : the highest version
number wins, so an older copy still in Download is never sent. Each new version gets a new number (v3, v4 ...).

The overview PDF that answers a doctor's "yes" is `marketing/brochure.pdf`. It carries the business name
Aurenflow and no prices; change `marketing/brochure.json` and type `cg brochure` for your own.

## Step 6 - Put the clinics into the Sheet

The fast way, with the lists Claude already made: save **clinic-leads-india.zip** from the chat into the tablet's
Download folder, then:

```
cg import
```

It adds every Indian clinic to the **Clinics IN** tab (about 33,000; a few minutes). Leads already in the Sheet are
left as they are, so importing twice adds nothing. The best leads have Priority **High** and are written to first;
a hospital doctor who also has a clinic says so in the **Signals** column.

### Replies sent on to your own e-mail

When a clinic answers with interest or a question, the robot e-mails you at once: who it is, their phone and what
they wrote (the overview PDF has already gone back to them if they asked for it). Say where:

```
cg set NOTIFY_EMAIL your-own@gmail.com
```

Answer the clinic from the mailbox it wrote to, so the conversation stays in one place.

### The doctor tables: degrees, experience, hospitals

The doctor tables from the chat (**doctors-0 ... doctors-6 .xlsx**) are for your calls. Their researched columns
(degrees, the year qualified, years of experience, hospitals, registration number) hold only what a public page
says, with the page in **Research sources**; a blank means nothing was published. To fill more of them from the
doctors' own websites, save the tables into Download and type:

```
cg research
```

It reads up to 300 websites per run (about 15 minutes; keep the tablet on charge) and writes
**doctors-...-researched.xlsx** next to each table in Download. Type it again to continue with the next websites;
a website is read only once. A site that asks robots not to read it is left alone.

The slow way finds them afresh and also reads each clinic's website for more e-mail addresses:

```
cg leads
```

takes the first half of the first city (Kolkata), about 2 hours: it finds the clinics, then reads each clinic's own
website for e-mail addresses. Keep the tablet charging and on Wi-Fi. When it is done, the **Clinics IN** tab of
your Sheet has them. (The robot does this every evening by itself once it is on: one half of a city a day.)

Hospitals appear in that tab too. They are there for the hospital-doctor search and are never written to.

## Step 7 - The spam test (do not skip it)

```
cg emails --dry-run
```

fills the **Email Preview** tab with the exact e-mails that would go out now. Read a few. Then send the real first
e-mail from each of your mailboxes to **your own** addresses only:

```
cg test yourprivate@gmail.com yourother@outlook.com
```

Open both and look where each landed: **Primary** is what we want; **Spam** means that mailbox is not ready
(docs/DELIVERABILITY.md says what to do). Send me a screenshot if unsure.

## Step 8 - Go live

1. `cg settings` → change `LIVE=no` to `LIVE=yes` → save.
2. Two real e-mails with a copy to you, to see everything works:
   ```
   cg emails --max 2 --copy-to yourprivate@gmail.com
   ```
3. Switch the robot on:
   ```
   cg on
   ```

From now on it works by itself. Three Android settings keep it alive (the same as for your other robots):
**Settings → Apps → Termux → Battery → Unrestricted**, the Termux notification stays (never tap Exit), and the
tablet stays charging on Wi-Fi.

## Step 9 - The alarm when the robot stops

The robot keeps itself running, but if Android closes Termux, the tablet switches off or the internet goes, it cannot
tell you itself. A free outside check does: the robot reports to it every 15 minutes, and when the reports stop, it
e-mails you.

1. On your phone, open **healthchecks.io**, sign up with your own Gmail (free, no card).
2. **Add Check**. Name: `Clinic Growth India`. Schedule: Period **1 hour**, Grace Time **1 hour**. Save.
3. Copy its **ping URL** (it starts with `https://hc-ping.com/`).
4. On the tablet:
   ```
   cg set HEALTHCHECK_URL https://hc-ping.com/paste-yours-here
   ```
5. `cg check` now says "outside alarm: the robot reports every 15 minutes".

You then get an e-mail from healthchecks.io within about 2 hours of the robot stopping, whatever the reason, and one
when it is back. Besides that, the robot e-mails you itself when a job fails twice in a row (with the reason), and the
tablet shows a notification when Android had closed the robot (it starts it again by itself). If you switch the
robot off on purpose ( cg off ), the check e-mails you too: that one you can ignore.

For the world robot, make a second check (`Clinic Growth World`) and put its URL in with  `cgw set HEALTHCHECK_URL ...`.

## Every day (15 minutes)

| When | What |
|---|---|
| An alert e-mail arrives | A clinic answered. Reply **within the hour** from the mailbox it wrote to: suggest a 15-minute call and show the demo. |
| Once a day | `cg report` (or the **Replies** tab): anyone still waiting for your answer? |
| Once a day | `cg status`: is every mailbox sending? A line "SENDING PAUSED" says why and until when. |
| When the WhatsApp queue has messages | `cg whatsapp` |

## What the robot does, and when (India time)

| Time | Job |
|---|---|
| every hour at :35 | e-mails: replies and bounces read, follow-ups and new e-mails sent - only while it is working hours (9:30-17:30, Monday to Saturday) at the clinics. Every clinic gets 3 e-mails: the first, a follow-up the next day and the last the day after (never two on one day); a reply stops them |
| 18:30 | lead search: the next half of a city, about 2 hours, then the e-mail hunt |
| 21:15 | more e-mail hunting in earlier cities |
| 07:30, 07:45 | newest version (kept only if it starts cleanly); backup of the memory |

## If something is wrong

| You see | Do this |
|---|---|
| `cg: command not found` | paste the setup line of step 1 again |
| `cg status` says "not running" | `cg on`; check the battery setting |
| `[!!] Google Sheet ... 403` | share the Sheet with the key's address as Editor (step 2) |
| `the login was refused` | make a new app password for that Gmail, put it in `cg settings` |
| `SENDING PAUSED` | read the reason. It restarts by itself; `cg resume` ends it now (only if you know why it paused) |
| Anything else | `cg log 80` and send me what it shows |

## Before you switch LIVE to yes

The e-mails offer a receptionist on the clinic's phone line and WhatsApp reminders. Today those exist as the demo
only (docs/SERVICES.md, "What each service needs"). A doctor who says yes will want it within weeks, so go live
with a small number of e-mails first (`cg emails --max 20`) and treat the first clinics as pilots.
