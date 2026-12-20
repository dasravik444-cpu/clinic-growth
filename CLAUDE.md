# Read first: these robots were retired on 19-20 Dec 2026

The owner (19 Dec 2026) turned both clinic robots into Aurenflow robots. cg and cgw no longer run from this
repository. Their two Claude sessions are now "aurenflow international 2" (the old cgw session) and "aurenflow
international 3" (the old cg session), and their robots run WorldReach's code on the owner's laptop:

- **wr2, Aurenflow International 2:** the old cgw mailboxes, UK + Ireland, folder `~/robots/worldreach-2`.
- **wr3, Aurenflow International 3:** the old cg mailboxes, rest of the US (Central, Mountain, Pacific), folder
  `~/robots/worldreach-3`.
- **wr, Aurenflow International 1:** US East Coast. **AR:** India (review-leads repository).

Their code is the worldreach repository, branch `laptop`. The guide to all four robots is `docs/ROBOTS-NOW.md` there.
They write to every kind of business (no health care for now), attach the approved brochure
Aurenflow-Business-Ads-v5.pdf to every outreach e-mail, and steer interested replies to a call or WhatsApp on the
owner's number, or a short Google Meet. Daily limits and warm-ups are unchanged and stay the owner's decision.
The 1,181 old clinic conversations get no more e-mails; a clinic's reply still reaches the owner as an alert, and a
"no" goes on Do Not Contact. Nothing in this repository was deleted; it stays as the record of the clinic robots.

# Working on this repository (read first)

The owner is a medical student, not a programmer, and works only from Android: a phone for talking to
you and a tablet (Termux) for running things. Give exact commands, one per line, and say what each
does. Straight answers, no padding. Say plainly what was tested and what was not. Files you hand over
must open on Android (.xlsx or .csv, and small enough for the Sheets app: split big lists).

What the owner told Claude on 11-13 Nov 2026, in their words where quoted:
- Leads come first. "We need the leads." Do the work; do not stop to ask what you can decide yourself.
- Do not raise permission prompts to widen the network or change the environment. The owner declined
  them three times and called them "bullshit permissions". Work with what the session already allows
  (`scripts/cloud_leads.py` exists for exactly that). If something truly cannot be done from a cloud
  session, say so once, in one sentence, with the tablet command that does it.
- (Claude's reading, not the owner's words: questions are fine when only the owner can answer, such as
  which mailbox or which city first, but pick a sensible default and keep working meanwhile.)

- This project is separate from worldreach, plant-parlour and agency-lead-lab. Do not mix data or
  settings with them. `leadgen/` and `clinicreach/` are copies of worldreach's lead finder and sending
  engine: when a fix is made in one project, consider the other. On the tablet this project has its own
  Ubuntu (`clinicgrowth`) with TWO robots that share only the Google Sheet (owner, 29 Nov 2026: "keep the 2 robots
  separate ... just use the same Google sheet"): `cg` = India (folder `/root/clinicgrowth`, `~/.clinicgrowth`, job
  7821, the India Gmail) and `cgw` = every other country (folder `/root/clinicgrowth-intl`,
  `~/.clinicgrowth-intl`, job 7822, the international Gmail; installed with `setup.sh | bash -s intl`). Each has its
  own settings.txt, memory, LIVE switch and start-up file. `ROBOT` (settings, else the folder name) decides which
  one a copy is; the India robot drops foreign MARKETS and the world robot drops `in`; the world robot's Sheet tabs
  end in " Intl", except the shared "Do Not Contact". Never touch the other robots' (`wr`, `pp`, `robot`).
- Never ask for app passwords, the Google key file or other secrets in chat: the owner types them into
  `cg settings`.
- No e-mail to a clinic offers reviews or makes a medical claim (`tests/reach/test_mail.py` checks every
  text). Hospitals and hospital "find a doctor" listings are never written to.
