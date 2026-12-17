"""The morning summary: every day at 8:00 (India time) each robot e-mails the owner what the last 24 hours brought
(owner, 1 Dec 2026: "how many mails were sent, how many of them were delivered, how many of them we got a reply,
and how many we got positive replies").

It goes to DIGEST_EMAIL in settings.txt, else NOTIFY_EMAIL, from the robot's own mailbox ( cg digest  /  cgw digest
sends one now; --print only shows it). The numbers come from the robot's own memory (data/outreach.sqlite):

    sent        e-mails the mail server accepted (first e-mails and follow-ups)
    delivered   sent minus the ones that bounced back. Whether one landed in the inbox or in spam cannot be known
                without a tracking pixel, and a pixel would send them all to spam.
    replies     real answers (out-of-office replies are left out): interested, a question or other, not interested
"""
from __future__ import annotations

import os
import time
from datetime import datetime

from . import settings as S

DAY = 86400


def numbers(store, since: float, until: float) -> dict:
    q = store.q
    sends = q("SELECT step, status, mailbox, error FROM sends WHERE sent_at>=? AND sent_at<?", (since, until))
    first = sum(1 for r in sends if r["status"] == "sent" and r["step"] == 1)
    follow = sum(1 for r in sends if r["status"] == "sent" and r["step"] >= 2)
    refused = sum(1 for r in sends if r["status"] == "invalid")
    bounced = sum(1 for r in sends if r["status"] == "bounced")
    replies = q("SELECT kind FROM replies WHERE received_at>=? AND received_at<?", (since, until))
    kinds = {k: sum(1 for r in replies if r["kind"] == k) for k in ("positive", "other", "negative")}
    per_box: dict[str, int] = {}
    for r in sends:
        if r["status"] == "sent" and r["step"] >= 1:
            per_box[r["mailbox"]] = per_box.get(r["mailbox"], 0) + 1
    sent = first + follow
    from .outreach.classify import bounce_reason

    why = {"blocked": 0, "not found": 0, "other": 0}
    for r in sends:
        if r["status"] in ("bounced", "invalid"):
            err = str(r["error"] or "")
            # recorded since 12 Dec 2026 as "bounce: blocked|not found|other"; older rows hold the server's own words
            why[err[8:] if err.startswith("bounce: ") and err[8:] in why else bounce_reason(err)] += 1
    return {"sent": sent, "first": first, "followups": follow, "refused": refused, "bounced": bounced,
            "blocked": why["blocked"], "not_found": why["not found"], "bounce_other": why["other"],
            "delivered": max(0, sent - bounced), "replies": sum(kinds.values()), **kinds, "per_box": per_box}


def yesterday(now: float) -> tuple[float, float, str]:
    """Midnight to midnight of the day before, India time (the owner, 6 Dec 2026: "the review for the previous day")."""
    from leadgen.util import get_tz

    zone = get_tz("Asia/Kolkata")
    today = datetime.fromtimestamp(now, zone).replace(hour=0, minute=0, second=0, microsecond=0)
    until = today.timestamp()
    return until - DAY, until, datetime.fromtimestamp(until - DAY, zone).strftime("%a %d %b %Y")


def reply_rate_by_offer(store, now: float, days: int = 30) -> list[tuple[str, int, int]]:
    """[(offer, clinics that replied in person, clinics first written to)] over the last `days` days, the most
    written-to offer first: which offer gets answered (templates.OFFERS and each kind's own offer)."""
    since = now - days * DAY
    rows = store.q(
        "SELECT COALESCE(t.offer, '') AS offer, COUNT(DISTINCT t.email) AS written, "
        "COUNT(DISTINCT CASE WHEN r.kind IN ('positive','other','negative') THEN t.email END) AS replied "
        "FROM threads t LEFT JOIN replies r ON r.email = t.email "
        "WHERE t.step >= 1 AND t.first_sent >= ? GROUP BY COALESCE(t.offer, '') ORDER BY written DESC", (since,))
    return [(r["offer"] or "earlier e-mails", r["replied"], r["written"]) for r in rows]


