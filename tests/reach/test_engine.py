"""The sending engine: warm-up, turns between mailboxes, follow-ups, replies, bounces, brakes, country rules."""
from __future__ import annotations

from outreach_helpers import (Clock, FakeMailbox, FakeMX, box, engine, lead_row, make_leads, outreach_config, sheet,
                              status_of, tab)

from clinicreach.mail.base import InboxEvent, body_text
from clinicreach.outreach import ramp
from clinicreach.outreach.store import Store
from clinicreach.settings import MailboxConfig


def run_day(store, clock, boxes, mailers, day: str, *, leads=None, client=None, hours=range(8, 21), tz="America/Chicago",
            **kw):
    """One sending day: a run at half past every hour (like the robot)."""
    out = []
    for h in hours:
        clock.set(f"{day} {h:02d}:35", tz)
        eng = engine(store, clock, boxes, mailers, leads=leads, client=client, **kw)
        out.append(eng.run())
    return out


def test_dry_run_prepares_and_checks_the_emails_and_sends_nothing(tmp_path):
    client, session = sheet({"Leads US": [lead_row(i) for i in range(1, 6)]})
    clock = Clock("2026-11-10 10:00")
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    code, summary = engine(store, clock, [box(1)], {"sender1@gmail.com": mb}, client=client, live=False).run()
    assert code == 0 and summary["planned"] == 5 and mb.sent == []
    rows = tab(session, "Email Preview")
    assert len(rows) == 5 and all(r["Text Check"] == "OK" for r in rows), [r["Text Check"] for r in rows]
    assert "Iron Temple 1" in rows[0]["Body"] and "12 Park Street" in rows[0]["Body"]
    assert status_of(session, "Leads US", "AUS-1") == ""
    assert store.box("sender1@gmail.com").get("cap_day") is None      # a look does not start the warm-up


def test_a_run_on_a_sunday_writes_nothing_and_says_why(tmp_path):
    client, session = sheet({"Leads US": [lead_row(i) for i in range(1, 6)]})
    mb = FakeMailbox("sender1@gmail.com")
    for day, planned in (("2026-11-29 10:00", 0), ("2026-11-30 10:00", 5)):       # Sunday, then Monday
        clock = Clock(day)
        store = Store(str(tmp_path / f"{planned}.sqlite"))
        code, summary = engine(store, clock, [box(1)], {mb.address: mb}, client=client, live=False).run()
        assert code == 0 and summary["planned"] == planned
        said = " ".join(summary["notes"])
        assert ("no clinic is in its working hours now (Mon-Fri" in said) == (planned == 0), said