- Patients are written to only by `clinicreach/patients.py`, for a clinic that signed (`approved = true`),
  only to patients whose consent column says yes, and with no medical detail unless the clinic switches
  `show_reason` on. Review requests only where `REVIEW_COUNTRIES` allows (US, GB); India gets private
  feedback. The demo clinic (`cg clinic demo`) uses invented patients at example.com; a test run goes to
  the owner only (`--to`). Patient lists live in `clinics/`, which never goes into git.
- The owner's working lead table is `clinicleads/profile.py` (doctor, speciality, degrees, hospital, phone type,
  services that fit). It never guesses (the owner, 18 Nov 2026: "don't make up data ... leave the place blank").
  The researched columns hold only what a page publishes about that doctor, with the page in Research sources;
  sites that disagree are all shown; "Research: same doctor?" says how sure the match is. Age stays blank unless
  a page states it. Web-search findings go in `data/research/*.json` (never in git) and into the table with
  `research.apply_known`; the tablet fills more from the doctors' own sites (`cg research`, `clinicleads/research.py`,
  robots.txt obeyed). Build it from the lead exports; hand it over as split .xlsx files named doctors-N-....xlsx.
- The overview PDF has two editions: `marketing/brochure.json` (India, no reviews) and
  `brochure-intl.json`. Rebuild both with `python marketing/build_brochure.py --all`. Page 1 carries no contact
  details (owner, 29 Nov 2026). The owner's own copies (`--phone --email`, into `marketing/own/`, never in git) are
  named Aurenflow-Clinics-India-vN.pdf (the India mailbox) and Aurenflow-Clinics-International-vN.pdf (the
  international mailbox, a different Gmail); other names are fine as long as they start "Aurenflow-" and only the
  international one says "International" (India v5, 1 Dec 2026: Aurenflow-India-Lead-Campaigns-v5.pdf);
  raise N with every new version (`cg pdf` takes the highest). The international edition uses the "ads-first"
  layout, India the "leads-first" one (owner, 1 Dec 2026: "make sure the business gets a lot of leads", in the
  terms marketing teams use, no childish pictures): page 1 lead-generation campaigns with the price, platforms,
  CPL/CTR/CVR/ROAS, the funnel from ad to booked visit, the playbook and a report marked SAMPLE with illustrative
  figures (never shown as real results); page 2 the automation. India's price, owner 1 Dec 2026: the least Meta takes in
  India for click/chat ads (about Rs 250 a day, $2.50) x 20 open days = Rs 5,000 a month; abroad $100 ($5 x 20).
  The social-ads service in India is factual clinic
  information only, within the NMC guidelines of 6 Oct 2026 (docs/STRATEGY.md): never a doctor promoted personally,
  no testimonials, before/after photos, superlatives or offers.
- International clients (outside India) are worked by a separate session, "Medical Clinic Automation – International
  Clients", in this same repository; this session works India. The international clients are worked by the world
  robot (`cgw`), the Indian ones by `cg`. Within one robot, `MAILBOX_n_MARKETS` can still limit a mailbox to some
  markets (empty = every market of that robot); follow-ups come from the mailbox that wrote first.
- The world robot (`cgw`, owner 30 Nov 2026): sells ad campaigns too, so outside India it also searches med spas,
  therapy, chiropractic/acupuncture/massage, optometry/hearing, podiatry and urgent care
  (`config/shared/categories-intl.toml`, own wording in `templates.GROUPS`); 16 US and 8 UK cities; lead search twice a
  day while no office of its countries is open (`robot.INTL_TIMES`); three e-mails on days 0, 4 and 9
  (`follow_up_days_intl = [4, 9]`, relaunch 11 Dec 2026), the last one offering the ads. It writes a sign of life to the Sheet's
  "Robot Health" tab every 10 minutes (`clinicreach/health.py`); `scripts/robot_watchdog.gs`, pasted once into the
  Sheet, e-mails the owner after 45 silent minutes (docs/WATCHDOG.md). The India robot has its own wider audience,
  follow-ups and the same sign of life (below).
