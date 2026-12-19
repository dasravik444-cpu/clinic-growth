"""The robot's timetable, the commands' helpers, and the files a fresh tablet starts from."""
from __future__ import annotations

import re
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from outreach_helpers import Clock, FakeMailbox, box, engine, make_leads

from clinicreach import cli, robot
from clinicreach import settings as S
from clinicreach.outreach import config as C
from clinicreach.outreach.store import Store

ROOT = Path(__file__).resolve().parent.parent.parent
IST = ZoneInfo("Asia/Kolkata")


def ts(text: str) -> float:
    return datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=IST).timestamp()


def test_jobs_come_due_once_and_a_missed_one_is_caught_up_within_its_time():
    leads, emails = robot.JOBS["leads"], robot.JOBS["emails"]
    assert robot.due_slot(leads, {}, ts("2026-11-11 18:29"), None) is None            # evening: after clinic hours
    slot = robot.due_slot(leads, {}, ts("2026-11-11 18:31"), None)
    assert slot == ts("2026-11-11 18:30")
    assert robot.due_slot(leads, {}, ts("2026-11-11 19:30"), slot) is None           # done for today
    assert robot.due_slot(leads, {}, ts("2026-11-12 00:00"), None) == slot            # tablet was off: still that day's
    assert robot.due_slot(leads, {}, ts("2026-11-12 01:30"), None) is None            # too late: tomorrow evening
    assert robot.due_slot(emails, {}, ts("2026-11-11 10:40"), ts("2026-11-11 09:35")) == ts("2026-11-11 10:35")
    assert robot.due_slot(emails, {}, ts("2026-11-11 10:25"), ts("2026-11-11 09:35")) is None
    assert robot.next_slot(emails, {}, ts("2026-11-11 23:50")) == ts("2026-11-12 00:35")
    assert robot.due_slot(leads, {"ROBOT_LEADS_TIME": "21:15"}, ts("2026-11-11 21:16"), None) == ts("2026-11-11 21:15")


def test_emails_come_before_the_other_jobs_and_a_switched_off_job_never_runs():
    now = ts("2026-11-11 08:36")
    assert robot.pick_due(now, {}, {})[0].name == "emails"
    done = {"jobs": {"emails": {"slot": ts("2026-11-11 08:35")}}}
    assert robot.pick_due(now, done, {})[0].name == "digest"                     # the 8:00 morning summary
    done["jobs"]["digest"] = {"slot": ts("2026-11-11 08:00")}
    assert robot.pick_due(now, done, {})[0].name == "clinics"
    done["jobs"]["clinics"] = {"slot": ts("2026-11-11 08:20")}
    assert robot.pick_due(now, done, {})[0].name == "update"
    assert robot.pick_due(now, done, {"ROBOT_AUTO_UPDATE": "no", "ROBOT_BACKUP": "no", "ROBOT_LEADS": "no"}) is None


def test_no_email_run_is_started_while_every_market_sleeps(monkeypatch, tmp_path):
    monkeypatch.setattr(S, "load", lambda *a, **k: {"MARKETS": "us,gb", "ROBOT": "intl"})
    assert robot.office_hours_somewhere(ts("2026-11-11 21:00"))          # 15:30 in London, 10:30 in New York
    assert not robot.office_hours_somewhere(ts("2026-11-11 11:00"))      # 21:30 in Los Angeles, 5:30 in London
    assert not robot.office_hours_somewhere(ts("2026-11-14 21:00"))      # a Saturday


def test_cities_are_searched_market_by_market_and_one_under_way_is_finished_first(tmp_path, monkeypatch):
    monkeypatch.setenv("WR_DATA_DIR", str(tmp_path))
    order = cli.city_order(["in", "gb", "us"])
    assert order[:4] == [("in", "kolkata"), ("gb", "london"), ("us", "washington-dc"), ("in", "new-delhi")]
    assert len(order) == 19 + 16 + 31                                   # India, UK, US cities (17 Dec 2026: +8 UK, +15 US)
    assert cli.next_cities(["in", "gb"], 2) == [("in", "kolkata"), ("gb", "london")]
    (tmp_path / "in-kolkata.sqlite").write_bytes(b"")                  # searched before (and nothing open)
    assert cli.next_cities(["in", "gb"], 1) == [("gb", "london")]


