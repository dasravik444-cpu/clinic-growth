"""The mailboxes (SMTP/IMAP and Outlook through Microsoft Graph), the address checker, the text check."""
from __future__ import annotations

import base64
import email
import json
import re
import smtplib
from email import policy

import pytest
from outreach_helpers import SENDER, FakeMX, outreach_config

from clinicreach import settings as S
from clinicreach.mail import build_message, open_mailbox
from clinicreach.mail.base import classify_smtp_error
from clinicreach.mail.dnscheck import check_domain
from clinicreach.mail.lint import lint
from clinicreach.mail.outlook import GraphMailbox, LoginNeeded
from clinicreach.mail.smtp import SmtpMailbox
from clinicreach.mail.verify import Verifier
from clinicreach.outreach import templates as T
from clinicreach.outreach.classify import classify_reply, wants_overview
from clinicreach.outreach.leads import Lead


def message(to="owner@biz.com", **kw):
    return build_message(sender_name="Asha Rao", sender_addr="me@gmail.com", to=to, subject="hello", body="Hi there", **kw)


# ------------------------------------------------------------------ SMTP / IMAP
class FakeSMTP:
    script: dict = {}
    sent: list = []
    logins: list = []

    def __init__(self, host, port, timeout=None):
        self.host = host

    def ehlo(self): pass
    def starttls(self, context=None): pass
    def quit(self): pass

    def login(self, user, password):
        FakeSMTP.logins.append((user, password))
        if password == "wrongpassword":
            raise smtplib.SMTPAuthenticationError(534, b"5.7.9 Application-specific password required")

    def send_message(self, msg):
        to = str(msg["To"])
        if to in FakeSMTP.script:
            code, text = FakeSMTP.script[to]
            raise smtplib.SMTPRecipientsRefused({to: (code, text.encode())})
        FakeSMTP.sent.append(msg)
        return {}


class FakeIMAP:
    def __init__(self, messages: dict[int, bytes], validity="7"):
        self.messages, self.validity = messages, validity

    def login(self, user, password): return "OK", []
    def select(self, box, readonly=False): return "OK", []
    def logout(self): pass

    def status(self, box, what):
        return "OK", [f'"INBOX" (UIDNEXT {max(self.messages, default=0) + 1} UIDVALIDITY {self.validity})'.encode()]

    def uid(self, command, *args):
        if command == "SEARCH":
            low = int(args[1].split()[1].split(":")[0])
            return "OK", [" ".join(str(u) for u in sorted(self.messages) if u >= low).encode()]
        uids = [int(u) for u in args[0].split(",")]
        if "HEADER.FIELDS" in args[1]:
            out = []
            for u in uids:
                raw = self.messages[u]
                out.append((f"{u} (UID {u} RFC822.SIZE {len(raw)} BODY[HEADER.FIELDS] {{1}}".encode(), raw.split(b"\n\n")[0]))
                out.append(b")")
            return "OK", out
        return "OK", [(f"{uids[0]} (BODY[] {{1}}".encode(), self.messages[uids[0]]), b")"]


def raw(frm, subject, body, **headers) -> bytes:
    lines = [f"From: {frm}", f"Subject: {subject}"] + [f"{k.replace('_', '-')}: {v}" for k, v in headers.items()]
    return ("\n".join(lines) + "\n\n" + body).encode()


def test_smtp_mailbox_sends_classifies_refusals_and_explains_a_wrong_password():
    FakeSMTP.script, FakeSMTP.sent, FakeSMTP.logins = {"gone@biz.com": (550, "5.1.1 user unknown"),
                                                       "full@biz.com": (550, "5.4.5 Daily user sending limit exceeded")}, [], []
    mb = SmtpMailbox("Me@Gmail.com", "abcd efgh ijkl mnop", smtp_factory=FakeSMTP)
    assert mb.check() == "" and FakeSMTP.logins[-1] == ("me@gmail.com", "abcdefghijklmnop")
    assert mb.send(message()).ok and len(FakeSMTP.sent) == 1
    assert mb.send(message("gone@biz.com")).status == "invalid"
    assert mb.send(message("full@biz.com")).status == "limit"
    bad = SmtpMailbox("me@gmail.com", "wrongpassword", smtp_factory=FakeSMTP)
    assert "app password" in bad.check() and bad.send(message()).status == "auth"


