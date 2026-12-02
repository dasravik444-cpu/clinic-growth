"""Addresses from open map data are checked on the clinic's own website before the first e-mail (owner, 2 Dec 2026:
19 of the India robot's first 45 e-mails bounced, Gmail stopped the mailbox three days running). All sites, clinics
and addresses here are invented."""
from __future__ import annotations

from helpers import FakeHttp
from outreach_helpers import Clock, FakeMailbox, box, engine, make_leads, outreach_config

from clinicreach.outreach import confirm
from clinicreach.outreach.store import Store

ROBOTS_OK = (200, "User-agent: *\nAllow: /\n", "text/plain")


def page(title: str, body: str):
    return (200, f"<html><head><title>{title}</title></head><body>{body}</body></html>", "text/html")


SITES = {
    # the map's address is on the site: still theirs
    "https://lotusdental.example/": page("Lotus Dental Care", 'Dental clinic in Salt Lake. '
                                           '<a href="mailto:lotusdental@gmail.com">lotusdental@gmail.com</a>'),
    # the site shows another address: the current one
    "https://apexsmile.example/": page("Apex Smile Studio", 'Write to <a href="mailto:'
                                           'appointments@apexsmile.example">appointments@apexsmile.example</a>'),
    # a site with no address at all
    "https://brightteeth.example/": page("Bright Teeth Point", "Call us to book a visit."),
    # a site with no address, but the map's address is on the clinic's own domain
    "https://pearldental.example/": page("Pearl Dental Centre", "Call us to book a visit."),
}


def router(method, url, params, data):
    if url in SITES:
        return SITES[url]
    if url.endswith("/robots.txt"):
        return ROBOTS_OK
    return (404, "not found", "text/html")


def map_leads():
    leads = make_leads(5, prefix="CCU", tz="Asia/Kolkata", market="in", country="IN", city="Kolkata")
    emails = ["lotusdental@gmail.com", "oldapex@gmail.com", "brightteeth@gmail.com", "info@pearldental.example",
              "ivorydental@gmail.com"]
    sites = ["https://lotusdental.example/", "https://apexsmile.example/", "https://brightteeth.example/", "https://pearldental.example/", ""]
    names = ["Lotus Dental Care", "Apex Smile Studio", "Bright Teeth Point", "Pearl Dental Centre", "Ivory Dental Room"]
    for lead, addr, site, name in zip(leads, emails, sites, names):                # the last one has no website
        lead.business, lead.emails, lead.website = name, [addr], site
        lead.email_sources = "Overture Maps (open data)"
    return leads


def test_the_website_decides_which_address_gets_the_first_e_mail():
    http = FakeHttp(router)
    got = {}
    for lead in map_leads():
        check = confirm.check_site(http, lead)
        got[lead.lead_id] = (check.result, confirm.addresses(lead, check))
    assert got == {
        "CCU-1": ("confirmed", ["lotusdental@gmail.com"]),
        "CCU-2": ("site_email", ["appointments@apexsmile.example"]),
        "CCU-3": ("no_email", []),                                  # a Gmail address nothing confirms: held back
        "CCU-4": ("no_email", ["info@pearldental.example"]),      # on the clinic's own web domain: still tried
        "CCU-5": ("no_site", []),
    }


def test_the_india_robot_sends_only_to_confirmed_addresses_and_reads_each_site_once(tmp_path, monkeypatch):
    import outreach_helpers

    from clinicreach.outreach import config as C

    monkeypatch.setitem(outreach_helpers._MARKETS, "in", C.load_market("in"))
    o = outreach_config()
    o["email"]["confirm_open_data"] = True
    clock = Clock("2026-12-02 11:00", "Asia/Kolkata")
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    http = FakeHttp(router)
    leads = map_leads()
    totals = {"sites_read": 0, "site_address_used": 0}
    for _ in range(5):                                 # five hourly runs in the clinics' working hours
        code, summary = engine(store, clock, [box(1)], {mb.address: mb}, leads=leads, codes=("in",), o=o,
                               http=http).run()
        for k in totals:
            totals[k] += summary[k]
        clock.sleep(3600)
    sent = sorted(str(m["To"]) for _, m in mb.sent if str(m["To"]) != "owner@example.org")
    assert sent == ["appointments@apexsmile.example", "info@pearldental.example", "lotusdental@gmail.com"]
    assert totals == {"sites_read": 5, "site_address_used": 1}            # every website read once, kept after
    assert summary["held_unconfirmed"] == 2                                   # CCU-3 and CCU-5: never e-mailed


def test_tonight_s_check_reads_the_next_clinics_sites_and_sends_nothing(tmp_path):
    o = outreach_config()
    o["email"]["confirm_open_data"] = True
    clock = Clock("2026-12-02 22:30", "Asia/Kolkata")
    mb = FakeMailbox("sender1@gmail.com", clock=clock)
    store = Store(str(tmp_path / "o.sqlite"))
    eng = engine(store, clock, [], {}, leads=map_leads(), codes=("us",), o=o, http=FakeHttp(router))
    code, r = eng.precheck(10)
    assert code == 0 and r["read"] == 5 and r["waiting"] == 0 and mb.sent == []
    assert r["results"] == {"confirmed": 1, "site_email": 1, "no_email": 2, "no_site": 1}


def test_on_for_the_india_robot_off_for_the_world_robot_and_the_settings_decide():
    from clinicreach.outreach import config as C

    assert C.load(settings={"ROBOT": "india", "MARKETS": "in"})["email"]["confirm_open_data"] is True
    assert C.load(settings={"ROBOT": "intl"})["email"]["confirm_open_data"] is False
    assert C.load(settings={"ROBOT": "india", "CONFIRM_EMAILS": "no"})["email"]["confirm_open_data"] is False
    assert C.load(settings={"ROBOT": "intl", "CONFIRM_EMAILS": "yes"})["email"]["confirm_open_data"] is True