def test_status_and_report_read_the_memory(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("WR_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(S, "load", lambda *a, **k: {"MAILBOX_1": "gmail", "MAILBOX_1_ADDRESS": "sender1@gmail.com",
                                                    "MAILBOX_1_PASSWORD": "x", "MARKETS": "us", "LIVE": "yes"})
    clock = Clock()
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    store = Store(str(tmp_path / "outreach.sqlite"))
    engine(store, clock, [box(1)], {mb.address: mb}, leads=make_leads(30), max_emails=5).run()
    from clinicreach.mail.base import InboxEvent

    mb.inbox.append(InboxEvent("reply", mb.to()[0], "positive", "Yes, send it"))
    clock.sleep(600)
    engine(store, clock, [box(1)], {mb.address: mb}, leads=make_leads(30), max_emails=0).run()
    store.close()
    text = cli.status_text(clock.now())
    assert "LIVE" in text and "sender1@gmail.com (gmail): warm-up day-step 1 of 9, today 6 of 50" in text      # 5 first e-mails + the overview that went back
    assert "5 businesses written to" in text and "interested 1" in text
    data = cli.report_data(Store(str(tmp_path / "outreach.sqlite")), 14, "America/New_York", clock.now())
    assert data["total"]["first"] == 5 and data["total"]["positive"] == 1 and len(data["replies"]) == 1
    assert cli.cmd_report(cli.build_parser().parse_args(["report"])) == 0
    out = capsys.readouterr().out
    assert "Interested - answer these first (1)" in out and "20.0% interested" in out


def test_the_shipped_files_are_consistent():
    for sh in sorted((ROOT / "android").glob("*.sh")) + sorted((ROOT / "server").glob("*.sh")) + [ROOT / "scripts" / "run.sh"]:
        assert subprocess.run(["bash", "-n", str(sh)]).returncode == 0, sh
    o = C.load(ROOT / "config" / "outreach.toml")
    assert o["ramp"]["gmail"][:3] == [50, 100, 200] and o["ramp"]["gmail"][-1] == 500 and o["mode"] == "dry-run"
    example = S.read_file(ROOT / "settings-example.txt")
    assert example["LIVE"] == "no" and example["MARKETS"] == "in" and "MAILBOX_1_PASSWORD" not in example
    assert "SENDER_BUSINESS" not in example           # the owner types their own business name
    assert o["email"]["exclude_categories"] == ["hospital"] and o["email"]["day_tz"] == "Asia/Kolkata"
    assert S.mailboxes(example) == []                 # slots left empty are simply not there
    filled = {**example, **{f"MAILBOX_{i}_ADDRESS": f"m{i}@x.com" for i in (1, 2, 4, 5)}}
    boxes = S.mailboxes(filled)                       # 3 Gmail + 2 Outlook slots; number 3 left empty
    assert [(b.index, b.kind) for b in boxes] == [(1, "gmail"), (2, "gmail"), (4, "outlook"), (5, "outlook")]
    assert all(b.problem() for b in boxes)            # ... and each still needs its password / sign-in
    codes = ("in", "us", "gb", "ca", "au", "nz", "ie", "ae", "sg")
    for code in codes:
        m = C.load_market(code)
        assert len(m.cities) == len(C.fleet(code)) and len({p for p in m.cities}) == len(m.cities)   # prefixes unique
    prefixes = [p for code in codes for p in C.load_market(code).cities]
    assert len(prefixes) == len(set(prefixes))
    # nothing personal in the repository: no phone number, no address, no password
    text = (ROOT / "settings-example.txt").read_text() + (ROOT / "marketing" / "brochure.json").read_text()
    assert not re.search(r"\+91[\s\d]{8,}|@gmail\.com", text)
    assert (ROOT / "marketing" / "brochure.pdf").read_bytes().startswith(b"%PDF")
    india = (ROOT / "marketing" / "brochure.json").read_text().lower()
    assert "review" not in india.replace("review visit", "").replace("no review service", "").replace("for reviews", "")
    assert "never medical advice" in india and "website" in india