def test_smtp_errors_are_told_apart():
    assert classify_smtp_error(550, "5.7.1 message blocked: unsolicited mail, spam policy") == "blocked"
    assert classify_smtp_error(421, "4.7.0 temporary rate limit") == "limit"
    assert classify_smtp_error(554, "5.2.252 SendAsDenied; exceeded sending limit") == "limit"
    assert classify_smtp_error(451, "4.3.0 try again later") == "temp"
    assert classify_smtp_error(550, "5.1.1 no such user") == "invalid"


def test_the_message_is_plain_text_with_an_unsubscribe_header_and_keeps_the_conversation():
    m = message(in_reply_to="<a@gmail.com>", references=["<a@gmail.com>"])
    assert m.get_content_type() == "text/plain" and m["List-Unsubscribe"] == "<mailto:me@gmail.com?subject=unsubscribe>"
    assert m["In-Reply-To"] == "<a@gmail.com>" and m["Message-ID"].endswith("@gmail.com>")
    assert "http" not in m.as_string().split("\n\n", 1)[1]


def test_imap_scan_reads_only_what_concerns_us_and_starts_from_now():
    msgs = {5: raw("old@x.com", "old", "before we started")}
    imap = FakeIMAP(msgs)
    mb = SmtpMailbox("me@gmail.com", "x", imap_factory=lambda: imap)
    events, cursor = mb.scan(known_emails={"owner@biz.com"}, known_msgids={}, cursor={})
    assert events == [] and cursor == {"uid": 5, "validity": "7"}          # the first look reads nothing old
    msgs[6] = raw("Dana <owner@biz.com>", "Re: hello", "Yes please, send it.\n\nOn Mon, Asha wrote:\n> Hi there")
    msgs[7] = raw("friend@private.com", "lunch?", "private mail, never opened")
    msgs[8] = raw("Mail Delivery Subsystem <mailer-daemon@googlemail.com>", "Delivery Status Notification (Failure)",
                  "Address not found: gone@biz.com does not exist", X_Failed_Recipients="gone@biz.com")
    msgs[9] = raw("other@biz2.com", "Re: hi", "No thanks, remove us.", In_Reply_To="<m1@gmail.com>")
    msgs[10] = raw("owner@biz3.com", "Automatic reply: hello", "I am out of the office.", Auto_Submitted="auto-replied")
    events, cursor = mb.scan(known_emails={"owner@biz.com", "gone@biz.com", "owner@biz3.com", "first@biz2.com"},
                             known_msgids={"<m1@gmail.com>": "first@biz2.com"}, cursor=cursor)
    got = {(e.kind, e.email, e.reply_kind) for e in events}
    assert got == {("reply", "owner@biz.com", "positive"), ("bounce", "gone@biz.com", ""),
                   ("reply", "first@biz2.com", "negative"), ("reply", "owner@biz3.com", "auto")}
    assert next(e for e in events if e.email == "owner@biz.com").text == "Yes please, send it."
    assert cursor["uid"] == 10


# ------------------------------------------------------------------ Outlook (Microsoft Graph)
class Resp:
    def __init__(self, status, payload=None):
        self.status_code, self._p = status, payload or {}
        self.text = json.dumps(self._p)

    def json(self):
        return self._p