- The relaunch (owner, 11 Dec 2026, after 714 e-mails and 0 replies; reverses 29 Nov, 30 Nov and 1 Dec): both robots
  send a first e-mail WITHOUT the PDF, under 90 words (`templates.FIRST_MAX_WORDS`, lint 90), one offer (`OFFER`, a
  short own offer for labs and therapy), ending "Shall I send the 2-page overview?"; the PDF goes only to a clinic
  that says yes (`_send_overview`); ATTACH_PDF and attach_after_days no longer attach anything. Three e-mails in all,
  `follow_up_days` and `follow_up_days_intl = [4, 9]` (settings FOLLOW_UP_DAYS overrides): day 4 adds the missed-calls
  sum, day 9 (the last note) the ads/website line. Lead fit: suppliers, distributors, dental labs and chains are skipped
  (`engine.SUPPLIER_WORDS`, `CHAIN_WORDS` in `is_shop`), help@/support@/customerservice@/marketing@ never written to
  (`verify.WRONG_DESK`), a person's own address before info@/contact@ (`prefer_person`). A reply is "positive" only
  from a person: ticket numbers, "we have received your request", "thank you for contacting" (`classify.AUTO_TEXT`)
  or an answer within 2 minutes of our e-mail (`AUTO_REPLY_SECONDS`) are automatic. The daily report splits bounces
  into "blocked by Gmail (5.7.1)" and "address not found" (`classify.bounce_reason`, sends.error "bounce: ...") and
  shows the 7-day reply rate against 5% (benchmark) and 10% (aim). A Gmail block (5.7.1) no longer puts the clinic on
  Do Not Contact (owner, 12 Dec 2026): the thread is "held" (`Engine._hold`, Sheet status STATUS_HELD), never written
  to again for now, counted in the morning summary; a real bad address (5.1.1) still goes to Do Not Contact. Both still
  count for the brakes. `cg bounces` (read-only) counts which existing Do Not Contact entries were Gmail blocks; nothing
  is taken off the list without the owner's decision. Volume (limits, ramp, warm-up, brakes) is ON HOLD
  until the owner decides: do not change it.
- A clinic never gets two e-mails within 20 hours (`MIN_HOURS_SAME_CLINIC`). The India robot also works Saturdays
  (`days_india`). 2 Dec 2026 (no follow-up had gone out in 4 days): first e-mails leave room for the follow-ups due
  later that day (`Engine._keep_room_for_follow_ups`), a follow-up falls due 4 hours earlier in the day than the first
  e-mail's time (`EARLY_ON_THE_DAY`), and after a provider's "daily limit" a mailbox stays at 85% of what the provider
  allowed for a week, even under the warm-up's first step (`ramp.on_limit`; Gmail stopped the new India account at
  21-23 three days running).
- Addresses from open map data are checked on the clinic's own website before the first e-mail (owner, 2 Dec 2026,
  after 19 of 45 bounced; `clinicreach/outreach/confirm.py`): on the site -> sent; the site shows another address ->
  that one is used; otherwise held back unless it is on the clinic's own web domain. Each site is read once (kept 30
  days, table site_checks), at most `confirm_seconds_per_run` per e-mail run, and nightly by the `confirm` job
  (`cg confirm`, 22:30). On for the India robot, off for the world robot; settings CONFIRM_EMAILS=yes|no decides.
  `cg status` shows the counts.
- The wider audience for India (owner, 30 Nov 2026, with ad campaigns): diagnostic centres/labs, psychologists and
  counselling, homeopathy/ayurveda, hearing/speech clinics (keys diagnostics, mind, ayush, speech). India-only
  categories in `scripts/make_markets.py` (INDIA_EXTRA, written into config/in/_base.toml); their own wording groups
  in templates.py. No Indian e-mail says "Google"; India's first follow-up mentions the ads (WEBSITE_LINE).