def test_each_market_gets_its_own_overview_and_cg_pdf_takes_the_owner_s_copies(tmp_path, monkeypatch):
    from clinicreach.outreach.engine import overview_pdf

    down = tmp_path / "Download"
    down.mkdir()
    monkeypatch.setenv("WR_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("DOWNLOAD_DIR", str(down))
    o = C.load(ROOT / "config" / "outreach.toml")
    assert overview_pdf(o, "in") == ROOT / "marketing" / "brochure.pdf"            # India: no review service
    assert overview_pdf(o, "gb") == ROOT / "marketing" / "brochure-intl.pdf"
    india, intl = (ROOT / "marketing" / "brochure.pdf").read_bytes(), (ROOT / "marketing" / "brochure-intl.pdf").read_bytes()
    assert b"CG-IN-" in india and b"CG-INT-" in intl
    def both() -> int:                    # cg pdf takes the India edition, cgw pdf the international one
        codes = []
        for robot in ("india", "intl"):
            monkeypatch.setenv("CG_ROBOT", robot)
            codes.append(cli.cmd_pdf(None))
        return max(codes)

    assert cli.cmd_pdf(None) == 1
    (down / "Aurenflow-clinics-overview.pdf").write_bytes(b"%PDF-1.4 india")
    (down / "Aurenflow-clinics-international.pdf").write_bytes(b"%PDF-1.4 intl")
    assert both() == 0
    assert overview_pdf(o, "in").read_bytes() == b"%PDF-1.4 india"
    assert overview_pdf(o, "us").read_bytes() == b"%PDF-1.4 intl"
    # a new version has a new name; it wins even when the old copy is touched later
    import os, time
    (down / "Aurenflow-Clinics-India-v2.pdf").write_bytes(b"%PDF-1.4 india v2")
    (down / "Aurenflow-Clinics-International-v2.pdf").write_bytes(b"%PDF-1.4 intl v2")
    later = time.time() + 60
    os.utime(down / "Aurenflow-clinics-overview.pdf", (later, later))
    assert both() == 0
    assert overview_pdf(o, "in").read_bytes() == b"%PDF-1.4 india v2"
    assert overview_pdf(o, "gb").read_bytes() == b"%PDF-1.4 intl v2"
    # the world robot's cgw pdf leaves the India edition alone, and the other way round
    (down / "Aurenflow-Clinics-International-Ads-v3.pdf").write_bytes(b"%PDF-1.4 intl ads v3")
    (down / "Aurenflow-Clinics-India-v3.pdf").write_bytes(b"%PDF-1.4 india v3")
    monkeypatch.setenv("CG_ROBOT", "intl")
    assert cli.cmd_pdf(None) == 0
    assert overview_pdf(o, "us").read_bytes() == b"%PDF-1.4 intl ads v3"
    assert overview_pdf(o, "in").read_bytes() == b"%PDF-1.4 india v2"


def test_cg_import_puts_each_lead_into_its_market_tab(tmp_path, monkeypatch):
    import csv as _csv

    from helpers import FakeSheetsSession
    from leadgen.sheets import LEAD_COLUMNS, SheetsClient

    def row(lid, name, email="", phone="+91 98300 00001", key=None):
        return {"Lead ID": lid, "Business Name": name, "Category": "Dental clinic", "Emails": email, "Phones": phone,
                "Key": key or f"ov:{lid}", "Status": ""}
    path = tmp_path / "clinic-leads-test.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = _csv.DictWriter(fh, fieldnames=LEAD_COLUMNS)
        w.writeheader()
        for r in (row("CCU-1", "Smile Dental", "hello@smiledental.in"), row("DEL-7", "Delhi Dental Care"),
                  row("CCU-2", "Clove Dental Salt Lake"), row("LON-3", "Harley Smile Ltd", phone="+44 20 7946 0000"),
                  row("XYZ-1", "Nowhere Clinic"), row("CCU-4", "No Contact Clinic", phone="")):
            w.writerow({c: r.get(c, "") for c in LEAD_COLUMNS})
    session = FakeSheetsSession()
    stats = cli.import_files([path], client_factory=lambda: SheetsClient("sheet-id", session=session))
    assert stats["unknown city"] == 1 and stats["rows read"] == 6
    india = [r[2] for r in session.tabs["Clinics IN"]["rows"][1:]]
    assert india == ["Smile Dental", "Delhi Dental Care"]                       # the chain and the empty one left out
    assert [r[2] for r in session.tabs["Clinics GB"]["rows"][1:]] == ["Harley Smile Ltd"]
    again = cli.import_files([path], client_factory=lambda: SheetsClient("sheet-id", session=session))
    assert again["Clinics IN"]["already in the sheet"] == 2                     # importing twice adds nothing
    world = FakeSheetsSession()                                                 # cgw import: only its countries
    mine = cli.import_files([path], client_factory=lambda: SheetsClient("sheet-id", session=world), robot="intl")
    assert "Clinics IN" not in world.tabs and mine["left out: the other robot's countries"] == 4
    assert [r[2] for r in world.tabs["Clinics GB"]["rows"][1:]] == ["Harley Smile Ltd"]
    monkeypatch.setenv("DOWNLOAD_DIR", str(tmp_path))
    assert cli.download_files("clinic-leads*.csv") == [path]


def test_cg_check_asks_for_a_postal_address_only_where_the_law_does(monkeypatch, capsys):
    monkeypatch.setattr(S, "load", lambda *a, **k: {"MARKETS": "in", "SENDER_NAME": "A", "SENDER_BUSINESS": "B"})
    cli.cmd_check(None)
    assert "postal address" not in capsys.readouterr().out
    monkeypatch.setattr(S, "load", lambda *a, **k: {"MARKETS": "in,us", "SENDER_NAME": "A", "SENDER_BUSINESS": "B",
                                                     "ROBOT": "intl"})
    cli.cmd_check(None)
    out = capsys.readouterr().out
    assert "[!!] postal address missing (POSTAL_ADDRESS): the law in United States" in out
    assert "in is worked by the India robot (cg), not this one" in out


def test_cg_set_writes_one_setting_in_place(tmp_path, monkeypatch, capsys):
    import argparse

    monkeypatch.setattr(cli, "ROOT", tmp_path)
    (tmp_path / "settings.txt").write_text("SENDER_NAME=Ravi\n# Optional\nNOTIFY_EMAIL=\nLIVE=no\n")
    assert cli.cmd_set(argparse.Namespace(key="notify_email", value=["owner@example.org"])) == 0
    assert cli.cmd_set(argparse.Namespace(key="LIVE", value=["yes"])) == 0
    assert (tmp_path / "settings.txt").read_text() == "SENDER_NAME=Ravi\n# Optional\nNOTIFY_EMAIL=owner@example.org\nLIVE=yes\n"
    assert "sent on to this address" in capsys.readouterr().out
    assert cli.cmd_set(argparse.Namespace(key="MAILBOX_1_PASSWORD", value=["x"])) == 2      # secrets: only in the editor


def test_installing_the_world_robot_never_replaces_the_cg_command():
    """setup.sh intl makes cgw; the India robot's cg must keep pointing at the India robot (29 Nov 2026 bug)."""
    text = (ROOT / "android" / "setup.sh").read_text()
    assert '"$PREFIX/bin/cg"' not in text and 'mv -f "$PREFIX/bin/.$CMD.new" "$PREFIX/bin/$CMD"' in text


def test_the_owner_is_told_once_when_a_job_keeps_failing(tmp_path, monkeypatch):
    """The owner, 30 Nov 2026: be told when the outreach stops (Termux closed, network, an error)."""
    from clinicreach import robot as R

    monkeypatch.setenv("WR_DATA_DIR", str(tmp_path))
    calls, mails = [], []

    def http(url, data=None, timeout=10):
        calls.append((url, data))
        return 200

    settings = {"HEALTHCHECK_URL": "https://hc-ping.example/abc", "NOTIFY_EMAIL": "owner@example.org"}
    st: dict = {}
    job = R.JOBS["emails"]
    mail = lambda s, subject, body: mails.append((subject, body)) or True   # noqa: E731
    R.check_failures(job, "failed (exit code 1)", st, settings, http=http, mail=mail)
    assert calls == [] and mails == []                                  # once can be a hiccup
    R.check_failures(job, "failed: no internet connection", st, settings, http=http, mail=mail)
    assert [c[0] for c in calls] == ["https://hc-ping.example/abc/fail"] and len(mails) == 1
    assert "e-mail run" in mails[0][0] and "failed: no internet connection" in mails[0][1] and "cg log" in mails[0][1]
    R.check_failures(job, "failed (exit code 1)", st, settings, http=http, mail=mail)
    assert len(mails) == 1                                              # told once, not every hour
    R.check_failures(job, "ok", st, settings, http=http, mail=mail)
    R.check_failures(job, "ok, with a problem to look at (cg log)", st, settings, http=http, mail=mail)
    R.check_failures(job, "ok, with a problem to look at (cg log)", st, settings, http=http, mail=mail)
    assert len(mails) == 2                                              # works again, then a new problem: told again


# ---- the world robot: three e-mails in three days, two lead searches a day, a sign of life in the Sheet ----------
def test_the_world_robot_writes_three_days_in_a_row_and_india_keeps_its_own_rhythm():
    intl = C.load(ROOT / "config" / "outreach.toml", settings={"ROBOT": "intl", "MARKETS": "us,gb"})
    india = C.load(ROOT / "config" / "outreach.toml", settings={"ROBOT": "india", "MARKETS": "in"})
    assert intl["email"]["follow_up_days"] == [4, 9]           # relaunch, owner 11 Dec 2026
    assert india["email"]["follow_up_days"] == [4, 9]


def test_the_world_robot_searches_twice_a_day_while_no_office_of_its_countries_is_open():
    leads, hunt = robot.JOBS["leads"], robot.JOBS["hunt"]
    assert robot.job_times(leads, {"ROBOT": "intl"}) == ("07:15", "11:00")
    assert robot.job_times(hunt, {"ROBOT": "intl"}) == ("13:20",)
    assert robot.job_times(leads, {"ROBOT": "india"}) == leads.times              # India unchanged
    assert robot.job_times(leads, {"ROBOT": "intl", "ROBOT_LEADS_TIME": "06:00, 12:00"}) == ("06:00", "12:00")
    day = robot.slots(leads, {"ROBOT": "intl"}, ts("2026-12-01 09:00"))
    assert sum(1 for s in day if ts("2026-12-01 00:00") <= s < ts("2026-12-02 00:00")) == 2


def test_the_robot_s_sign_of_life_goes_into_one_row_per_robot():
    from helpers import FakeSheetsSession
    from leadgen.sheets import SheetsClient

    from clinicreach import health

    session = FakeSheetsSession()
    client = SheetsClient("sheet-id", session=session)
    st = {"current": "emails", "jobs": {"emails": {"finished": ts("2026-12-01 21:00"), "result": "ok"}}}
    assert health.report(st, {"ROBOT": "intl", "WR_SHEET_ID": "x"}, now=ts("2026-12-01 21:05"), client=client)
    assert health.report(st, {"ROBOT": "intl", "WR_SHEET_ID": "x"}, now=ts("2026-12-01 21:15"), client=client)
    assert health.report(st, {"ROBOT": "india", "ROBOT_HEALTH": "yes", "WR_SHEET_ID": "x"}, now=ts("2026-12-01 21:16"),
                         client=client)
    rows = session.tabs["Robot Health"]["rows"]
    assert rows[0] == health.HEADERS and [r[0] for r in rows[1:]] == ["World (cgw)", "India (cg)"]
    assert int(rows[1][2]) == int(ts("2026-12-01 21:15")) and rows[1][4] == "emails" and "ok" in rows[1][5]
    # the India robot writes its row too (owner, 30 Nov 2026); ROBOT_HEALTH=no switches it off
    assert not health.report(st, {"ROBOT": "india", "ROBOT_HEALTH": "no", "WR_SHEET_ID": "x"}, client=client)


def test_the_watchdog_script_warns_on_silence_and_leaves_a_robot_switched_off_by_hand_alone():
    text = (ROOT / "scripts" / "robot_watchdog.gs").read_text()
    assert "everyMinutes(15)" in text and "SILENT_MINUTES = 45" in text and "'off:'" in text
    assert "Robot Health" in text and "@gmail.com';" in text and "your.address@gmail.com" in text   # no real address


def test_the_morning_summary_counts_the_last_24_hours(tmp_path):
    from clinicreach import digest
    from clinicreach.outreach.store import Store

    store = Store(str(tmp_path / "o.sqlite"))
    now = ts("2026-12-02 08:00")
    rows = [("a@x.com", 1, "sent", now - 3600), ("b@x.com", 1, "sent", now - 7200), ("c@x.com", 2, "sent", now - 600),
            ("d@x.com", 1, "sent", now - 90000), ("b@x.com", 1, "bounced", now - 3000), ("e@x.com", 1, "invalid", now - 50)]
    for email, step, status, at in rows:
        store.conn.execute("INSERT INTO sends(email,lead_key,mailbox,step,sent_at,day,status) VALUES(?,?,?,?,?,?,?)",
                           (email, "k-" + email, "sender2@gmail.com", step, at, "2026-12-01", status))
    for kind, at in (("positive", now - 100), ("negative", now - 200), ("auto", now - 300), ("positive", now - 90000)):
        store.conn.execute("INSERT INTO replies(email,lead_key,mailbox,kind,received_at) VALUES(?,?,?,?,?)",
                           ("a@x.com", "k", "sender2@gmail.com", kind, at))
    store.conn.commit()
    n = digest.numbers(store, now - digest.DAY, now)
    assert (n["sent"], n["first"], n["followups"], n["bounced"], n["refused"], n["delivered"]) == (3, 2, 1, 1, 1, 2)
    assert (n["replies"], n["positive"], n["negative"]) == (2, 1, 1)                 # the out-of-office not counted
    settings = {"ROBOT": "intl", "MAILBOX_1": "gmail", "MAILBOX_1_ADDRESS": "sender2@gmail.com",
                "MAILBOX_1_PASSWORD": "x" * 16}
    subject, body = digest.build(store, settings, now)
    assert subject == "Clinic Growth World daily: 3 sent, 2 replies, 1 interested"
    assert "Delivered:            2 (67%)" in body and "sender2@gmail.com: 3 sent" in body
    assert digest.recipient({"NOTIFY_EMAIL": "me@x.com"}) == "me@x.com"
    assert digest.recipient({"NOTIFY_EMAIL": "me@x.com", "DIGEST_EMAIL": "boss@x.com"}) == "boss@x.com"
    assert robot.command(robot.JOBS["digest"], {})[-2:] == ["digest", "--robot"] and robot.JOBS["digest"].times == ("08:00",)


def test_the_alarm_says_in_plain_words_that_gmail_stopped_the_mailbox(tmp_path, monkeypatch):
    monkeypatch.setenv("WR_DATA_DIR", str(tmp_path))
    robot.log("note: das.example@gmail.com: SENDING PAUSED until tomorrow - 550 5.4.5 Daily user sending limit exceeded")
    mails = []
    st: dict = {}
    for _ in range(2):
        robot.check_failures(robot.JOBS["emails"], "ok, with a problem to look at (cg log)", st, {},
                             http=lambda *a, **k: 200, mail=lambda s, subj, body: mails.append(body) or True)
    assert len(mails) == 1 and "WHY: Gmail stopped this mailbox for about a day" in mails[0]


def test_the_morning_summary_goes_into_the_sheet_one_row_per_robot_per_day_and_the_script_mails_it():
    """6 Dec 2026: the summaries sent from the robots' own Gmails reached the owner's spam. Each one is also written
    into the Sheet's Daily Summary tab; the script in the Sheet mails new rows from Google's own mail service."""
    from helpers import FakeSheetsSession
    from leadgen.sheets import SheetsClient

    from clinicreach import digest

    session = FakeSheetsSession()
    client = SheetsClient("sheet-id", session=session)
    india, world = {"ROBOT": "india", "WR_SHEET_ID": "x"}, {"ROBOT": "intl", "WR_SHEET_ID": "x"}
    assert digest.to_sheet(india, "India daily: 6 sent", "body a", client=client, now=ts("2026-12-06 08:00"))
    assert digest.to_sheet(world, "World daily: 9 sent", "body b", client=client, now=ts("2026-12-06 08:00"))
    assert digest.to_sheet(india, "India daily: 7 sent", "body c", client=client, now=ts("2026-12-06 09:10"))
    assert digest.to_sheet(india, "India daily: 2 sent", "body d", client=client, now=ts("2026-12-07 08:00"))
    rows = session.tabs["Daily Summary"]["rows"]
    assert rows[0] == digest.HEADERS
    assert [(r[0], r[1], r[2]) for r in rows[1:]] == [("2026-12-06", "India (cg)", "India daily: 7 sent"),
                                                      ("2026-12-06", "World (cgw)", "World daily: 9 sent"),
                                                      ("2026-12-07", "India (cg)", "India daily: 2 sent")]
    text = (ROOT / "scripts" / "robot_watchdog.gs").read_text()
    assert "function mailSummaries" in text and "'Daily Summary'" in text and "mailSummaries();" in text


def test_yesterdays_summary_is_in_the_sheet_before_8_and_the_script_mails_it_at_8_sharp(tmp_path):
    """Owner, 6 Dec 2026: "the report should reach at 8 a.m. dot", the review of the previous day."""
    from helpers import FakeSheetsSession
    from leadgen.sheets import SheetsClient

    from clinicreach import digest
    from clinicreach.outreach.store import Store

    store = Store(str(tmp_path / "o.sqlite"))
    for email, at in (("a@x.com", ts("2026-12-05 10:00")), ("b@x.com", ts("2026-12-05 23:30")),
                      ("c@x.com", ts("2026-12-06 07:00")), ("d@x.com", ts("2026-12-04 22:00"))):
        store.conn.execute("INSERT INTO sends(email,lead_key,mailbox,step,sent_at,day,status) VALUES(?,?,?,?,?,?,?)",
                           (email, "k-" + email, "s@gmail.com", 1, at, "", "sent"))
    store.conn.commit()
    world = {"ROBOT": "intl", "WR_SHEET_ID": "x"}
    subject, body = digest.build(store, world, ts("2026-12-06 07:30"), previous_day=True)
    assert subject.startswith("Clinic Growth World daily: 2 sent") and "yesterday, Sat 05 Dec 2026" in body

    session = FakeSheetsSession()
    client = SheetsClient("sheet-id", session=session)
    assert digest.prepare(world, ts("2026-12-06 07:00"), store=store, client=client) == ""        # too early
    assert digest.prepare(world, ts("2026-12-06 07:30"), store=store, client=client) == "2026-12-06"
    rows = session.tabs["Daily Summary"]["rows"]
    assert rows[0] == digest.HEADERS and rows[1][6] == "08:00" and rows[1][2] == subject
    # the robot's own 8:00 run leaves that row alone; a mailed row is never written again
    assert digest.to_sheet(world, "other", "b", client=client, now=ts("2026-12-06 08:00"), only_new=True)
    assert session.tabs["Daily Summary"]["rows"][1][2] == subject
    session.tabs["Daily Summary"]["rows"][1][5] = "2026-12-06T02:30:00Z"
    assert digest.to_sheet(world, "again", "b", client=client, now=ts("2026-12-06 09:00"))
    assert session.tabs["Daily Summary"]["rows"][1][2] == subject

    text = (ROOT / "scripts" / "robot_watchdog.gs").read_text()
    assert "newTrigger('summariesOnTime').timeBased().everyMinutes(1)" in text
    assert "t.hm < sendAt" in text and "function mailMissingSummaries" in text