class FakeGraph:
    """Microsoft's sign-in and Graph mail endpoints, as far as the mailbox uses them."""

    def __init__(self):
        self.calls, self.drafts, self.sent, self.inbox = [], {}, [], []
        self.pending, self.fail_send, self.refresh_ok = 1, None, True

    def post(self, url, data=None, timeout=None):
        return self.request("POST", url, data=data)

    def request(self, method, url, headers=None, data=None, timeout=None, **kw):
        self.calls.append((method, url))
        if url.endswith("/devicecode"):
            return Resp(200, {"device_code": "dev", "user_code": "ABCD-1234", "interval": 1, "expires_in": 900,
                              "verification_uri": "https://microsoft.com/devicelogin"})
        if url.endswith("/token"):
            if data.get("grant_type") == "refresh_token":
                return Resp(200, {"access_token": "at2", "expires_in": 3600}) if self.refresh_ok else \
                    Resp(400, {"error": "invalid_grant", "error_description": "AADSTS70000: expired"})
            if self.pending:
                self.pending -= 1
                return Resp(400, {"error": "authorization_pending"})
            return Resp(200, {"access_token": "at1", "refresh_token": "rt1", "expires_in": 3600})
        assert (headers or {}).get("Authorization", "").startswith("Bearer at")
        if url.endswith("/me?$select=mail,userPrincipalName"):
            return Resp(200, {"mail": "me@outlook.com", "userPrincipalName": "me@outlook.com"})
        if method == "POST" and url.endswith("/me/messages"):
            assert headers["Content-Type"] == "text/plain"
            msg = email.message_from_bytes(base64.b64decode(data), policy=policy.default)
            mid = f"d{len(self.drafts) + 1}"
            self.drafts[mid] = msg
            return Resp(201, {"id": mid, "internetMessageId": f"<{mid}@outlook.com>"})
        if method == "POST" and url.endswith("/send"):
            if self.fail_send:
                return Resp(*self.fail_send)
            self.sent.append(self.drafts[url.split("/")[-2]])
            return Resp(202)
        if method == "DELETE":
            self.drafts.pop(url.split("/")[-1], None)
            return Resp(204)
        if method == "GET" and "/mailFolders/inbox/messages" in url:
            assert headers["Prefer"] == 'outlook.body-content-type="text"'
            return Resp(200, {"value": self.inbox})
        return Resp(404, {"error": {"code": "NotFound", "message": url}})


def graph_message(frm, subject, body, when="2027-02-01T16:00:00Z", headers=None):
    return {"id": f"id-{frm}", "subject": subject, "receivedDateTime": when, "body": {"content": body},
            "from": {"emailAddress": {"address": frm, "name": frm.split("@")[0]}},
            "internetMessageHeaders": [{"name": k, "value": v} for k, v in (headers or {}).items()]}


def test_outlook_signs_in_with_a_code_sends_through_a_draft_and_reads_replies(tmp_path):
    g = FakeGraph()
    clock = [1_800_000_000.0]
    mb = GraphMailbox("me@outlook.com", "client-id", http=g, token_path=tmp_path / "outlook-2.json", index=2,
                      now_fn=lambda: clock[0], sleep_fn=lambda s: clock.__setitem__(0, clock[0] + s))
    assert mb.send(message()).status == "auth" and "cg outlook-login 2" in mb.check()      # not signed in yet
    flow = mb.start_login()
    assert flow["user_code"] == "ABCD-1234"
    mb.finish_login(flow)
    assert json.loads((tmp_path / "outlook-2.json").read_text())["refresh_token"] == "rt1"
    assert oct((tmp_path / "outlook-2.json").stat().st_mode)[-3:] == "600"
    assert mb.check() == ""
    res = mb.send(message("owner@biz.com"))
    assert res.ok and res.msgid == "<d1@outlook.com>" and str(g.sent[0]["To"]) == "owner@biz.com"
    assert g.sent[0]["List-Unsubscribe"] and g.sent[0].get_content().strip() == "Hi there"
    # the sign-in renews by itself after an hour
    clock[0] += 4000
    assert mb.send(message("two@biz.com")).ok and ("POST", "https://login.microsoftonline.com/common/oauth2/v2.0/token") in g.calls
    # limits and blocks are told apart; a failed send leaves no draft behind
    g.fail_send = (429, {"error": {"code": "ApplicationThrottled", "message": "Too many requests"}})
    assert mb.send(message("three@biz.com")).status == "limit" and len(g.drafts) == 2
    g.fail_send = (403, {"error": {"code": "ErrorMessageSubmissionBlocked", "message": "account flagged for outbound spam"}})
    assert mb.send(message("four@biz.com")).status == "blocked"
    g.fail_send = None
    # reading: first look starts from now; then replies and bounces of our conversations only
    events, cursor = mb.scan(known_emails={"owner@biz.com"}, known_msgids={}, cursor={})
    assert events == [] and cursor["since"].endswith("Z")
    g.inbox = [graph_message("owner@biz.com", "Re: hello", "Sure, tell me more."),
               graph_message("stranger@x.com", "hi", "not ours"),
               graph_message("postmaster@outlook.com", "Undeliverable: hello", "Delivery has failed to gone@biz.com",
                             when="2027-02-01T17:00:00Z")]
    events, cursor = mb.scan(known_emails={"owner@biz.com", "gone@biz.com"}, known_msgids={}, cursor=cursor)
    assert {(e.kind, e.email, e.reply_kind) for e in events} == {("reply", "owner@biz.com", "positive"),
                                                                 ("bounce", "gone@biz.com", "")}
    assert cursor == {"since": "2027-02-01T17:00:00Z"}
    # an expired sign-in asks for a new one, plainly
    g.refresh_ok = False
    clock[0] += 4000
    res = mb.send(message())
    assert res.status == "auth" and "cg outlook-login 2" in res.detail
    with pytest.raises(LoginNeeded):
        mb._access()