def test_first_day_sends_fifty_spread_over_the_office_hours(tmp_path):
    clock = Clock()
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    leads = make_leads(400)
    run_day(store, clock, [box(1)], {mb.address: mb}, "2026-11-10", leads=leads)
    assert len(mb.sent) == 50
    hours = sorted({int((t - mb.sent[0][0]) // 3600) for t, _ in mb.sent})
    assert len(hours) >= 6                              # not all at once
    gaps = [b[0] - a[0] for a, b in zip(mb.sent, mb.sent[1:])]
    assert min(gaps) >= 45                              # never closer than the smallest gap
    assert len(set(mb.to())) == 50                      # nobody twice


def test_warm_up_follows_the_plan_50_100_200_and_stops_at_the_24_hour_guard(tmp_path):
    clock = Clock()
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    leads = make_leads(6000)
    o = outreach_config(email={"follow_up_days": []})
    per_day = []
    days = ["2026-11-10", "2026-11-11", "2026-11-12", "2026-11-13", "2026-11-16", "2026-11-17", "2026-11-18",
            "2026-11-19", "2026-11-20", "2026-11-23", "2026-11-24"]
    for day in days:
        before = len(mb.sent)
        run_day(store, clock, [box(1)], {mb.address: mb}, day, leads=leads, o=o)
        per_day.append(len(mb.sent) - before)
    assert per_day[:8] == [50, 100, 200, 250, 300, 350, 400, 450]
    assert all(465 <= n <= 480 for n in per_day[8:])    # the top: Gmail's ceiling is for ANY 24 hours, so about 480
    times = [t for t, _ in mb.sent]
    import bisect
    assert max(i + 1 - bisect.bisect_right(times, t - 86400) for i, t in enumerate(times)) <= 480


def test_a_day_the_robot_was_off_is_no_day_of_warm_up_and_there_is_never_a_jump(tmp_path):
    clock = Clock()
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    leads = make_leads(3000)
    o = outreach_config(email={"follow_up_days": []})
    run_day(store, clock, [box(1)], {mb.address: mb}, "2026-11-10", leads=leads, o=o)
    run_day(store, clock, [box(1)], {mb.address: mb}, "2026-11-11", leads=leads, o=o, hours=[9])     # one run only
    sent_day2 = len(mb.sent) - 50
    assert sent_day2 < 50                               # a ninth of the day's 100, far under half
    run_day(store, clock, [box(1)], {mb.address: mb}, "2026-11-12", leads=leads, o=o)
    assert len(mb.sent) - 50 - sent_day2 == 100         # still step 2: yesterday was no full day


def test_two_mailboxes_share_the_leads_and_each_follows_its_own_plan(tmp_path):
    clock = Clock()
    g = FakeMailbox("sender1@gmail.com", clock=clock)
    ol = FakeMailbox("sender2@outlook.com", "outlook", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    leads = make_leads(500)
    run_day(store, clock, [box(1), box(2, "outlook")], {g.address: g, ol.address: ol}, "2026-11-10", leads=leads)
    assert (len(g.sent), len(ol.sent)) == (50, 20)      # Outlook starts lower
    assert not set(g.to()) & set(ol.to())
    assert str(ol.sent[0][1]["From"]).endswith("<sender2@outlook.com>")


def test_follow_ups_come_from_the_same_mailbox_in_the_same_conversation_and_a_reply_stops_them(tmp_path):
    clock = Clock()
    a, b = FakeMailbox("sender1@gmail.com", clock=clock), FakeMailbox("sender2@gmail.com", clock=clock)
    boxes, mailers = [box(1), box(2)], {a.address: a, b.address: b}
    store = Store(str(tmp_path / "o.sqlite"))
    leads = make_leads(6)
    o = outreach_config(email={"follow_up_days": [2, 5]})       # this test's own rhythm (the default is [4, 9])
    run_day(store, clock, boxes, mailers, "2026-11-10", leads=leads, o=o)
    first = {str(m["To"]): (mb.address, m) for mb in (a, b) for _, m in mb.sent}
    assert len(first) == 6
    # one business answers before the follow-up
    replier = "owner1@ausbiz1.com"
    owner_box = a if first[replier][0] == a.address else b
    owner_box.inbox.append(InboxEvent("reply", replier, "other", "Who is this?"))
    run_day(store, clock, boxes, mailers, "2026-11-12", leads=leads, o=o)        # two days later: follow-up 1
    for mb in (a, b):
        for _, m in mb.sent:
            if str(m["Subject"]).startswith("Re: ") and str(m["To"]) != "owner@example.org":
                orig_box, orig = first[str(m["To"])]
                assert orig_box == mb.address and m["In-Reply-To"] == orig["Message-ID"]
                assert str(m["Subject"]) == "Re: " + str(orig["Subject"])
    followed = [str(m["To"]) for mb in (a, b) for _, m in mb.sent if "short follow-up" in body_text(m)]
    assert sorted(followed) == sorted(set(first) - {replier})
    run_day(store, clock, boxes, mailers, "2026-11-16", leads=leads, o=o)        # day 5 fell on a Sunday: Monday
    last = [str(m["To"]) for mb in (a, b) for _, m in mb.sent if "Last note from me" in body_text(m)]
    assert sorted(last) == sorted(set(first) - {replier})
    run_day(store, clock, boxes, mailers, "2026-11-23", leads=leads, o=o)
    assert sum(len(mb.sent) for mb in (a, b)) == 6 + 5 + 5 + 1      # ... + the alert to the owner about the reply
    assert [ld.status for ld in leads if ld.lead_id == "AUS-1"] == ["Replied - read it"]
    assert {ld.status for ld in leads if ld.lead_id != "AUS-1"} == {"Emailed - no reply"}


def test_a_plain_yes_gets_the_overview_at_once_and_the_owner_is_told(tmp_path, monkeypatch):
    pdf = tmp_path / "brochure.pdf"
    pdf.write_bytes(b"%PDF-1.4 test")
    o = outreach_config(auto_reply={"enabled": True, "attachment": str(pdf)})
    client, session = sheet({"Leads US": [lead_row(1, person="Dana Cole (owner)", phone="+1 512-555-0101"), lead_row(2)]})
    clock = Clock()
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    engine(store, clock, [box(1)], {mb.address: mb}, client=client, o=o, max_emails=2).run()
    assert status_of(session, "Leads US", "AUS-1") == "Emailed"
    mb.inbox += [InboxEvent("reply", "owner1@business1.com", "positive", "Yes please, send it over."),
                 InboxEvent("reply", "owner2@business2.com", "positive", "Not sure what this is. Do you have prices?")]
    clock.sleep(3600)
    code, summary = engine(store, clock, [box(1)], {mb.address: mb}, client=client, o=o, max_emails=0).run()
    assert summary["positive"] == 2 and summary["overviews"] == 1
    overview = [m for _, m in mb.sent if "overview is attached" in body_text(m)]
    assert [str(m["To"]) for m in overview] == ["owner1@business1.com"]
    assert [p.get_filename() for p in overview[0].iter_attachments()] == ["Aurenflow-overview.pdf"]
    assert body_text(overview[0]).startswith("Hi Dana,")
    alert = [m for _, m in mb.sent if str(m["To"]) == "owner@example.org"]
    assert len(alert) == 1 and "2 new replies" in str(alert[0]["Subject"])
    assert "overview PDF went back to them automatically" in body_text(alert[0])
    text = body_text(alert[0])          # what the owner gets: who, their phone, their own words
    assert "Yes please, send it over." in text and "Do you have prices?" in text and "Phone: " in text
    assert status_of(session, "Leads US", "AUS-1") == "Interested - call now"
    replies = tab(session, "Replies")
    assert {r["Reply Type"] for r in replies} == {"Interested"} and len(replies) == 2


def test_a_no_removes_the_business_for_good(tmp_path):
    client, session = sheet({"Leads US": [lead_row(1, phone="+1 512-555-0101")]})
    clock = Clock()
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    engine(store, clock, [box(1)], {mb.address: mb}, client=client, max_emails=1).run()
    mb.inbox.append(InboxEvent("reply", "owner1@business1.com", "negative", "No thanks, remove us."))
    clock.sleep(3600)
    engine(store, clock, [box(1)], {mb.address: mb}, client=client, max_emails=0).run()
    assert status_of(session, "Leads US", "AUS-1") == "Not interested (opted out)"
    dnc = {r["Email or Phone"] for r in tab(session, "Do Not Contact")}
    assert {"owner1@business1.com", "+15125550101"} <= dnc
    clock.sleep(3 * 86400)
    before = len(mb.sent)
    engine(store, clock, [box(1)], {mb.address: mb}, client=client).run()
    assert len(mb.sent) == before                       # no follow-up, nothing


def test_bad_addresses_are_never_sent_and_too_many_bounces_pause_the_mailbox(tmp_path):
    clock = Clock()
    leads = make_leads(120)
    leads[0].emails = ["noreply@ausbiz1.com"]           # nobody reads it
    leads[1].emails = ["owner@deadsite.com"]            # its domain has no mail server
    rejected = {ld.emails[0] for ld in leads[10:60:5]}  # ten addresses the server refuses
    mb = FakeMailbox("sender1@gmail.com", clock=clock, invalid=rejected)
    store = Store(str(tmp_path / "o.sqlite"))
    out = run_day(store, clock, [box(1)], {mb.address: mb}, "2026-11-10", leads=leads, dead_domains=["deadsite.com"])
    assert not {"noreply@ausbiz1.com", "owner@deadsite.com"} & set(mb.to())
    assert leads[0].status == leads[1].status == "No usable e-mail"
    assert {r["email"] for r in store.q("SELECT email FROM skipped")} == {"noreply@ausbiz1.com", "owner@deadsite.com"}
    st = store.box(mb.address)
    assert st["paused_until"] > clock.now() and "bounced" in st["pause_reason"]
    assert any("SENDING PAUSED" in n for _, s in out for n in s["notes"])
    assert all(ld.status == "Email bounced" for ld in leads if ld.emails[0] in rejected and ld.status != "")
    sent_then = len(mb.sent)
    clock.set("2026-11-10 20:00")
    engine(store, clock, [box(1)], {mb.address: mb}, leads=leads).run()
    assert len([m for _, m in mb.sent if str(m["To"]) != "owner@example.org"]) == \
        len([m for _, m in mb.sent[:sent_then] if str(m["To"]) != "owner@example.org"])   # paused: nothing more


def test_the_providers_limit_pauses_that_mailbox_only_and_it_restarts_lower(tmp_path):
    clock = Clock()
    a = FakeMailbox("sender1@gmail.com", clock=clock, limit_at=30)
    b = FakeMailbox("sender2@gmail.com", clock=clock)
    boxes, mailers = [box(1), box(2)], {a.address: a, b.address: b}
    store = Store(str(tmp_path / "o.sqlite"))
    leads = make_leads(900)
    o = outreach_config(email={"follow_up_days": []})
    run_day(store, clock, boxes, mailers, "2026-11-10", leads=leads, o=o)
    assert len(a.sent) == 30 and len([m for _, m in b.sent if str(m["To"]) != "owner@example.org"]) == 50
    st = store.box(a.address)
    # under what the provider really allowed, even below the first step (2 Dec 2026: Gmail stopped a new account at
    # 21 three days running while the old floor kept asking for 50)
    assert "sending limit" in st["pause_reason"] and st["ceiling"] == 25
    alerts = [m for _, m in b.sent if str(m["To"]) == "owner@example.org"]
    assert alerts and "SENDING PAUSED" in body_text(alerts[0])                    # told through the other mailbox
    a.limit_at = 0
    run_day(store, clock, boxes, mailers, "2026-11-11", leads=leads, o=o)
    assert len(a.sent) - 30 == 25                       # held under the provider's limit for a week
    d = ramp.describe(store, o, box(1), "2026-11-11", clock.now())
    assert d["ceiling"] == 25 and not d["paused_until"]


def test_a_ceiling_saved_by_the_old_rule_is_set_again_from_what_gmail_allowed(tmp_path):
    """The India mailbox on the tablet: stopped at 21, saved with a ceiling of 50. The next day's limit is 17."""
    clock = Clock("2026-12-03 10:00", "Asia/Kolkata")
    store = Store(str(tmp_path / "o.sqlite"))
    o = outreach_config()
    store.set_box("sender1@gmail.com", step=0, cap_day="", ceiling=50, ceiling_until=clock.now() + 5 * 86400,
                  paused_until=clock.now() - 3600, pause_reason="the provider's sending limit was reached after 21 "
                  "e-mails in 24 hours (550 5.4.5 Daily user sending limit exceeded.)")
    assert ramp.today_cap(store, o, box(1), "2026-12-03", clock.now()) == 17
    assert store.box("sender1@gmail.com")["ceiling"] == 17
    assert ramp.describe(store, o, box(1), "2026-12-03", clock.now())["ceiling"] == 17


def test_first_e_mails_leave_room_for_the_follow_ups_due_later_today(tmp_path):
    """2 Dec 2026: no follow-up had gone out - each morning the first e-mails used the day's room and the follow-ups,
    due in the afternoon, found none. Now the first e-mails take only what the day's follow-ups leave."""
    clock = Clock()
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    o = outreach_config(email={"follow_up_days": [1, 2]})
    leads = make_leads(400)
    store.set_box(mb.address, step=0, cap_day="", ceiling=12, ceiling_until=clock.now() + 9 * 86400, ceiling_took=14)
    # day 1, in the afternoon only: 6 first e-mails, whose follow-ups fall due in tomorrow's afternoon
    run_day(store, clock, [box(1)], {mb.address: mb}, "2026-11-10", leads=leads, o=o, hours=range(15, 17))
    first_day = [str(m["To"]) for _, m in mb.sent]
    assert 0 < len(first_day) <= 12
    run_day(store, clock, [box(1)], {mb.address: mb}, "2026-11-11", leads=leads, o=o)
    day2 = [m for _, m in mb.sent[len(first_day):]]
    follow = [str(m["To"]) for m in day2 if str(m["Subject"]).startswith("Re: ")]
    assert sorted(follow) == sorted(first_day)          # every one of yesterday's clinics got its follow-up
    assert len(day2) <= 12


def test_a_spam_block_stops_the_mailbox_for_two_days(tmp_path):
    clock = Clock()
    mb = FakeMailbox("sender1@gmail.com", clock=clock, block_at=12)
    store = Store(str(tmp_path / "o.sqlite"))
    leads = make_leads(300)
    run_day(store, clock, [box(1)], {mb.address: mb}, "2026-11-10", leads=leads)
    assert len(mb.sent) == 11
    run_day(store, clock, [box(1)], {mb.address: mb}, "2026-11-11", leads=leads)
    assert len(mb.sent) == 11                           # still paused
    run_day(store, clock, [box(1)], {mb.address: mb}, "2026-11-13", leads=leads)
    to_clinics = [m for _, m in mb.sent if str(m["To"]) != "owner@example.org"]
    assert 11 < len(to_clinics) <= 11 + 50
    # the alert about the block could not go out while blocked: it is delivered once the mailbox sends again
    held = [m for _, m in mb.sent if str(m["To"]) == "owner@example.org"]
    assert held and "Held back while the mailbox could not send" in body_text(held[-1])


def test_uk_only_limited_companies_are_emailed_and_the_email_says_where_the_address_came_from(tmp_path):
    client, session = sheet({"Leads UK": [lead_row(1, prefix="MAN", name="Northern Barbell Ltd", legal="Ltd/LLP/PLC"),
                                          lead_row(2, prefix="MAN", name="Dave's Gym")]})
    clock = Clock("2026-11-10 10:00", "Europe/London")
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    code, summary = engine(store, clock, [box(1)], {mb.address: mb}, client=client, codes=("gb",)).run()
    assert mb.to() == ["owner1@business1.com"] and summary["not_emailed_by_rule"] == 1
    text = body_text(mb.sent[0][1])
    assert 'I found this address on your website or public listing; reply "delete" and I erase it.' in text
    assert "Manchester" in text and status_of(session, "Leads UK", "MAN-2") == ""
    assert any("country's rules ask for consent" in n for n in summary["notes"])


def test_emails_go_out_in_each_business_own_office_hours(tmp_path):
    # 9-to-5 at the clinic, plus 7:00-9:00 and 17:00-20:00 around it for what is left over (owner, 19 Dec 2026)
    clock = Clock("2026-11-10 08:00", "America/Chicago")           # 9:00 in New York, 6:00 in Los Angeles
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    leads = (make_leads(3, prefix="AUS", tz="America/Chicago") + make_leads(3, prefix="NYC", tz="America/New_York")
             + make_leads(3, prefix="LAX", tz="America/Los_Angeles"))
    engine(store, clock, [box(1)], {mb.address: mb}, leads=leads).run()
    sent = [a.split("@")[1][:3] for a in mb.to()]
    assert "lax" not in sent and sent[:3] == ["nyc"] * 3           # Los Angeles still asleep; the 9-to-5 one first
    clock.set("2026-11-10 21:00", "America/Chicago")               # 19:00 in Los Angeles; Austin and New York closed
    engine(store, clock, [box(1)], {mb.address: mb}, leads=leads).run()
    assert {a.split("@")[1][:3] for a in mb.to()[len(sent):]} <= {"lax"} and "lax" in {a.split("@")[1][:3] for a in mb.to()}
    clock.set("2026-11-14 11:00", "America/Chicago")               # a Saturday
    before = len(mb.sent)
    engine(store, clock, [box(1)], {mb.address: mb}, leads=leads).run()
    assert len(mb.sent) == before


def test_the_owner_s_own_status_and_the_do_not_contact_tab_are_respected_and_one_business_gets_one_email(tmp_path):
    rows = [lead_row(1, status="Customer"), lead_row(2), lead_row(3, name="Iron Temple 2 Austin", email="info@business2.com",
                                                                 website="https://www.business2.com/contact"),
            lead_row(4, signals="Objects to advertising"), lead_row(5, email="hello@blocked.com")]
    client, session = sheet({"Leads US": rows})
    session.tabs["Do Not Contact"] = {"id": 77, "rows": [["Email or Phone", "Reason", "Added", "Source"],
                                                         ["@blocked.com", "asked by phone"]]}
    clock = Clock()
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    engine(store, clock, [box(1)], {mb.address: mb}, client=client).run()
    assert mb.to() == ["owner2@business2.com"]


def test_the_spam_test_goes_only_to_the_test_addresses_and_leaves_no_trace(tmp_path):
    client, session = sheet({"Leads US": [lead_row(1), lead_row(2)]})
    clock = Clock("2026-11-14 23:00")                               # any time of day
    a, b = FakeMailbox("sender1@gmail.com", clock=clock), FakeMailbox("sender2@outlook.com", "outlook", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    code, summary = engine(store, clock, [box(1), box(2, "outlook")], {a.address: a, b.address: b}, client=client,
                           test_to=["me@gmail.com", "me@outlook.com"]).run()
    assert code == 0 and sorted(a.to()) == sorted(b.to()) == ["me@gmail.com", "me@outlook.com"]
    assert "Iron Temple" in body_text(a.sent[0][1])
    assert store.q("SELECT * FROM threads") == [] and store.q("SELECT * FROM sends") == []
    assert status_of(session, "Leads US", "AUS-1") == ""


def test_a_mailbox_whose_login_fails_is_left_out_and_the_others_carry_on(tmp_path):
    clock = Clock()
    a = FakeMailbox("sender1@gmail.com", clock=clock, login_problem="sender1@gmail.com: the login was refused")
    b = FakeMailbox("sender2@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    code, summary = engine(store, clock, [box(1), box(2), MailboxConfig(3, "gmail", "")], {a.address: a, b.address: b},
                           leads=make_leads(40)).run()
    assert code == 2 and a.sent == [] and len([t for t in b.to() if t != "owner@example.org"]) > 0
    assert any("mailbox 3" in n and "ADDRESS is missing" in n for n in summary["notes"])
    assert any("login was refused" in body_text(m) for _, m in b.sent if str(m["To"]) == "owner@example.org")


def test_live_needs_the_postal_address_for_the_us(tmp_path):
    clock = Clock()
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    o = outreach_config(sender={"postal_address": ""})
    code, summary = engine(Store(str(tmp_path / "o.sqlite")), clock, [box(1)], {mb.address: mb}, leads=make_leads(3), o=o).run()
    assert code == 1 and "POSTAL_ADDRESS" in summary["notes"][0] and mb.sent == []


def test_whatsapp_queue_takes_published_numbers_of_businesses_email_cannot_reach(tmp_path):
    rows = [lead_row(1, email=" ", whatsapp="+1 512-555-0111"), lead_row(2, whatsapp="+1 512-555-0122"),
            lead_row(3, email=" ", phone="+1 512-555-0133")]
    client, session = sheet({"Leads US": rows})
    clock = Clock()
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    engine(store, clock, [box(1)], {mb.address: mb}, client=client).run()
    queue = tab(session, "WhatsApp Queue")
    assert [r["Lead ID"] for r in queue] == ["AUS-1"]              # 2 gets the e-mail; 3 publishes no WhatsApp number
    assert queue[0]["Open Chat"].startswith("https://wa.me/15125550111?text=") and "STOP" in queue[0]["Message"]
    # the owner sent it and they said no
    wa = session.tabs["WhatsApp Queue"]["rows"]
    wa[1][wa[0].index("Result")] = "Not interested"
    clock.sleep(3600)
    engine(store, clock, [box(1)], {mb.address: mb}, client=client).run()
    assert status_of(session, "Leads US", "AUS-1") == "Not interested (opted out)"
    assert len(tab(session, "WhatsApp Queue")) == 1


def test_the_dashboard_tab_shows_everything_at_a_glance(tmp_path):
    client, session = sheet({"Leads US": [lead_row(i) for i in range(1, 9)]})
    clock = Clock()
    a = FakeMailbox("sender1@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    boxes = [box(1), MailboxConfig(2, "outlook", "me@outlook.com")]          # the second one is not set up yet
    engine(store, clock, boxes, {a.address: a}, client=client, max_emails=3).run()
    a.inbox.append(InboxEvent("reply", a.to()[0], "other", "Who is this?"))
    clock.sleep(3600)
    engine(store, clock, boxes, {a.address: a}, client=client, max_emails=0).run()
    rows = {r["What"]: r for r in tab(session, "Dashboard")}
    assert rows["Mode"]["Now"].startswith("LIVE")
    assert rows["Mailbox 1 (gmail) sender1@gmail.com"]["Now"] == "sent 3 of 50 today"
    assert rows["Mailbox 2 (outlook) me@outlook.com"]["Now"].startswith("NOT SET UP: OUTLOOK_CLIENT_ID")
    assert rows["Businesses written to"]["Now"] == 3 and rows["Replies"]["Details"].startswith("interested 0; other 1")
    assert rows["Businesses in Leads US"]["Now"] == 8 and rows["Businesses in Leads US"]["Details"].endswith(": 5")
    assert "answer the businesses that replied (1" in rows["What to do now"]["Now"]


def test_each_mailbox_writes_only_to_its_own_markets(tmp_path):
    clock = Clock("2026-11-10 10:00", "America/Chicago")           # 16:00 in London: both offices open
    india = FakeMailbox("sender1@gmail.com", clock=clock)
    intl = FakeMailbox("sender2@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    leads = (make_leads(4, prefix="AUS") + make_leads(4, prefix="LON", tz="Europe/London", market="gb", country="GB",
                                                       city="London", legal="Ltd/LLP/PLC"))
    boxes = [box(1, address=india.address, markets=("ie",)), box(2, address=intl.address, markets=("us", "gb"))]
    code, summary = engine(store, clock, boxes, {india.address: india, intl.address: intl}, leads=leads,
                           codes=("us", "gb")).run()
    assert india.sent == []                                         # its market (ie) has no lead here
    assert {a.split("@")[1][:3] for a in intl.to()} == {"aus", "lon"} and len(intl.sent) >= 4    # this hour's share


def test_a_market_no_mailbox_is_set_up_for_gets_nothing_and_the_owner_is_told(tmp_path):
    clock = Clock("2026-11-10 10:00", "America/Chicago")
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    code, summary = engine(store, clock, [box(1, markets=("in",))], {mb.address: mb}, leads=make_leads(3)).run()
    assert mb.sent == []
    assert any("no mailbox is set up for" in n and "(us)" in n for n in summary["notes"])


def test_mailbox_markets_are_read_from_settings():
    from clinicreach import settings as S

    st = {"MAILBOX_1": "gmail", "MAILBOX_1_ADDRESS": "a@gmail.com", "MAILBOX_1_PASSWORD": "x" * 16,
          "MAILBOX_1_MARKETS": " IN ", "MAILBOX_2": "gmail", "MAILBOX_2_ADDRESS": "b@gmail.com",
          "MAILBOX_2_PASSWORD": "x" * 16, "MAILBOX_2_MARKETS": "us, GB;ca,us", "MAILBOX_3": "gmail",
          "MAILBOX_3_ADDRESS": "c@gmail.com", "MAILBOX_3_PASSWORD": "x" * 16}
    a, b, c = S.mailboxes(st)
    assert a.markets == ("in",) and a.serves("in") and not a.serves("us")
    assert b.markets == ("us", "gb", "ca") and b.serves("gb") and not b.serves("in")
    assert c.markets == () and c.serves("in") and c.serves("au")    # no line: every market, as before


def test_a_public_holiday_stops_only_that_country_s_e_mails(tmp_path):
    clock = Clock("2026-11-26 10:00", "America/Chicago")           # Thanksgiving in the US, a working day in London
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    o = outreach_config(email={**outreach_config()["email"], "holidays": {"US": ["2026-11-26"]}})
    leads = make_leads(3) + make_leads(3, prefix="LON", tz="Europe/London", market="gb", country="GB",
                                       city="London", legal="Ltd/LLP/PLC")
    engine(store, clock, [box(1)], {mb.address: mb}, leads=leads, o=o, codes=("us", "gb")).run()
    assert mb.sent and {a.split("@")[1][:3] for a in mb.to()} == {"lon"}


def test_a_mailbox_of_the_other_robot_is_left_alone(tmp_path):
    """Two robots on one tablet: the India robot never reads or answers from the world robot's Gmail, and back."""
    client, session = sheet({"Leads US": [lead_row(i) for i in range(1, 4)]})
    clock = Clock("2026-11-10 10:00")
    india = FakeMailbox("india@gmail.com", clock=clock)
    world = FakeMailbox("world@gmail.com", clock=clock)
    india.inbox.append(InboxEvent("reply", "someone@clinic.in", "positive", "Yes, tell me more."))
    o = outreach_config()
    o["robot"] = "intl"                                  # the world robot, working the US
    boxes = [box(1, address=india.address, markets=("in",)), box(2, address=world.address, markets=("us",))]
    store = Store(str(tmp_path / "o.sqlite"))
    code, summary = engine(store, clock, boxes, {india.address: india, world.address: world}, client=client, o=o).run()
    assert india.sent == [] and summary["positive"] == 0             # not one e-mail from or about the India Gmail
    assert len(india.inbox) == 1                                     # its inbox was not read either
    assert world.sent and all(str(m["From"]).endswith("world@gmail.com>") for _, m in world.sent)
    assert any("the India robot's countries: this robot leaves it alone" in n for n in summary["notes"])


def test_first_e_mails_carry_no_pdf_even_with_attach_pdf_and_end_with_the_one_question(tmp_path, monkeypatch):
    """Relaunch, owner 11 Dec 2026 (reverses 29 Nov / 1 Dec): no PDF on any first e-mail, in either robot, whatever
    ATTACH_PDF says; the e-mail asks "Shall I send the 2-page overview?" and the PDF goes to whoever says yes."""
    import outreach_helpers

    from clinicreach.outreach import config as C

    monkeypatch.setitem(outreach_helpers._MARKETS, "in", C.load_market("in"))      # the real India market
    monkeypatch.setenv("WR_DATA_DIR", str(tmp_path / "data"))
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "brochure.pdf").write_bytes(b"%PDF-1.4 india own copy")
    (tmp_path / "data" / "brochure-intl.pdf").write_bytes(b"%PDF-1.4 international own copy")
    assert C.load(settings={"ATTACH_PDF": "yes", "MARKETS": "in"})["email"]["attach_overview"] is False
    o = outreach_config()
    o["email"]["attach_overview"] = True            # even if something switched it on
    clock = Clock("2026-11-10 10:00")
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    india = make_leads(1, prefix="CCU", tz="Asia/Kolkata", market="in", country="IN", city="Kolkata")
    world = make_leads(1, prefix="AUS")
    store = Store(str(tmp_path / "o.sqlite"))
    engine(store, clock, [box(1)], {mb.address: mb}, leads=india + world, codes=("in", "us"), o=o, max_emails=2).run()
    got = {str(m["To"]): m for _, m in mb.sent}
    assert len(got) == 2
    for m in got.values():
        assert list(m.iter_attachments()) == [] and "Shall I send the 2-page overview?" in body_text(m)
        assert "attached" not in body_text(m)


def test_three_e_mails_on_days_0_4_and_9_and_never_two_on_one_day(tmp_path):
    """Relaunch, owner 11 Dec 2026 (it was [1, 2]): the first e-mail, a follow-up 4 days later, the last 9 days after
    the first, for both robots. A follow-up that falls on a closed day waits for the next working day."""
    from clinicreach.outreach import config as C

    o_in = C.load(settings={"MARKETS": "in"})
    assert o_in["email"]["follow_up_days"] == [4, 9] and "sat" in o_in["email"]["days"]          # India: Saturdays too
    o_w = C.load(settings={"MARKETS": "us", "ROBOT": "intl"})
    assert o_w["email"]["follow_up_days"] == [4, 9] and "sat" not in o_w["email"]["days"]
    assert C.load(settings={"MARKETS": "in", "FOLLOW_UP_DAYS": "3,7"})["email"]["follow_up_days"] == [3, 7]
    o = outreach_config(email={**C.DEFAULTS["email"], "follow_up_days": [4, 9]})
    clock = Clock()
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    leads = make_leads(1)
    store = Store(str(tmp_path / "o.sqlite"))
    sent_on = []
    days = ["2026-11-09", "2026-11-10", "2026-11-11", "2026-11-12", "2026-11-13", "2026-11-16", "2026-11-17",
            "2026-11-18", "2026-11-19", "2026-11-20"]                                       # Mon 9 ... Fri 20 Nov
    for day in days:
        before = len(mb.sent)
        run_day(store, clock, [box(1)], {mb.address: mb}, day, leads=leads, o=o)
        sent_on += [day] * (len(mb.sent) - before)
    # Monday 9: first e-mail; Friday 13 (day 4): follow-up 1; Wednesday 18 (day 9): the last one
    assert sent_on == ["2026-11-09", "2026-11-13", "2026-11-18"], sent_on
    bodies = [body_text(m) for _, m in mb.sent]
    assert "Shall I send the 2-page overview?" in bodies[0] and "One number to consider" in bodies[1]
    assert "Last note from me" in bodies[2]

def test_1_dec_2026_shops_are_not_written_to_bounces_brake_early_and_held_alerts_go_out_later(tmp_path):
    """1 Dec 2026: a mattress store got an e-mail; 5 of 22 bounced and Gmail then stopped the mailbox; the alert to the
    owner could not be sent while it was stopped."""
    from clinicreach.outreach.engine import is_shop

    assert is_shop("Springfit Mattress Store") and is_shop("Lucky Medical & General Stores") and is_shop("City Opticals")
    assert not is_shop("Gupte Maternity and Surgical Home") and not is_shop("Medicos Clinic") and not is_shop("Smile Dental")
    clock = Clock()
    leads = make_leads(3)
    leads[0].business = "Springfit Mattress Store"
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    engine(store, clock, [box(1)], {mb.address: mb}, leads=leads, max_emails=3).run()
    assert leads[0].emails[0] not in mb.to() and len(mb.sent) == 2           # the shop is left out
    # 3 bounces in 15 e-mails already pause the mailbox (it used to wait for 40)
    from clinicreach.outreach import ramp

    o = outreach_config()
    s2 = Store(str(tmp_path / "b.sqlite"))
    for i in range(15):
        s2.conn.execute("INSERT INTO sends(email,lead_key,mailbox,step,sent_at,day,status) VALUES(?,?,?,?,?,?,?)",
                        (f"a{i}@x.com", f"k{i}", "sender1@gmail.com", 1, clock.now() - 60, "2026-11-10", "sent"))
    for i in range(3):
        s2.conn.execute("INSERT INTO sends(email,lead_key,mailbox,step,sent_at,day,status) VALUES(?,?,?,?,?,?,?)",
                        (f"a{i}@x.com", f"k{i}", "sender1@gmail.com", 1, clock.now() - 30, "2026-11-10", "bounced"))
    assert ramp.check_bounces(s2, o, box(1), "2026-11-10", clock.now()) is not None
    # an alert no mailbox can send waits, and goes out with the next run that can send
    store.set_box(mb.address, paused_until=clock.now() + 3600, pause_reason="the provider's sending limit was reached")
    eng = engine(store, clock, [box(1)], {mb.address: mb}, leads=leads, max_emails=0)
    eng.alerts.append("sender1@gmail.com: SENDING PAUSED (Gmail's daily limit)")
    eng.run()
    held = store.get("pending_alerts", [])
    assert len(held) == 1 and "SENDING PAUSED" in held[0]["body"]
    clock.sleep(2 * 3600)
    store.set_box(mb.address, paused_until=0)
    before = len(mb.sent)
    eng = engine(store, clock, [box(1)], {mb.address: mb}, leads=leads, max_emails=0)
    eng.alerts.append("nothing new, just a check")
    eng.run()
    alert = [m for _, m in mb.sent[before:] if str(m["To"]) == "owner@example.org"]
    assert len(alert) == 1 and "Held back while the mailbox could not send" in body_text(alert[0])
    assert "Gmail's daily limit" in body_text(alert[0]) and store.get("pending_alerts", []) == []


def test_outside_india_optical_surgical_and_smile_shop_are_practices_and_real_shops_still_go():
    from clinicreach.outreach.engine import is_shop

    for practice in ("Woodlawn Optical", "Southwest Surgical Associates", "The Smile Shop Miami", "Skin Shop medSpa",
                     "Get Aligned The Chiropractic Shop", "Surgical Eye Experts", "Tooth Shop Dentistry"):
        assert not is_shop(practice, "US"), practice
    for shop in ("Rock N Roll It Smoke and Vape Shop", "J&D Medical Supplies", "Healthy Leslie -Herbalife Distributor",
                 "Springfit Mattress Store"):
        assert is_shop(shop, "US"), shop
    assert is_shop("City Opticals") and is_shop("City Opticals", "IN")              # India's rule is unchanged


def test_two_gmails_for_india_split_the_clinics_and_keep_their_own_follow_ups(tmp_path, monkeypatch):
    """The owner, 1 Dec 2026, adding a second Gmail to the India robot: each mailbox writes to its own set of clinics
    (never the same clinic from both), every first e-mail carries the PDF, follow-ups come from the mailbox that wrote
    first. A new mailbox capped with MAILBOX_2_MAX_PER_DAY sends no more than that; the other one still fills its day."""
    import outreach_helpers

    from clinicreach.outreach import config as C

    monkeypatch.setitem(outreach_helpers._MARKETS, "in", C.load_market("in"))
    monkeypatch.setenv("WR_DATA_DIR", str(tmp_path / "data"))
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "brochure.pdf").write_bytes(b"%PDF-1.4 india own copy")
    o = outreach_config()
    o["email"]["attach_overview"] = True
    o["email"]["follow_up_days"] = [1, 2]          # a short rhythm, so the test sees a follow-up the next day
    owner = "owner@example.org"

    def firsts(mb):
        return [m for _, m in mb.sent if str(m["To"]) != owner and not str(m["Subject"]).startswith("Re: ")]

    for cap2 in (0, 20):
        clock = Clock()
        a, b = FakeMailbox("sender1@gmail.com", clock=clock), FakeMailbox("sender2@gmail.com", clock=clock)
        boxes, mailers = [box(1), box(2, max_per_day=cap2)], {a.address: a, b.address: b}
        store = Store(str(tmp_path / f"o{cap2}.sqlite"))
        leads = make_leads(400, prefix="CCU", tz="Asia/Kolkata", market="in", country="IN", city="Kolkata")
        kw = dict(leads=leads, codes=("in",), o=o, tz="Asia/Kolkata")
        run_day(store, clock, boxes, mailers, "2026-11-10", **kw)
        to_a, to_b = [str(m["To"]) for m in firsts(a)], [str(m["To"]) for m in firsts(b)]
        assert to_a and to_b and not set(to_a) & set(to_b)                # two sets of clinics, nobody twice
        assert len(set(to_a)) == len(to_a) and len(set(to_b)) == len(to_b)
        if cap2:
            assert len(to_b) <= cap2 < len(to_a)                          # the capped one stops, the other goes on
        else:
            assert abs(len(to_a) - len(to_b)) <= 1                        # equal mailboxes: an even split
        for m in firsts(a) + firsts(b):                 # relaunch, 11 Dec 2026: no PDF on first e-mails
            assert list(m.iter_attachments()) == []
        run_day(store, clock, boxes, mailers, "2026-11-11", **kw)          # the next day: follow-up 1 and new clinics
        first_from = {str(m["To"]): mb.address for mb in (a, b) for m in firsts(mb)}
        assert len(first_from) == len(firsts(a)) + len(firsts(b))          # still nobody written to by both
        follow = [(mb.address, m) for mb in (a, b) for _, m in mb.sent if str(m["Subject"]).startswith("Re: ")]
        assert follow
        for addr, m in follow:
            assert first_from[str(m["To"])] == addr and not list(m.iter_attachments())


def test_late_bounces_of_older_e_mails_do_not_count_in_a_fresh_start(tmp_path):
    """5 Dec 2026: after a bounce pause, bounces of e-mails sent BEFORE it arrived and paused the mailbox again at
    once ("bounces 5 of 3" in cg status). A bounce counts against the time its e-mail was sent."""
    store = Store(str(tmp_path / "o.sqlite"))
    addr, t0 = "sender1@gmail.com", 1_800_000_000.0
    for i in range(5):                                  # five e-mails, then the fresh start
        email = f"old{i}@clinic{i}.example"
        store.conn.execute("INSERT INTO threads(email,lead_key,mailbox,stage,step,first_sent,last_sent,updated_at) "
                           "VALUES(?,?,?,?,?,?,?,?)", (email, f"k{i}", addr, "active", 1, t0, t0, t0))
        store.conn.execute("INSERT INTO sends(email,lead_key,mailbox,step,sent_at,day,status) VALUES(?,?,?,?,?,?,?)",
                           (email, f"k{i}", addr, 1, t0, "2026-12-04", "sent"))
    store.set_box(addr, bounce_from=t0 + 3600)
    store.conn.execute("INSERT INTO sends(email,lead_key,mailbox,step,sent_at,day,status) VALUES(?,?,?,?,?,?,?)",
                       ("new@fresh.example", "kn", addr, 1, t0 + 7200, "2026-12-05", "sent"))
    for i in range(5):                                  # their bounces arrive after the fresh start
        store.conn.execute("INSERT INTO sends(email,lead_key,mailbox,step,sent_at,day,status) VALUES(?,?,?,?,?,?,?)",
                           (f"old{i}@clinic{i}.example", f"k{i}", addr, 1, t0 + 9000, "2026-12-05", "bounced"))
    assert ramp.bounce_window(store, addr, t0 + 10000) == (1, 0)
    assert store.bounced_since(addr, t0 - 60) == 5      # within the week they still count


def test_lead_fit_skips_suppliers_chains_and_helpdesk_inboxes_and_writes_to_a_person_first(tmp_path):
    """Relaunch, owner 11 Dec 2026: dental/medical suppliers and distributors, chains and help@/support@/
    customerservice@/marketing@ inboxes are never written to; the doctor's or manager's own address goes first."""
    from clinicreach.mail.verify import Verifier
    from clinicreach.outreach.engine import is_shop, prefer_person

    for name, country in (("ABC Dental Supplies", "IN"), ("Sharma Medical Distributors", "IN"), ("Smile Dental Lab", "IN"),
                          ("Clove Dental - Salt Lake", "IN"), ("Aspen Dental", "US"), ("Specsavers Opticians", "GB")):
        assert is_shop(name, country), name
    for name, country in (("Dr. Sen's Dental Clinic", "IN"), ("Lotus Diagnostic Centre", "IN"),
                          ("Bright Smile Dentistry", "US"), ("Woodlawn Optical", "US")):
        assert not is_shop(name, country), name
    assert prefer_person(["info@clinic.example", "dr.sen@gmail.com", "contact@clinic.example", "priya.k@clinic.example"]) \
        == ["dr.sen@gmail.com", "priya.k@clinic.example", "info@clinic.example", "contact@clinic.example"]
    v = Verifier(mx=FakeMX())
    for local in ("help", "support", "customerservice", "customer.service", "marketing"):
        assert v.check(f"{local}@clinic.example")[0] != "ok", local
    assert v.check("dr.sen@clinic.example")[0] == "ok"
    # in a run: the person's address, never the helpdesk; the supplier is left out
    clock = Clock()
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    leads = make_leads(2)
    leads[0].emails = ["info@ausbiz1.com", "dr.mehta@ausbiz1.com"]
    leads[1].business, leads[1].emails = "Austin Dental Supplies", ["owner2@ausbiz2.com"]
    store = Store(str(tmp_path / "o.sqlite"))
    engine(store, clock, [box(1)], {mb.address: mb}, leads=leads, max_emails=5).run()
    assert [str(m["To"]) for _, m in mb.sent] == ["dr.mehta@ausbiz1.com"]


def test_a_reply_counts_as_a_person_s_only_when_a_person_wrote_it(tmp_path):
    """Relaunch, owner 11 Dec 2026: ticket numbers, "we have received your request", "thank you for contacting", or an
    answer within 2 minutes of our e-mail are a machine's, never "interested"."""
    from clinicreach.outreach.classify import classify_reply

    for text in ("Thank you for contacting Smile Care. Yes, we will get back to you.", "Your request #48213 is open.",
                 "We have received your request and will revert shortly. Interested? Call us.", "[#55121] Re: hello"):
        assert classify_reply("Re: Missed calls", text) == "auto", text
    assert classify_reply("Re: Missed calls", "Yes please, send the overview.") == "positive"
    clock = Clock()
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    leads = make_leads(2)
    store = Store(str(tmp_path / "o.sqlite"))
    engine(store, clock, [box(1)], {mb.address: mb}, leads=leads, max_emails=2).run()
    sent_at = {str(m["To"]): t for t, m in mb.sent}
    quick, human = "owner1@ausbiz1.com", "owner2@ausbiz2.com"
    mb.inbox += [InboxEvent("reply", quick, "positive", "Yes, send it.", at=sent_at[quick] + 60),
                 InboxEvent("reply", human, "positive", "Yes, send it.", at=sent_at[human] + 3600)]
    clock.sleep(3600)
    code, summary = engine(store, clock, [box(1)], {mb.address: mb}, leads=leads, max_emails=0).run()
    assert summary["positive"] == 1
    assert [r["email"] for r in store.q("SELECT email FROM replies")] == [human]


def test_the_daily_report_tells_gmail_blocks_from_missing_addresses_and_shows_the_7_day_reply_rate(tmp_path):
    """Relaunch, owner 11 Dec 2026: 42 of the India mailbox's 46 "bounces" were Gmail blocking our own e-mail (5.7.1)."""
    from clinicreach import digest
    from clinicreach.outreach.classify import bounce_reason

    assert bounce_reason("550 5.7.1 Message blocked. Your message has been blocked") == "blocked"
    assert bounce_reason("550-5.1.1 The email account that you tried to reach does not exist") == "not found"
    store = Store(str(tmp_path / "o.sqlite"))
    now = 1_800_000_000.0
    rows = [("a@x.example", 1, "sent", None), ("b@x.example", 1, "sent", None), ("c@x.example", 1, "sent", None),
            ("d@x.example", 1, "sent", None), ("a@x.example", 1, "bounced", "bounce: blocked"),
            ("b@x.example", 1, "bounced", "bounce: not found"), ("c@x.example", 1, "invalid", "550 5.1.1 user unknown"),
            ("e@x.example", 1, "bounced", "bounce message")]
    for email, step, status, err in rows:
        store.conn.execute("INSERT INTO sends(email,lead_key,mailbox,step,sent_at,day,status,error) VALUES(?,?,?,?,?,?,?,?)",
                           (email, "k", "sender1@gmail.com", step, now - 3600, "2026-12-11", status, err))
    store.conn.execute("INSERT INTO replies(email,lead_key,mailbox,kind,received_at) VALUES(?,?,?,?,?)",
                       ("d@x.example", "k", "sender1@gmail.com", "positive", now - 1800))
    subject, body = digest.build(store, {"ROBOT": "india"}, now=now)
    assert "blocked by Gmail (5.7.1): 1" in body and "address not found:  2" in body and "other / unknown:    1" in body
    assert "Reply rate, last 7 days: 1 replies to 4 first e-mails = 25.0% (benchmark 5%, aim 10%" in body


def test_a_gmail_block_holds_the_clinic_and_keeps_it_off_do_not_contact(tmp_path):
    """Owner, 12 Dec 2026: when Gmail blocks our own e-mail (5.7.1) the clinic is not put on Do Not Contact as "address
    does not exist"; it is held - no more e-mails for now - and counted in the morning summary. A real bad address
    (5.1.1) goes to Do Not Contact as before; both still count as bounces for the brakes."""
    from clinicreach import digest

    clock = Clock()
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    leads = make_leads(2)
    o = outreach_config(email={"follow_up_days": [1, 2]})
    store = Store(str(tmp_path / "o.sqlite"))
    engine(store, clock, [box(1)], {mb.address: mb}, leads=leads, o=o, max_emails=2).run()
    blocked, bad = "owner1@ausbiz1.com", "owner2@ausbiz2.com"
    mb.inbox += [InboxEvent("bounce", blocked, text="blocked"), InboxEvent("bounce", bad, text="not found"),
                 InboxEvent("bounce", blocked, text="blocked")]                     # a second notice changes nothing
    clock.sleep(3600)
    engine(store, clock, [box(1)], {mb.address: mb}, leads=leads, o=o, max_emails=0).run()
    sup = store.suppressed_values()
    assert bad in sup and blocked not in sup
    assert store.thread(blocked)["stage"] == "held" and store.thread(bad)["stage"] == "bounced"
    assert [ld.status for ld in leads] == ["Held - Gmail blocked our e-mail", "Email bounced"]
    assert store.scalar("SELECT COUNT(*) FROM sends WHERE status='bounced'") == 2       # brakes see both, once each
    clock.sleep(2 * 86400)                                                            # held: no follow-up ever
    before = len(mb.sent)
    run_day(store, clock, [box(1)], {mb.address: mb}, "2026-11-13", leads=leads, o=o)
    assert not [m for _, m in mb.sent[before:] if str(m["To"]) == blocked]
    body = digest.build(store, {"ROBOT": "india"}, now=clock.now())[1]
    assert "clinics held because Gmail blocked our e-mail (not on Do Not Contact, not written to again for now): 1" in body
def test_the_laptops_ai_adds_a_suggested_answer_to_the_owners_alert_and_changes_nothing_else(tmp_path, monkeypatch):
    from clinicreach.outreach import localai

    asked = []

    def fake_help(**kw):
        asked.append(kw)
        return {"reads_as": "question", "summary": "They ask about prices.", "suggested": "Hi, happy to explain.\n\nRavik"}

    monkeypatch.setattr(localai, "enabled", lambda: True)
    monkeypatch.setattr(localai, "reply_help", fake_help)
    client, session = sheet({"Leads US": [lead_row(1)]})
    clock = Clock()
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    engine(store, clock, [box(1)], {mb.address: mb}, client=client, max_emails=1).run()
    mb.inbox.append(InboxEvent("reply", "owner1@business1.com", "positive", "Do you have prices?"))
    clock.sleep(3600)
    code, summary = engine(store, clock, [box(1)], {mb.address: mb}, client=client, max_emails=0).run()
    assert summary["positive"] == 1                                   # the robot's own decision stands
    alert = [m for _, m in mb.sent if str(m["To"]) == "owner@example.org"]
    text = body_text(alert[0])
    assert "The laptop's AI reads this as: asks a question - They ask about prices." in text
    assert "Hi, happy to explain." in text
    assert asked[0]["their_text"] == "Do you have prices?" and "medical claim" in asked[0]["rules"]


def test_without_the_laptops_ai_the_alert_is_as_before(tmp_path, monkeypatch):
    monkeypatch.delenv("LOCAL_AI_URL", raising=False)
    client, session = sheet({"Leads US": [lead_row(1)]})
    clock = Clock()
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    engine(store, clock, [box(1)], {mb.address: mb}, client=client, max_emails=1).run()
    mb.inbox.append(InboxEvent("reply", "owner1@business1.com", "positive", "Do you have prices?"))
    clock.sleep(3600)
    engine(store, clock, [box(1)], {mb.address: mb}, client=client, max_emails=0).run()
    alert = [m for _, m in mb.sent if str(m["To"]) == "owner@example.org"]
    assert "laptop" not in body_text(alert[0])
