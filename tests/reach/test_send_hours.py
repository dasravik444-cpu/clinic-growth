"""When e-mails go out, in each clinic's own time zone (worked out from its city, India time converted, summer time
included). The owner, 18 Dec 2026: 9 AM to 5 PM at the clinic. The owner, 19 Dec 2026: most of the day's e-mails
(core_share, about 72%) in that 9-to-5, follow-ups and what is left over in the hours just around it (7:00-9:00 and
17:00-20:00), never at night or on its days off; the day's totals stay the same. The India robot (cg) also sends on
Saturdays, the world robot (cgw) Monday to Friday."""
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


def phase(tmp_path, tz: str, when_ist: str, days=None, country: str = "US") -> str:
    o = outreach_config(email={"days": days}) if days else None
    eng = engine(Store(str(tmp_path / "o.sqlite")), Clock(), [box(1)], {}, leads=[], o=o)
    return eng._phase_at(tz, country, ist(when_ist))


def test_both_robots_hours_and_days():
    for e in (C.DEFAULTS["email"], C.load(robot="india")["email"], C.load(robot="intl")["email"]):
        assert (e["window_start"], e["window_end"], e["edge_start"], e["edge_end"]) == ("09:00", "17:00", "07:00", "20:00")
        assert e["core_share"] == 0.72
    assert C.load(robot="india")["email"]["days"] == INDIA_DAYS
    assert C.load(robot="intl")["email"]["days"] == ["mon", "tue", "wed", "thu", "fri"]
    w = C.edge_weight(C.DEFAULTS["email"])
    assert abs(8 / (8 + 5 * w) - 0.72) < 1e-9                    # a whole day: 72% inside the 9-to-5


def test_an_indian_clinic_in_india_time_monday_to_saturday(tmp_path):
    kol = "Asia/Kolkata"
    assert phase(tmp_path, kol, "2026-12-18 06:59", INDIA_DAYS, "IN") == ""
    assert phase(tmp_path, kol, "2026-12-18 07:00", INDIA_DAYS, "IN") == "edge"
    assert phase(tmp_path, kol, "2026-12-18 09:00", INDIA_DAYS, "IN") == "core"
    assert phase(tmp_path, kol, "2026-12-18 16:59", INDIA_DAYS, "IN") == "core"
    assert phase(tmp_path, kol, "2026-12-18 17:00", INDIA_DAYS, "IN") == "edge"
    assert phase(tmp_path, kol, "2026-12-18 20:00", INDIA_DAYS, "IN") == ""
    assert phase(tmp_path, kol, "2026-12-19 11:00", INDIA_DAYS, "IN") == "core"           # Saturday
    assert phase(tmp_path, kol, "2026-12-20 11:00", INDIA_DAYS, "IN") == ""               # Sunday


def test_abroad_the_hours_follow_the_clinic_s_clock_and_summer_time(tmp_path):
    ny, london, la = "America/New_York", "Europe/London", "America/Los_Angeles"
    assert phase(tmp_path, ny, "2026-12-18 17:29") == ""          # 06:59 in New York (winter, UTC-5)
    assert phase(tmp_path, ny, "2026-12-18 17:30") == "edge"
    assert phase(tmp_path, ny, "2026-12-18 19:30") == "core"
    assert phase(tmp_path, ny, "2026-12-19 03:29") == "core"      # Saturday in India, Friday 16:59 in New York
    assert phase(tmp_path, ny, "2026-12-19 06:30") == ""          # 20:00 there
    assert phase(tmp_path, ny, "2026-12-19 20:00") == ""          # Saturday 09:30 there: weekend
    assert phase(tmp_path, ny, "2027-03-12 19:00") == "edge"      # Friday 08:30 EST
    assert phase(tmp_path, ny, "2027-03-15 19:00") == "core"      # Monday 09:30 EDT (clocks moved on 14 March)
    assert phase(tmp_path, london, "2027-03-26 13:45", country="GB") == "edge"   # 08:15 GMT
    assert phase(tmp_path, london, "2027-03-29 13:45", country="GB") == "core"   # 09:15 BST (clocks moved on 28 March)
    assert phase(tmp_path, la, "2026-12-18 22:30") == "core"      # 09:00 in Los Angeles
    assert phase(tmp_path, la, "2026-12-19 06:30") == "edge"      # 17:00
    assert phase(tmp_path, "Australia/Adelaide", "2026-12-18 04:00", country="AU") == "core"   # 09:00 (UTC+10:30)
    assert phase(tmp_path, "Australia/Adelaide", "2026-12-18 03:59", country="AU") == "edge"


def test_two_weeks_of_hourly_runs_most_in_the_9_to_5_none_at_night(tmp_path):
    clock = Clock()
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    zones = {"nyc": "America/New_York", "lax": "America/Los_Angeles", "chi": "America/Chicago"}
    leads = [ld for p, tz in zones.items() for ld in make_leads(40, prefix=p.upper(), tz=tz)]
    t = ist("2026-12-14 00:35")                     # the tablet's runs at :35 India time, every hour
    while t < ist("2026-12-27 00:00"):
        clock.t = t
        engine(store, clock, [box(1)], {mb.address: mb}, leads=leads).run()
        t += 3600
    assert mb.sent
    core = 0
    for when, msg in mb.sent:
        local = datetime.fromtimestamp(when, ZoneInfo(zones[str(msg["To"]).split("@")[1][:3]]))
        m = local.hour * 60 + local.minute
        assert local.weekday() < 5 and 7 * 60 <= m < 20 * 60, local
        core += 9 * 60 <= m < 17 * 60
    assert 0.6 <= core / len(mb.sent) <= 0.85, core / len(mb.sent)
    assert len(mb.sent) > len({str(m["To"]) for _, m in mb.sent})     # follow-ups went out too