def test_mailboxes_come_from_the_settings(tmp_path, monkeypatch):
    f = tmp_path / "settings.txt"
    f.write_text("SENDER_NAME=Asha\nMAILBOX_1=gmail\nMAILBOX_1_ADDRESS=a@gmail.com\nMAILBOX_1_PASSWORD=abcd efgh\n"
                 "MAILBOX_2=outlook\nMAILBOX_2_ADDRESS=b@outlook.com\nOUTLOOK_CLIENT_ID=cid-1\n"
                 "MAILBOX_3=smtp\nMAILBOX_3_ADDRESS=hello@mydomain.com\nMAILBOX_3_PASSWORD=pw\n"
                 "MAILBOX_3_SMTP_HOST=smtp.zoho.com\nMAILBOX_3_IMAP_HOST=imap.zoho.com\nMAILBOX_3_MAX_PER_DAY=150\n"
                 "MAILBOX_4=gmail\nMAILBOX_4_ADDRESS=c@gmail.com\n# a comment\nMARKETS=us, gb\n")
    monkeypatch.setenv("WR_SECRETS_DIR", str(tmp_path))
    st = S.load(f, env={})
    boxes = S.mailboxes(st)
    assert [(b.index, b.kind, b.address) for b in boxes] == [(1, "gmail", "a@gmail.com"), (2, "outlook", "b@outlook.com"),
                                                             (3, "smtp", "hello@mydomain.com"), (4, "gmail", "c@gmail.com")]
    assert boxes[0].password == "abcdefgh" and boxes[0].smtp_host == "smtp.gmail.com"
    assert [b.problem() for b in boxes[:3]] == ["", "", ""] and "PASSWORD is missing" in boxes[3].problem()
    assert boxes[2].max_per_day == 150
    assert isinstance(open_mailbox(boxes[1]), GraphMailbox) and isinstance(open_mailbox(boxes[2]), SmtpMailbox)
    from clinicreach.outreach import config as C

    assert C.load(settings={**st, "ROBOT": "intl"})["markets"] == ["us", "gb"]
    india = C.load(settings={**st, "ROBOT": "india"})      # the India robot never works the other countries
    assert india["markets"] == [] and india["markets_elsewhere"] == ["us", "gb"]


# ------------------------------------------------------------------ the address checker and the text check
def test_addresses_that_would_bounce_or_annoy_are_refused_before_sending():
    v = Verifier(mx=FakeMX(dead=["deadsite.com"]))
    assert v.check("owner@goodgym.com") == ("ok", "")
    assert v.check("info@goodgym.com")[0] == "ok"                  # a small business's info@ is its inbox
    for bad in ("noreply@goodgym.com", "owner@gmial.com", "owner@deadsite.com", "x@mailinator.com", "not-an-address",
                "you@yourdomain.com", "postmaster@goodgym.com", "privacy@goodgym.com"):
        assert v.check(bad)[0] == "bad", bad
    assert v.check("careers@goodgym.com")[0] == "risky"


def test_every_email_we_can_send_passes_our_own_spam_check():
    from clinicreach.cli import sample_leads, text_problems
    from outreach_helpers import markets

    o = outreach_config()
    ms = markets("us", "gb", "ie")
    assert text_problems(o, ms) == []
    assert len({T.first_email(ld, o)[1] for ld in sample_leads(ms)}) >= 15       # the wording really differs
    # and the check does catch what it should
    assert lint("FREE OFFER!!!", "Click here http://x.com to buy now. Guaranteed, only $99!", footer="")


