"""The robot says it is alive where the owner can be warned when it stops (owner, 30 Nov 2026: "make sure we get
notified that our outreach campaign has stopped ... be it network error, be it Termux got closed").

Every HEALTH_EVERY seconds the robot writes one row about itself into the Google Sheet's "Robot Health" tab (one
row per robot: India and World). A small script that lives in the Sheet itself (scripts/robot_watchdog.gs, set up
once, docs/WATCHDOG.md) runs on Google's servers every 15 minutes, whether the tablet is on or not, and e-mails the
owner when a row has not been renewed for ALERT_MINUTES, and again when the robot is back.

Optionally HEALTHCHECK_URL in settings.txt (a free healthchecks.io check, for example) is called at the same moment:
that service then e-mails or messages the owner's phone when the calls stop.

Nothing here may stop the robot: every failure is only logged.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone

from . import settings as S

TAB = "Robot Health"
HEADERS = ["Robot", "Last sign of life (UTC)", "Seconds since 1970", "India time", "Working on", "Last e-mail run",
           "Last lead search", "Note"]
HEALTH_EVERY = 600            # seconds between two signs of life
ALERT_MINUTES = 45            # the watchdog script warns after this long without one


def robot_label(settings: dict) -> str:
    return "World (cgw)" if S.robot(settings) == "intl" else "India (cg)"


def row(settings: dict, st: dict, now: float, note: str = "") -> list:
    from leadgen.util import get_tz

    jobs = st.get("jobs") or {}

    def last(name: str) -> str:
        j = jobs.get(name) or {}
        when = j.get("finished") or j.get("started")
        if not when:
            return ""
        return datetime.fromtimestamp(when, get_tz("Asia/Kolkata")).strftime("%d %b %H:%M") + f" - {j.get('result', '')}"

    return [robot_label(settings), datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%d %H:%M:%S"), int(now),
            datetime.fromtimestamp(now, get_tz("Asia/Kolkata")).strftime("%d %b %Y %H:%M"), st.get("current") or "waiting",
            last("emails"), last("leads"), note]


def write_row(client, values: list) -> None:
    """Put this robot's row into the Robot Health tab (made on first use), leaving the other robot's row alone."""
    tabs = client.tabs()
    if TAB not in tabs:
        client.batch_update([{"addSheet": {"properties": {"title": TAB, "gridProperties": {
            "rowCount": 20, "columnCount": len(HEADERS), "frozenRowCount": 1}}}}])
    ref = f"'{TAB}'"
    current = client.get_values(f"{ref}!A1:A20")
    if not current or not current[0] or str(current[0][0]).strip() != HEADERS[0]:
        client.update_values(f"{ref}!A1", [HEADERS])
        current = [[HEADERS[0]]] + current[1:]
    names = [str(r[0]).strip() if r else "" for r in current]
    n = names.index(values[0]) + 1 if values[0] in names else max(len(names) + 1, 2)
    client.update_values(f"{ref}!A{n}", [values])


def ping(url: str, *, fail: bool = False) -> None:
    import requests

    requests.get(url.rstrip("/") + ("/fail" if fail else ""), timeout=15)


def report(st: dict, settings: dict | None = None, *, now: float | None = None, client=None, log=print,
           note: str = "") -> bool:
    """One sign of life (the Sheet row and the optional ping). True when the Sheet row was written."""
    settings = S.load() if settings is None else settings
    now = time.time() if now is None else now
    ok = False
    url = str(settings.get("HEALTHCHECK_URL") or "").strip()
    if url.startswith("https://"):
        try:
            ping(url)
        except Exception as exc:  # noqa: BLE001
            log(f"health ping failed: {type(exc).__name__}")
    sheet_id = str(settings.get("WR_SHEET_ID") or "").strip()
    # On for the world robot; the India robot (another session's) writes its row only with ROBOT_HEALTH=yes.
    if not sheet_id or not S.flag(settings, "ROBOT_HEALTH", S.robot(settings) == "intl"):
        return False
    try:
        if client is None:
            S.export(settings)
            from leadgen.sheets import SheetsClient

            client = SheetsClient(sheet_id)
        write_row(client, row(settings, st, now, note))
        ok = True
    except Exception as exc:  # noqa: BLE001 - the robot keeps working without its health row
        log(f"health row not written: {type(exc).__name__}: {str(exc)[:160]}")
    return ok
