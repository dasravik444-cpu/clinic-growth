"""The daily summary (the owner, 1 Dec 2026: "every day at 8 a.m. ... the last 24 hours ... how many mails were sent,
how many of them were delivered, how many ... a reply, and how many ... positive replies").

Every morning the robot's "summary" job ( cg summary --send ) e-mails NOTIFY_EMAIL the last 24 hours of its own
robot: e-mails sent (first e-mails and follow-ups), delivered (sent minus bounced: Gmail does not say whether an e-mail
reached the inbox or the spam folder, and our e-mails carry no tracking pixel), replies by kind, the interested ones
to answer first, each mailbox's share and today's limit, and how the robot's jobs went.
"""
from __future__ import annotations

import time
from datetime import datetime

KINDS = ("positive", "other", "negative")


def collect(store, since: float, until: float) -> dict:
    """The numbers of one window [since, until) from the robot's memory (clinicreach/outreach/store.py)."""
    out = {"first": 0, "followup": 0, "bounced": 0, "overviews": 0, "per_box": {}, "replies": [],
           **{k: 0 for k in KINDS}}
    for r in store.q("SELECT step, status, mailbox FROM sends WHERE sent_at>=? AND sent_at<?", (since, until)):
        if r["status"] in ("sent", "invalid") and r["step"] >= 1:
            out["first" if r["step"] == 1 else "followup"] += 1
            out["per_box"][r["mailbox"]] = out["per_box"].get(r["mailbox"], 0) + 1
        elif r["status"] == "sent" and r["step"] == 0:
            out["overviews"] += 1               # the overview PDF to a business that asked for it
        if r["status"] in ("invalid", "bounced"):
            out["bounced"] += 1
    names = {r["email"]: r for r in store.q("SELECT email, business, lead_id FROM threads")}
    for r in store.q("SELECT email, kind, received_at, snippet, mailbox FROM replies WHERE received_at>=? AND "
                     "received_at<? ORDER BY received_at", (since, until)):
        if r["kind"] not in KINDS:
            continue
        out[r["kind"]] += 1
        t = names.get(r["email"])
        out["replies"].append({"kind": r["kind"], "email": r["email"], "business": t["business"] if t else "",
                               "lead_id": t["lead_id"] if t else "", "mailbox": r["mailbox"] or "",
                               "text": " ".join(str(r["snippet"] or "").split())[:300]})
    out["sent"] = out["first"] + out["followup"]
    out["delivered"] = max(0, out["sent"] - out["bounced"])
    out["replied"] = sum(out[k] for k in KINDS)
    return out


def render(d: dict, *, robot: str, since: float, until: float, tz, boxes: list[str], jobs: list[str]) -> tuple[str, str]:
    """(subject, body) of the summary e-mail. boxes: one line per mailbox; jobs: one line per robot job."""
    fmt = lambda ts: datetime.fromtimestamp(ts, tz).strftime("%a %d %b %H:%M")      # noqa: E731
    subject = (f"Clinic Growth {robot} - last 24 hours: {d['sent']} sent, {d['replied']} "
               f"{'reply' if d['replied'] == 1 else 'replies'}, {d['positive']} interested")
    lines = [f"Clinic Growth, {robot}: {fmt(since)} to {fmt(until)}", "",
             f"E-mails sent:     {d['sent']}   (first e-mails {d['first']}, follow-ups {d['followup']})",
             f"Delivered:        {d['delivered']}   ({d['bounced']} bounced back: wrong or closed addresses, removed)",
             f"Replies:          {d['replied']}",
             f"  Interested:     {d['positive']}" + (f"   (the overview PDF went to {d['overviews']} of them automatically)"
                                                     if d["overviews"] else ""),
             f"  Other replies:  {d['other']}   (questions: read and answer)",
             f"  Not interested: {d['negative']}   (removed, nothing to do)"]
    hot = [r for r in d["replies"] if r["kind"] in ("positive", "other")]
    if hot:
        lines += ["", "Answer these today, from the mailbox they wrote to:"]
        for r in hot:
            label = "INTERESTED" if r["kind"] == "positive" else "question"
            lines.append(f"- [{label}] {r['business'] or r['email']} {r['lead_id']} <{r['email']}> wrote to {r['mailbox']}:")
            lines.append(f'    "{r["text"]}"')
        lines.append("  (Their phone numbers are in the Replies tab of the Google Sheet.)")
    lines += ["", "Mailboxes:"] + [f"- {b}" for b in boxes]
    if jobs:
        lines += ["", "The robot:"] + [f"- {j}" for j in jobs]
    lines += ["", '"Delivered" means it did not bounce back. Gmail does not tell whether an e-mail landed in the inbox or '
              "in spam, and our e-mails carry no tracking pixel (that would send them to spam).",
              "On the tablet:  cg report  shows the last 14 days."]
    return subject, "\n".join(lines)


def build(store, settings: dict, o: dict, *, now: float | None = None, status: dict | None = None) -> tuple[str, str]:
    """The summary of the last 24 hours for this robot's settings and memory."""
    from leadgen.util import get_tz

    from . import settings as S
    from .outreach import ramp

    now = time.time() if now is None else now
    since = now - 86400
    d = collect(store, since, now)
    tz = get_tz(str(settings.get("ROBOT_TZ") or "Asia/Kolkata"))
    day = datetime.fromtimestamp(now, get_tz(o["email"]["day_tz"])).date().isoformat()
    boxes = []
    for box in S.mailboxes(settings):
        try:
            r = ramp.describe(store, o, box, day, now)
            limit = r.get("cap_today") or "-"
            paused = f", PAUSED: {r.get('pause_reason')}" if r.get("paused_until") else ""
        except Exception:  # noqa: BLE001 - the numbers above matter more than the limit line
            limit, paused = "-", ""
        boxes.append(f"{box.address}: {d['per_box'].get(box.key, 0)} sent in these 24 hours, today's limit {limit}{paused}")
    jobs = []
    for name, title in (("emails", "e-mail runs"), ("leads", "lead search"), ("hunt", "e-mail hunt")):
        rec = ((status or {}).get("jobs") or {}).get(name) or {}
        if rec.get("result"):
            jobs.append(f"{title}: last {datetime.fromtimestamp(rec.get('started') or now, tz).strftime('%a %H:%M')} "
                        f"- {rec['result']}")
    robot = "World robot (cgw)" if S.robot(settings) == "intl" else "India robot (cg)"
    return render(d, robot=robot, since=since, until=now, tz=tz, boxes=boxes, jobs=jobs)