def test_us_emails_carry_the_postal_address_and_a_way_to_say_no():
    o = outreach_config()
    lead = Lead(key="k1", lead_id="AUS-1", business="Lotus Dental", category_key="dental", emails=["a@b.com"],
                market="us", country="US", tz="America/Chicago", city="Austin", person="Maria Lopez (owner)",
                usp="Gentle family dentistry on Sixth Street since 2011")
    subject, body = T.first_email(lead, o)
    assert body.startswith("Hi Maria,") and '"Gentle family dentistry on Sixth Street since 2011"' in body
    assert "12 Park Street, Kolkata 700016, India" in body and 'Reply "no" and I won\'t write again.' in body
    assert "business offer from Aurenflow. Not interested?" in body and "Lotus Dental" in subject
    assert "never gives medical advice" in body and "dentist" in body
    assert T.category_group("fertility_women") == "women" and T.category_group("ortho_physio") == "physio"
    assert T.category_group("clinic") == "default" and T.category_group("doctor") == "doctor"


def test_no_email_offers_reviews_or_makes_medical_claims():
    """One wording goes to every country, and in India a doctor may not ask patients for reviews."""
    o = outreach_config()
    for key in ("dental", "skin", "eye", "fertility_women", "ortho_physio", "doctor", "clinic", "diagnostics", "mind",
                "ayush", "speech"):
        for n in range(12):
            lead = Lead(key=f"k-{key}-{n}", business="Sample Clinic", category_key=key, country="IN", market="in",
                        city="Kolkata", emails=["a@b.com"])
            texts = [T.first_email(lead, o)[1]] + [T.follow_up(lead, o, i) for i in (1, 2, 3)] + \
                    [T.whatsapp_text(lead, o, "cold"), T.auto_reply(lead, o)]
            for text in texts:
                low = text.lower()
                assert not re.search(r"\b(google|review request|reviews|ratings?|stars?)\b", low), text
                assert not re.search(r"\b(guarantee\w*|cures?|heals?)\b", low) and "{" not in text, text
    india = T.first_email(Lead(key="k-in", business="Sample Clinic", category_key="doctor", country="IN", market="in",
                               city="Kolkata", emails=["a@b.com"]), o)[1]
    assert "I came across Sample Clinic" in india or "Sample Clinic came up" in india or "I found Sample Clinic" in india


def test_only_a_clear_yes_gets_the_overview_automatically():
    for yes in ("Yes", "yes please", "Sure, send it over", "Sounds good, please send the overview",
                "Interested. Send me details", "ok", "Tell me more", "Please send more information"):
        assert wants_overview(yes), yes
    for other in ("Not sure what this is", "No thanks", "How did you get this address?", "We already have a system",
                  "Who are you?", "", "What does it cost? I don't want a subscription", "stop"):
        assert not wants_overview(other), other
    assert classify_reply("Re: x", "Unsubscribe me please") == "negative"
    assert classify_reply("Re: x", "How much is it?") == "positive"
    assert classify_reply("Automatic reply", "I'm away") == "auto"


def test_dns_check_tells_what_a_sending_domain_is_missing():
    class R:
        def __init__(self, records):
            self.records = records

        def resolve(self, name, kind):
            if (name, kind) not in self.records:
                raise LookupError(name)
            return self.records[(name, kind)]

    class Txt:
        def __init__(self, s):
            self.strings = [s.encode()]

    class Mx:
        exchange = "aspmx.l.google.com."

    good = R({("mydomain.com", "MX"): [Mx()], ("mydomain.com", "TXT"): [Txt("v=spf1 include:_spf.google.com ~all")],
              ("google._domainkey.mydomain.com", "TXT"): [Txt("v=DKIM1; k=rsa; p=MIIB")],
              ("_dmarc.mydomain.com", "TXT"): [Txt("v=DMARC1; p=none")]})
    assert all(ok for _, ok, _ in check_domain("mydomain.com", good))
    bare = {what: ok for what, ok, _ in check_domain("hello@bare.com", R({("bare.com", "MX"): [Mx()]}))}
    assert bare == {"MX": True, "SPF": False, "DKIM": False, "DMARC": False}
    assert check_domain("someone@gmail.com")[0][1] is True


