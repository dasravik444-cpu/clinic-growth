"""Does a clinic still use the e-mail address that open map data gives for it? (owner, 2 Dec 2026)

19 of the India robot's first 45 e-mails bounced: every address had come from open map data (Overture Maps), most
of them Gmail addresses, which no check can prove before sending. Gmail stopped the sending mailbox three days in a
row. So before a first e-mail to an address that was not found on the clinic's own website, the robot reads that
website (homepage and a few contact pages, robots.txt obeyed):

  - the address is on the site            -> it is still theirs: send;
  - the site shows other addresses         -> those are the current ones: send to them instead;
  - no site, the site does not answer, or it shows no address
                                           -> only an address on the clinic's own web domain is still tried (it
                                              bounces far less than a Gmail address from a map); any other is held
                                              back, not sent.

A website is read once and the answer kept for RECHECK_DAYS; tonight's check (cg confirm) reads the websites of the
clinics next in line, so the day's e-mail runs seldom wait for one.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from leadgen.enrich.extract import host_of, registrable
from leadgen.enrich.website import crawl_site

from .leads import FREE_MAIL, Lead, email_domain

RECHECK_DAYS = 30
BOT_NAME = "ClinicGrowthBot"
BOT_UA = f"Mozilla/5.0 (compatible; {BOT_NAME}/2.0; +https://github.com/dasravik444-cpu/clinic-growth)"


@dataclass
class SiteCheck:
    result: str                         # confirmed | site_email | no_email | no_site | unreachable
    emails: list[str] = field(default_factory=list)
    note: str = ""


def needs_check(lead: Lead) -> bool:
    """Only addresses not found on the clinic's own website now (open data, a web search, an old copy)."""
    return lead.email_rank >= 1 and bool(lead.emails or lead.unverified_emails)


def check_site(http, lead: Lead) -> SiteCheck:
    if not (lead.website or "").strip():
        return SiteCheck("no_site", note="no website listed")
    try:
        res = crawl_site(http, lead.website, lead.business, max_pages=4, region=lead.country or "IN", variants=True,
                         known_phones=[p for p, _ in lead.phones])
    except Exception as exc:  # noqa: BLE001 - one website must never stop the e-mail run
        return SiteCheck("unreachable", note=f"{type(exc).__name__}: {exc}"[:160])
    if res.status != "ok" or not res.pages:
        return SiteCheck("unreachable", note=f"{res.status}: {res.error}"[:160])
    on_site = [c for c in res.contacts if c.kind == "email"]
    listed = {e.lower() for e in lead.emails + lead.unverified_emails}
    same = sorted({c.value.lower() for c in on_site if c.value.lower() in listed})
    if same:
        return SiteCheck("confirmed", same, f"on {res.pages[0]}")
    current = list(dict.fromkeys(c.value.lower() for c in on_site if c.confidence != "low" and res.owned))
    if current:
        return SiteCheck("site_email", current, f"the website shows {current[0]}")
    return SiteCheck("no_email", note=f"no e-mail address on {len(res.pages)} page(s) of the website")


def addresses(lead: Lead, check: SiteCheck) -> list[str]:
    """The addresses a first e-mail may go to after the website check ([] = held back)."""
    if check.result in ("confirmed", "site_email"):
        return list(check.emails)
    site = registrable(host_of(lead.website)) if (lead.website or "").strip() else ""
    return [e for e in lead.emails if site and email_domain(e) not in FREE_MAIL and
            registrable(email_domain(e)) == site]


def load(store, lead_key: str, now: float) -> SiteCheck | None:
    row = store.one("SELECT result, emails, note, checked_at FROM site_checks WHERE lead_key=?", (lead_key,))
    if row is None or float(row["checked_at"]) < now - RECHECK_DAYS * 86400:
        return None
    return SiteCheck(row["result"], json.loads(row["emails"] or "[]"), row["note"] or "")


def save(store, lead_key: str, check: SiteCheck, now: float) -> None:
    store.conn.execute("INSERT OR REPLACE INTO site_checks(lead_key, result, emails, note, checked_at) VALUES(?,?,?,?,?)",
                       (lead_key, check.result, json.dumps(check.emails), check.note, now))


def counts(store) -> dict[str, int]:
    return {r["result"]: int(r["n"]) for r in store.q("SELECT result, COUNT(*) AS n FROM site_checks GROUP BY result")}