def build(store, settings: dict, now: float | None = None, *, previous_day: bool = False) -> tuple[str, str]:
    from leadgen.util import get_tz

    now = time.time() if now is None else now
    zone = get_tz(str(settings.get("ROBOT_TZ") or "Asia/Kolkata"))
    intl = S.robot(settings) == "intl"
    who = "World robot (cgw)" if intl else "India robot (cg)"
    since, until = now - DAY, now
    if previous_day:
        since, until, which = yesterday(now)
    n = numbers(store, since, until)
    all_time = numbers(store, 0, now)
    written = store.q("SELECT COUNT(*) AS n FROM threads")[0]["n"]
    waiting = store.q("SELECT COUNT(*) AS n FROM threads WHERE stage='active' AND next_due IS NOT NULL")[0]["n"]
    held = store.q("SELECT COUNT(*) AS n FROM threads WHERE stage='held'")[0]["n"]

    def pct(a: int, b: int) -> str:
        return f" ({100 * a / b:.0f}%)" if b else ""

    day = datetime.fromtimestamp(now, zone).strftime("%a %d %b %Y")
    head = f"{who} - yesterday, {which} (midnight to midnight, India time)" if previous_day else \
        f"{who} - the last 24 hours (to {datetime.fromtimestamp(now, zone):%H:%M} India time, {day})"
    lines = [head, "",
             f"E-mails sent:         {n['sent']}   (first e-mails {n['first']}, follow-ups {n['followups']})",
             f"Delivered:            {n['delivered']}{pct(n['delivered'], n['sent'])}   (sent and not bounced back)",
             f"Bounced:              {n['bounced'] + n['refused']}",
             f"  blocked by Gmail (5.7.1): {n['blocked']}   (Gmail refused our own e-mail: a reputation problem, "
             f"not a bad address)",
             f"  address not found:  {n['not_found']}",
             f"  other / unknown:    {n['bounce_other']}",
             f"Replies:              {n['replies']}{pct(n['replies'], n['first'] or n['sent'])}",
             f"  interested (yes):   {n['positive']}",
             f"  question / other:   {n['other']}",
             f"  not interested:     {n['negative']}", ""]
    boxes = S.mailboxes(settings)
    if boxes:
        lines.append(f"Per mailbox (sent {'yesterday' if previous_day else 'in 24 hours'}, state now):")
        for b in boxes:
            state = store.box(b.key)
            paused = float(state.get("paused_until") or 0) > now
            note = f"PAUSED ({state.get('pause_reason') or 'limit'})" if paused else \
                f"today's limit {state.get('cap') or '-'}"
            lines.append(f"  {b.address}: {n['per_box'].get(b.key, 0)} sent, {note}")
        lines.append("")
    # the 7-day reply rate against the benchmark (relaunch, owner 11 Dec 2026: 5% the benchmark, 10% the aim)
    week = numbers(store, now - 7 * DAY, now)
    rate = 100 * week["replies"] / week["first"] if week["first"] else 0.0
    verdict = ("at or above the aim" if rate >= 10 else "at or above the benchmark" if rate >= 5 else "below the benchmark")
    lines += [f"Reply rate, last 7 days: {week['replies']} replies to {week['first']} first e-mails = {rate:.1f}% "
              f"(benchmark 5%, aim 10%: {verdict})" if week["first"] else
              "Reply rate, last 7 days: no first e-mails sent (benchmark 5%, aim 10%)", ""]
    offers = reply_rate_by_offer(store, now)
    if offers and not (len(offers) == 1 and offers[0][0] == "earlier e-mails"):
        lines.append("Replies by offer, last 30 days:")
        lines += [f"  {name}: {r} of {w}" + (f" ({100 * r / w:.0f}%)" if w else "") for name, r, w in offers]
        lines.append("")
    plan = "safe" if str(settings.get("SENDING_PLAN") or "").strip().lower() == "safe" else "normal"
    lines += [f"Sending plan: {plan} (settings: SENDING_PLAN)", ""]
    lines += ["Since the start:",
              f"  clinics written to {written}, e-mails sent {all_time['sent']}, replies {all_time['replies']} "
              f"(interested {all_time['positive']}, not interested {all_time['negative']}), "
              f"bounced {all_time['bounced'] + all_time['refused']}",
              f"  clinics with a follow-up still to come: {waiting}",
              f"  clinics held because Gmail blocked our e-mail (not on Do Not Contact, not written to again for now): "
              f"{held}", ""]
    if n["positive"] or n["other"]:
        lines.append("Answer the clinics that replied today, from the mailbox they wrote to (the Replies tab in the "
                     "Google Sheet lists them).")
    elif n["sent"] == 0:
        lines.append(f"Nothing was sent {'yesterday' if previous_day else 'in 24 hours'}. If that is unexpected, on the "
                     f"{'laptop' if os.environ.get('ROBOT_HOST', '').strip().lower() == 'laptop' else 'tablet'} type:  "
                     f"{'cgw' if intl else 'cg'} status")
    lines += ["", "Inbox or spam cannot be counted (that would need a tracking pixel, which itself sends e-mails "
              "to spam). Delivered = accepted by the clinic's mail server and not bounced."]
    subject = (f"Clinic Growth {'World' if intl else 'India'} daily: {n['sent']} sent, {n['replies']} replies, "
               f"{n['positive']} interested")
    return subject, "\n".join(lines)


