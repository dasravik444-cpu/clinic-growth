"""17 Dec 2026 upgrade of the world robot: the offer each clinic gets follows its website, the line that says what was
seen, replies per offer, the careful sending plan, 10 mailboxes, more cities, a longer search on the laptop.
Offline, nothing is sent."""
from __future__ import annotations

import argparse
import re

import pytest
from outreach_helpers import Clock, outreach_config

from clinicreach import cli, robot
from clinicreach import settings as S
from clinicreach.digest import reply_rate_by_offer
from clinicreach.mail.lint import lint
from clinicreach.outreach import config as C
from clinicreach.outreach import templates as T
from clinicreach.outreach.leads import Lead
from clinicreach.outreach.store import Store

KINDS = ["diagnostics", "mind", "ayush", "speech", "dental", "skin", "eye", "fertility_women", "ortho_physio", "doctor", "clinic", "aesthetic_wellness",
         "mental_health", "holistic", "vision_hearing", "specialist_therapy", "urgent_care"]
SIGNALS = ["", "No online booking seen on website\nNo chat seen on website", "Online booking on website",
           "Runs Google Ads\nNo chat seen on website"]


def lead(kind="dental", signals="", website="https://brightsmile.com", email="anna@brightsmile.com", country="US",
         business="Bright Smile Dental", person="Anna Smith"):
    return Lead(key=f"k-{kind}-{signals[:9]}-{website[-5:]}-{country}-{business[:5]}", lead_id="AUS-1",
                business=business, category_key=kind, emails=[email], website=website, signals=signals,
                country=country, market=country.lower(), city="Austin", person=person)


def test_offer_follows_the_website():
    o = outreach_config()
    assert T.offer_for(lead(signals="No online booking seen on website"), o) == "receptionist"
    assert T.offer_for(lead(signals="Online booking on website"), o) == "recall"
    assert T.offer_for(lead("mental_health", "Online booking on website"), o) == ""            # no recalls for therapy
    assert T.offer_for(lead(signals="Runs Google Ads\nNo chat seen on website"), o) == "speed"
    assert T.offer_for(lead(website="", email="brightsmile@gmail.com"), o) == "website"
    assert T.offer_for(lead(signals="No online booking seen on website", country="IN"), o) == "receptionist"
    assert T.offer_name(lead(), o) == "receptionist"
    off = outreach_config(email={**C.DEFAULTS["email"], "signal_offers": False})
    assert T.offer_for(lead(signals="Online booking on website"), off) == ""


def test_the_first_line_says_only_what_was_seen():
    o = outreach_config()
    assert "book online" in T.first_email(lead(signals="No online booking seen on website"), o)[1]
    assert "already take bookings online" in T.first_email(lead(signals="Online booking on website"), o)[1] or \
        "already takes online bookings" in T.first_email(lead(signals="Online booking on website"), o)[1]
    for kind in KINDS:
        body = T.first_email(lead(kind), o)[1]
        first_par = body.split("\n\n")[1]
        assert "online" not in first_par and "website" not in first_par, body


@pytest.mark.parametrize("country", ["US", "GB", "CA", "IE", "AU", "IN"])
@pytest.mark.parametrize("kind", KINDS)
def test_every_new_email_passes_the_checks(country, kind):
    o = outreach_config()
    for signals in SIGNALS:
        for website, email in (("https://brightsmile.com", "anna@brightsmile.com"), ("", "brightsmile@gmail.com")):
            for business, person in (("Bright Smile Dental", "Anna Smith"), ("Dr Priya Raman Family Clinic", "")):
                ld = lead(kind, signals, website, email, country, business, person)
                ctx = T.context(ld, o)
                subject, body = T.first_email(ld, o)
                assert not lint(subject, body, footer=ctx["footer"]), (kind, signals, lint(subject, body,
                                                                                          footer=ctx["footer"]))
                texts = [body] + [T.follow_up(ld, o, i) for i in (1, 2, 3)]
                for i, text in enumerate(texts):
                    low = text.lower()
                    assert "{" not in text and "{" not in subject
                    assert not re.search(r"\b(review request|reviews|ratings?|stars?)\b", low), text
                    assert not re.search(r"\b(guarantee\w*|cures?|heals?)\b", low), text
                    if country == "IN":
                        assert "google" not in low, text
                    if i:
                        assert not lint(subject, text, footer=ctx["footer"], follow_up=True)


def test_safe_plan_is_a_setting_and_off_by_default():
    normal = C.load(settings={"SENDER_NAME": "Asha"}, robot="intl")
    assert normal["plan"] == "normal" and normal["ramp"]["gmail"][-1] == 500
    safe = C.load(settings={"SENDER_NAME": "Asha", "SENDING_PLAN": "safe"}, robot="intl")
    assert safe["ramp"]["gmail"] == [10, 15, 20, 25, 30, 35] and safe["ramp"]["max_24h"]["gmail"] == 40


def test_ten_mailboxes_from_settings_alone():
    st = {}
    for i in range(1, 11):
        st[f"MAILBOX_{i}"] = "gmail"
        st[f"MAILBOX_{i}_ADDRESS"] = f"box{i}@gmail.com"
        st[f"MAILBOX_{i}_PASSWORD"] = "abcd efgh ijkl mnop"
    assert len(S.mailboxes(st)) == 10


def test_cg_set_takes_the_plan(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    (tmp_path / "settings.txt").write_text("SENDER_NAME=Asha\n")
    assert cli.cmd_set(argparse.Namespace(key="SENDING_PLAN", value=["safe"])) == 0
    assert cli.cmd_set(argparse.Namespace(key="SENDING_PLAN", value=["fast"])) == 2
    assert "SENDING_PLAN=safe" in (tmp_path / "settings.txt").read_text()


def test_laptop_searches_longer(monkeypatch):
    job = robot.JOBS["leads"]
    monkeypatch.delenv("ROBOT_HOST", raising=False)
    assert robot.command(job, {})[-3:] == ["110", "--hunt-minutes", "30"]
    monkeypatch.setenv("ROBOT_HOST", "laptop")
    assert robot.command(job, {})[-3:] == ["170", "--hunt-minutes", "60"]


def test_replies_are_counted_per_offer(tmp_path):
    db = tmp_path / "outreach.sqlite"
    st = Store(str(db))
    st.conn.execute("ALTER TABLE threads DROP COLUMN offer")          # a store from before the upgrade
    st.conn.close()
    st = Store(str(db))
    now = Clock().now()
    for i, offer in enumerate(["recall", "recall", "receptionist", None]):
        st.conn.execute("INSERT INTO threads(email,lead_key,stage,step,first_sent,updated_at,offer) "
                        "VALUES(?,?,?,?,?,?,?)", (f"a{i}@x{i}.com", f"k{i}", "active", 1, now - 3600, now, offer))
    st.conn.execute("INSERT INTO replies(email,lead_key,kind,received_at) VALUES('a1@x1.com','k1','other',?)", (now,))
    rows = {name: (r, w) for name, r, w in reply_rate_by_offer(st, now)}
    assert rows["recall"] == (1, 2) and rows["receptionist"] == (0, 1) and rows["earlier e-mails"] == (0, 1)