def test_typing_mistakes_in_the_mailbox_settings_are_caught():
    st = {"MAILBOX_1": "gmail", "MAILBOX_1_ADDRESS": "a@gmail.com", "MAILBOX_1_PASSWORD": "x",
          "MAILBOX_2": "gmail", "MAILBOX_2_ADDRESS": "b@gmaio.com", "MAILBOX_2_PASSWORD": "x",
          "MAILBOX_4": "outlook", "MAILBOX_4_ADDRESS": "c@outlook.in", "MAILBOX_5": "outlook",
          "MAILBOX_5_ADDRESS": "C@outlook.in", "OUTLOOK_CLIENT_ID": "cid"}
    problems = {b.index: b.problem() for b in S.mailboxes(st)}
    assert problems[1] == "" and problems[4] == ""
    assert problems[2] == "gmaio.com looks mistyped - did you mean gmail.com?"
    assert problems[5] == "the same address as mailbox 4: each mailbox needs its own address"


def test_a_clinic_named_after_a_doctor_is_written_to_the_doctor():
    o = outreach_config()
    lead = Lead(key="k-dr", business="Dr. Rakesh Fictionrai - Best Orthopedic Surgeon", category_key="ortho_physio",
                country="IN", market="in", city="Kolkata", emails=["a@b.com"])
    body = T.first_email(lead, o)[1]
    assert body.startswith("Dear Dr. Rakesh Fictionrai,") and "team" not in body.split("\n")[0]
    assert "Dr. Rakesh Fictionrai's clinic" in body
    plain = Lead(key="k-pl", business="Smile Care Dental Studio", category_key="dental", country="IN", market="in",
                 city="Kolkata", emails=["a@b.com"])
    assert "Smile Care Dental Studio" in T.first_email(plain, o)[1]
    assert T.doctor_of("Dr. Sen's Dental Clinic") == "" and T.doctor_of("Dr Testwala Dental Care") == ""


def test_the_whatsapp_number_is_in_the_first_and_last_e_mail_when_set():
    o = outreach_config()
    lead = Lead(key="k-wa", business="Smile Care Dental Studio", category_key="dental", country="IN", market="in",
                city="Kolkata", emails=["a@b.com"])
    phone = SENDER["phone"]
    first = T.first_email(lead, o)[1]
    # relaunch, 11 Dec 2026: the first e-mail ends with the one question; the number is in its signature
    assert "Shall I send the 2-page overview?\n" in first and f"WhatsApp / phone: {phone}" in first
    assert f"or message me on WhatsApp: {phone}." in T.follow_up(lead, o, 2)
    bare = outreach_config(sender={**SENDER, "phone": ""})
    assert "WhatsApp / phone" not in T.first_email(lead, bare)[1]
    assert "message me on WhatsApp" not in T.follow_up(lead, bare, 2)


def test_the_two_robots_share_the_sheet_and_nothing_else():
    from clinicreach.outreach import config as C

    st = {"MARKETS": "in,us,gb", "WR_SHEET_ID": "same-sheet"}
    india, intl = C.load(settings={**st, "ROBOT": "india"}), C.load(settings={**st, "ROBOT": "intl"})
    assert india["markets"] == ["in"] and intl["markets"] == ["us", "gb"]
    assert india["tabs"]["outreach"] == "Outreach" and intl["tabs"]["outreach"] == "Outreach Intl"
    assert intl["tabs"]["dashboard"] == "Dashboard Intl" and intl["tabs"]["preview"] == "Email Preview Intl"
    assert india["tabs"]["dnc"] == intl["tabs"]["dnc"] == "Do Not Contact"      # a "stop" counts for both
    assert len(set(intl["tabs"].values()) & set(india["tabs"].values())) == 1
    assert intl["email"]["day_tz"] == "America/New_York" and india["email"]["day_tz"] == "Asia/Kolkata"
    assert C.load(settings={"ROBOT": "intl"})["markets"] == ["us", "gb"]         # no MARKETS line yet


def test_which_robot_comes_from_the_setting_or_the_folder(monkeypatch):
    from clinicreach import settings as S

    monkeypatch.delenv("CG_ROBOT", raising=False)
    assert S.robot({"ROBOT": "intl"}) == "intl" and S.robot({"ROBOT": "india"}) == "india"
    monkeypatch.setattr(S, "ROOT", S.Path("/root/clinicgrowth-intl"))
    assert S.robot({}) == "intl"
    monkeypatch.setattr(S, "ROOT", S.Path("/root/clinicgrowth"))
    assert S.robot({}) == "india"