- The alarm, both robots: a sign of life in the Sheet's "Robot Health" tab every 10 minutes (`clinicreach/health.py`,
  ROBOT_HEALTH=no switches it off; HEALTHCHECK_URL pinged too), the Sheet's watchdog script e-mails after 45 silent
  minutes (docs/WATCHDOG.md), the robot e-mails NOTIFY_EMAIL when a job fails twice in a row (`robot.check_failures`),
  and cg.sh shows a Termux notification when Android closed it.
- The morning summary (owner, 1 Dec 2026): each robot e-mails DIGEST_EMAIL, else NOTIFY_EMAIL, at 8:00 India time
  (`digest` job, `clinicreach/digest.py`, `cg digest` / `cgw digest` sends one now, `--print` shows it): e-mails sent,
  delivered (sent minus bounced; inbox vs spam cannot be known), replies, interested, per mailbox. It is also written into
  the Sheet's "Daily Summary" tab (`digest.to_sheet`), and `scripts/robot_watchdog.gs` (mailSummaries, every 15 min)
  mails new rows through Google's MailApp (owner, 6 Dec 2026: the copies from the outreach Gmails went to spam).
  Owner, 6 Dec 2026: "at 8 a.m. dot", the previous day: the robot's background beat writes yesterday (midnight to
  midnight, India) from 07:20 with Send at 08:00 (`digest.prepare`); the script's `summariesOnTime` (every minute,
  07:59-08:30) mails it; a robot with no row by 8:45 gets a "no morning summary" mail. The robot's 8:00 job sends no
  second copy from its Gmail when the Sheet has it.
- The repository must stay public: the tablet installs from it (`android/setup.sh`).
- The repository is public. Never commit lead data, rosters, patient data, keys, or the owner's
  phone, address or e-mail.
- Review requests are sold only where the regulator allows them (`review_offer` in
  `config/cities.csv`, `REVIEW_RULES` in `demo/engine.js`, docs/STRATEGY.md). They are off for India.
  Do not build ways around that, fake reviews, review gating or rewards.
- The assistant never gives medical advice. Keep that rule in `rules()` in `demo/engine.js`.
- No real patient data until a clinic has signed an agreement and patients have consented.
- Accounts: this project uses its own Google account (owns the Sheet and the Google Cloud key) and
  its own outreach mailboxes, none shared with WorldReach or the other robots (owner's decision,
  13 Nov 2026, on Claude's recommendation).
- WhatsApp is never automated from a personal number; only the official Business API with opt-in.
- Tests: `python -m pytest -q` (all pass; count with `-q`) and `node --test demo/engine.test.js` (10).
- Leads from a Claude cloud session: `python scripts/cloud_leads.py fetch`, then `run --all`, then
  `python -m clinicleads shortlist`. It needs only the Overture Maps storage host, which the default
  network already allows. Clinic websites cannot be read from a cloud session, so e-mails found only
  on websites need the tablet (`python -m clinicleads find CITY`). Hand lead files to the owner as
  files; never commit them.
- The demo is published as the artifact "Clinic Front Desk"
  (https://claude.ai/artifact/Pk8LMPRGUZnJUJR86wxwjS). To update it, publish `demo/index.html` with
  `demo/engine.js` to that URL; do not create a second page.
- The owner's overview of every demo is the artifact "Clinic Growth Demo Room"
  (https://claude.ai/artifact/NSDG1RYKT2VDGGS4CbsriZ). Rebuild with `python scripts/build_hub.py OUT_DIR
  [LEADS_DIR]` (from `demo/hub-template.html` and the real code) and republish OUT_DIR/index.html with
  the brochure images and PDFs as files, to that URL. After changing e-mail texts, patient messages or
  the brochure, rebuild and republish it so the page never shows old wording.
- Sending hours (owner, 18-19 Dec 2026), in the clinic's own time zone: about 72% of the day's e-mails 9:00-17:00
  (core_share), follow-ups and leftovers 7:00-9:00 and 17:00-20:00, never at night; India robot Monday to Saturday,
  world robot Monday to Friday; daily totals unchanged. Don't change it without the owner.