def recipient(settings: dict) -> str:
    return str(settings.get("DIGEST_EMAIL") or settings.get("NOTIFY_EMAIL") or "").strip()


# ---------------------------------------------------------------------------------------------------- the Sheet route
# Owner, 6 Dec 2026: the summaries from the robot's own Gmails stopped reaching his inbox (Gmail files mail from
# cold-outreach accounts as spam, even to their owner). So every summary is also written into the Sheet's
# "Daily Summary" tab, and the script in the Sheet (scripts/robot_watchdog.gs, mailSummaries) e-mails each new row to
# the owner through Google's own mail service, which his inbox trusts.
TAB = "Daily Summary"
HEADERS = ["Date (India)", "Robot", "Subject", "Summary", "Written at (UTC)", "Mailed", "Send at (India)"]
SEND_AT = "08:00"        # the script in the Sheet mails the row at this time (India), to the minute
PREPARE_FROM = "07:20"   # the robot writes the row from this time on, in the background (robot.health_beat)


def to_sheet(settings: dict, subject: str, body: str, *, client=None, now: float | None = None,
             send_at: str = "", only_new: bool = False) -> bool:
    """One row per robot per day in the Daily Summary tab (a second summary on the same day replaces the first, unless
    the first was mailed already: then nothing changes, so the owner never gets the same day twice)."""
    import time
    from datetime import datetime, timezone

    from leadgen.util import get_tz

    from .health import robot_label

    now = time.time() if now is None else now
    sheet_id = str(settings.get("WR_SHEET_ID") or "").strip()
    if client is None:
        if not sheet_id:
            return False
        S.export(settings)
        from leadgen.sheets import SheetsClient

        client = SheetsClient(sheet_id)
    day = datetime.fromtimestamp(now, get_tz("Asia/Kolkata")).strftime("%Y-%m-%d")
    values = [day, robot_label(settings), subject, body,
              datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%d %H:%M:%S"), "", send_at]
    if TAB not in client.tabs():
        client.batch_update([{"addSheet": {"properties": {"title": TAB, "gridProperties": {
            "rowCount": 400, "columnCount": len(HEADERS), "frozenRowCount": 1}}}}])
    ref = f"'{TAB}'"
    rows = client.get_values(f"{ref}!A1:G400")
    if not rows or not rows[0] or [str(x).strip() for x in rows[0]] != HEADERS:
        client.update_values(f"{ref}!A1", [HEADERS])
        rows = [HEADERS] + rows[1:]
    keys = [(str(r[0]).strip(), str(r[1]).strip()) if len(r) > 1 else ("", "") for r in rows]
    if (day, values[1]) in keys:
        n = keys.index((day, values[1])) + 1
        old = rows[n - 1]
        if only_new or (len(old) > 5 and str(old[5]).strip()):
            return True                  # already mailed to the owner today
    else:
        n = max(len(rows) + 1, 2)
    client.update_values(f"{ref}!A{n}", [values])
    return True


def prepare(settings: dict, now: float | None = None, *, store=None, client=None) -> str:
    """From 07:20 India time: yesterday's summary into the Sheet, marked to go out at 08:00, so a long job on the tablet
    (a lead search, an e-mail run) cannot make it late (owner, 6 Dec 2026: "at 8 a.m. dot"). Returns the India date it
    was written for, or "" when it is not time yet or nothing could be written."""
    from leadgen.util import get_tz

    now = time.time() if now is None else now
    local = datetime.fromtimestamp(now, get_tz("Asia/Kolkata"))
    if local.strftime("%H:%M") < PREPARE_FROM or not str(settings.get("WR_SHEET_ID") or "").strip():
        return ""
    own = store is None
    if own:
        from .outreach.store import Store

        store = Store(str(S.data_dir() / "outreach.sqlite"))
    try:
        subject, body = build(store, settings, now, previous_day=True)
    finally:
        if own:
            store.close()
    send_at = SEND_AT if local.strftime("%H:%M") < SEND_AT else ""
    return local.strftime("%Y-%m-%d") if to_sheet(settings, subject, body, client=client, now=now,
                                                  send_at=send_at) else ""