def test_subjects_and_names_read_as_a_person_would_write_them():
    """29 Nov 2026: a listing title went into a subject whole ("calls Dr. X, Consultant Dermatologist misses")."""
    from clinicreach.outreach.leads import Lead
    from clinicreach.outreach import config as C
    from clinicreach.outreach.templates import short_business, subject_for

    assert short_business("Orocare Dental Hub Behala - Root Canal Treatment | Orthodontic Braces") == "Orocare Dental Hub Behala"
    assert short_business("SMILE POINT | Multi Speciality Dental Clinic") == "Smile Point"
    assert short_business("Crescent Orthodontics: A Multi-speciality Dental Clinic") == "Crescent Orthodontics"
    assert short_business("Smile-Care Dental Clinic") == "Smile-Care Dental Clinic"        # a hyphen inside a name stays
    o = C.load(settings={"MARKETS": "in"})
    for k in range(12):
        s = subject_for(Lead(key=f"k{k}", business="Dr. Anal Fictionaya, Consultant Dermatologist", category_key="skin",
                             country="IN", market="in"), o)
        assert s[0].isupper() and "Consultant" not in s and "Dr. Anal Fictionaya" in s, s


def test_with_the_pdf_attached_every_text_still_passes_the_check():
    from clinicreach import cli
    from clinicreach.outreach import config as C

    for attach in ("yes", "no"):
        o = C.load(settings={"MARKETS": "in", "ATTACH_PDF": attach, "SENDER_NAME": "Ravi", "SENDER_BUSINESS": "Aurenflow",
                             "SENDER_PHONE": "+91 00000 00000", "POSTAL_ADDRESS": "Kolkata, India"})
        assert cli.text_problems(o, C.load_markets(o["markets"])) == [], attach


def test_the_wider_audience_gets_its_own_wording():
    """India, 30 Nov 2026: labs, psychologists, homeopathy/ayurveda and hearing clinics are written to as what they are."""
    o = outreach_config()
    assert [T.category_group(k) for k in ("diagnostics", "mind", "ayush", "speech")] == \
        ["diagnostics", "mind", "ayush", "speech"]
    lab = Lead(key="k-lab", business="Sample Diagnostics", category_key="diagnostics", country="IN", market="in",
               city="Kolkata", emails=["a@b.com"])
    body = T.first_email(lab, o)[1]
    assert "diagnostic centres" in body and "sample collection" in body and "never gives medical advice" in body
    mind = T.first_email(Lead(key="k-mind", business="Sample Counselling", category_key="mind", country="IN",
                              market="in", city="Kolkata", emails=["a@b.com"]), o)[1]
    assert "session" in mind and "no detail in the message" in mind
    # relaunch, 11 Dec 2026: the ads are the last follow-up's one new fact
    assert "WhatsApp, Facebook and Instagram ads" in T.follow_up(lab, o, 2)


def test_the_world_robot_s_new_practices_get_their_own_words_and_the_ads_offer():
    from clinicreach.outreach import config as C
    from clinicreach.outreach import templates as T
    from clinicreach.outreach.leads import Lead

    o = C.load(settings={"ROBOT": "intl", "MARKETS": "us", "SENDER_NAME": "Asha", "SENDER_BUSINESS": "B",
                         "POSTAL_ADDRESS": "1 Road, Town"})
    for key, group, word in (("aesthetic_wellness", "wellness", "med spas"), ("mental_health", "therapy", "counselling"),
                             ("holistic", "holistic", "acupuncture"), ("vision_hearing", "hearing", "hearing practices")):
        assert T.category_group(key) == group
        lead = Lead(key=f"k-{key}", lead_id="NYC-1", business="Bright Practice", category_key=key, category_label="x",
                    emails=["a@b.com"], market="us", country="US", city="New York")
        subject, body = T.first_email(lead, o)
        assert word in body.lower() and not lint(subject, body, footer=T.context(lead, o)["footer"])
        assert "lead-generation ad campaigns on Google, Facebook, Instagram and WhatsApp" in T.follow_up(lead, o, 2)
    india = Lead(key="k-in", lead_id="CCU-1", business="Smile Dental", category_key="dental", category_label="x",
                 emails=["a@b.in"], market="in", country="IN", city="Kolkata")
    # India (owner, 30 Nov 2026): the ads too, but never the word Google in an Indian e-mail
    fu = T.follow_up(india, o, 2)
    assert "WhatsApp, Facebook and Instagram ads" in fu and "google" not in fu.lower()



