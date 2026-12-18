"""The owner, 18 Dec 2026: every e-mail goes out between 9 AM and 5 PM at the clinic, in its own time zone (worked out
from its city, India time converted, summer time included); one due outside those hours waits for the next ones. The
India robot (cg) also sends on Saturdays, the world robot (cgw) Monday to Friday."""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from outreach_helpers import Clock, FakeMailbox, box, engine, make_leads, outreach_config

from clinicreach.outreach import config as C
from clinicreach.outreach.store import Store

IST = ZoneInfo("Asia/Kolkata")
INDIA_DAYS = ["mon", "tue", "wed", "thu", "fri", "sat"]


def ist(text: str) -> float:
    return datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=IST).timestamp()


def open_at(tmp_path, tz: str, when_ist: str, days=None, country: str = "US") -> bool:
    o = outreach_config(email={"days": days}) if days else None
    eng = engine(Store(str(tmp_path / "o.sqlite")), Clock(), [box(1)], {}, leads=[], o=o)
    lead = make_leads(1, prefix="X", tz=tz, country=country)[0]
    return eng._open_for(lead, ist(when_ist))


def test_both_robots_send_9_to_5_india_on_saturdays_too():
    assert (C.DEFAULTS["email"]["window_start"], C.DEFAULTS["email"]["window_end"]) == ("09:00", "17:00")
    india, world = C.load(robot="india"), C.load(robot="intl")
    for o in (india, world):
        assert (o["email"]["window_start"], o["email"]["window_end"]) == ("09:00", "17:00")
    assert india["email"]["days"] == INDIA_DAYS
    assert world["email"]["days"] == ["mon", "tue", "wed", "thu", "fri"]


def test_an_indian_clinic_gets_e_mails_9_to_5_india_time_monday_to_saturday(tmp_path):
    kol = "Asia/Kolkata"
    assert not open_at(tmp_path, kol, "2026-12-18 08:59", INDIA_DAYS, "IN")
    assert open_at(tmp_path, kol, "2026-12-18 09:00", INDIA_DAYS, "IN")
    assert open_at(tmp_path, kol, "2026-12-18 16:59", INDIA_DAYS, "IN")
    assert not open_at(tmp_path, kol, "2026-12-18 17:00", INDIA_DAYS, "IN")
    assert open_at(tmp_path, kol, "2026-12-19 11:00", INDIA_DAYS, "IN")          # Saturday
    assert not open_at(tmp_path, kol, "2026-12-20 11:00", INDIA_DAYS, "IN")      # Sunday


def test_abroad_the_india_hours_follow_the_clinic_s_clock_and_summer_time(tmp_path):
    ny, london, la = "America/New_York", "Europe/London", "America/Los_Angeles"
    assert not open_at(tmp_path, ny, "2026-12-18 19:29")      # 08:59 in New York (winter, UTC-5)
    assert open_at(tmp_path, ny, "2026-12-18 19:30")
    assert open_at(tmp_path, ny, "2026-12-19 03:29")          # Saturday in India, Friday 16:59 in New York
    assert not open_at(tmp_path, ny, "2026-12-19 03:30")
    assert not open_at(tmp_path, ny, "2026-12-19 20:00")      # Saturday 09:30 there: weekend
    assert not open_at(tmp_path, ny, "2027-03-12 19:00")      # Friday 08:30 EST
    assert open_at(tmp_path, ny, "2027-03-15 19:00")          # Monday 09:30 EDT (clocks moved on 14 March)
    assert not open_at(tmp_path, london, "2027-03-26 13:45", country="GB")   # 08:15 GMT
    assert open_at(tmp_path, london, "2027-03-29 13:45", country="GB")       # 09:15 BST (clocks moved on 28 March)
    assert open_at(tmp_path, la, "2026-12-18 22:30")          # 09:00 in Los Angeles
    assert not open_at(tmp_path, la, "2026-12-19 06:30")      # 17:00
    assert open_at(tmp_path, "Australia/Adelaide", "2026-12-18 04:00", country="AU")   # 09:00 (UTC+10:30)
    assert not open_at(tmp_path, "Australia/Adelaide", "2026-12-18 03:59", country="AU")


def test_two_weeks_of_hourly_runs_send_only_in_each_clinic_s_hours_and_follow_ups_wait(tmp_path):
    clock = Clock()
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    zones = {"nyc": "America/New_York", "lax": "America/Los_Angeles", "chi": "America/Chicago"}
    leads = [ld for p, tz in zones.items() for ld in make_leads(15, prefix=p.upper(), tz=tz)]
    t = ist("2026-12-14 00:35")                     # the tablet's runs at :35 India time, every hour
    while t < ist("2026-12-27 00:00"):
        clock.t = t
        engine(store, clock, [box(1)], {mb.address: mb}, leads=leads).run()
        t += 3600
    assert mb.sent
    for when, msg in mb.sent:
        local = datetime.fromtimestamp(when, ZoneInfo(zones[str(msg["To"]).split("@")[1][:3]]))
        assert local.weekday() < 5, local
        assert 9 * 60 <= local.hour * 60 + local.minute < 17 * 60, local
    assert len(mb.sent) > len({str(m["To"]) for _, m in mb.sent})     # follow-ups went out, inside the hours too