def test_the_relaunch_e_mails_are_short_with_one_offer_no_pdf_and_end_with_the_one_question():
    """Owner, 11 Dec 2026: 714 e-mails, 0 replies. Every first e-mail under 90 words, one offer, no attachment, ending
    "Shall I send the 2-page overview?"; 3 e-mails in all on days 0, 4 and 9, each follow-up adding one new fact."""
    from clinicreach.mail.lint import body_without_footer, words
    from clinicreach.outreach import config as C

    long_name = "Bright Smile Dental Studio and Implant Centre of Salt Lake"
    usp = "Calm, painless dental care for the whole family, close to home, 7 days"
    for robot, market, country in (("india", "in", "IN"), ("intl", "us", "US"), ("intl", "gb", "GB")):
        o = C.load(settings={"ROBOT": robot, "MARKETS": market, "ATTACH_PDF": "yes", "SENDER_NAME": "Ravik Das",
                             "SENDER_BUSINESS": "Aurenflow", "SENDER_PHONE": "+91 90000 00000",
                             "POSTAL_ADDRESS": "1 Road, Kolkata"})
        assert o["email"]["follow_up_days"] == [4, 9] and not o["email"]["attach_overview"]
        for key in list(T.GROUPS) + ["doctor"]:
            for name, line in (("Dr. Sen Clinic", ""), (long_name, usp)):
                lead = Lead(key=f"k-{key}-{name}", lead_id="X-1", business=name, category_key=key, country=country,
                            market=market, city="Kolkata", emails=["a@b.com"], usp=line)
                footer = T.context(lead, o)["footer"]
                subject, body = T.first_email(lead, o)
                main = body_without_footer(body, footer)
                assert words(main) < 90 and main.split("\n\n")[-2].strip() == "Shall I send the 2-page overview?", main
                assert len(subject) <= 60 and not lint(subject, body, footer=footer)
                fu1, fu2 = T.follow_up(lead, o, 1), T.follow_up(lead, o, 2)
                assert "One number to consider" in fu1 and ("ads" in fu2 or "ad campaigns" in fu2)
                for fu in (fu1, fu2):
                    assert words(body_without_footer(fu, footer)) < 90 and not lint(subject, fu, footer=footer,
                                                                                    follow_up=True)


def test_cg_bounces_tells_gmail_blocks_from_bad_addresses_and_changes_nothing():
    """Owner, 12 Dec 2026: count the Do Not Contact entries that were Gmail blocking us (5.7.1), not bad addresses."""
    msgs = {
        1: raw("Mail Delivery Subsystem <mailer-daemon@googlemail.com>", "Delivery Status Notification (Failure)",
               "Message blocked. Your message to blocked@clinic.example has been blocked. 550 5.7.1",
               X_Failed_Recipients="blocked@clinic.example"),
        2: raw("Mail Delivery Subsystem <mailer-daemon@googlemail.com>", "Delivery Status Notification (Failure)",
               "Address not found: gone@clinic.example does not exist. 550 5.1.1", X_Failed_Recipients="gone@clinic.example"),
        3: raw("Dana <owner@clinic.example>", "Re: hello", "Yes please"),
    }

    class SearchIMAP(FakeIMAP):
        def uid(self, command, *args):
            if command == "SEARCH":
                who = args[1].split('"')[1]
                return "OK", [" ".join(str(u) for u, m in self.messages.items() if who.encode() in m.lower()).encode()]
            return super().uid(command, *args)

    mb = SmtpMailbox("me@gmail.com", "x", imap_factory=lambda: SearchIMAP(msgs))
    got = mb.bounce_notices({"blocked@clinic.example", "gone@clinic.example", "never@clinic.example"})
    assert got == {"blocked@clinic.example": {"blocked"}, "gone@clinic.example": {"not found"}}
