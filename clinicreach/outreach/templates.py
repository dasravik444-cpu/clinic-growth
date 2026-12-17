"""The words we send. Plain text, short, no links, no images, no prices, no tracking: what reaches inboxes and gets
answered.

What we sell (docs/SERVICES.md): the front desk a small clinic cannot staff - a receptionist that answers every call
and WhatsApp message, books the visit, reminds the patient, and follows up the review visits the doctor advised.

Each kind of practice gets its own words (GROUPS). Every e-mail is put together from a few interchangeable
sentences, chosen per practice by its key, so a practice always gets the same wording while two practices rarely
get identical e-mails (identical mass mail is what spam filters look for).

A text can be replaced in config/outreach.toml under [texts] (first, follow_ups, subjects, footer, auto_reply,
whatsapp_cold, whatsapp_opted_in) and [hooks] (pain / what per group). Placeholders: PLACEHOLDERS below.

Honesty rules for these texts: no invented numbers or clients, no "guarantee", no medical claims, and the example
sums say "if" (they are sums, not results). Reviews are never offered in these e-mails: in India a doctor may not ask
patients for them (docs/STRATEGY.md), and one wording goes to every country.
"""
from __future__ import annotations

import hashlib
import re
import string

from leadgen.country import PACKS

_WHAT = ("We set that up for your clinic: a receptionist that answers every call and WhatsApp message, day and night, "
         "books the visit and sends the reminder. {extra} It handles appointments only and never "
         "gives medical advice; anything clinical is passed to you.")

# The one offer of the first e-mail (relaunch, 11 Dec 2026).
OFFER = ("We set up a receptionist that answers every call and WhatsApp message, day and night, and books the visit. "
         "It never gives medical advice.")
ADS_LINE = "We also run lead-generation ad campaigns on Google, Facebook, Instagram and WhatsApp, and build websites."
CONTROL_LINE = "You decide what the receptionist may say and hear it before any patient does. "
# India (the owner, 30 Nov 2026): the ads as well; no "Google" in an Indian e-mail (no review offer can be read in)
WEBSITE_LINE = "We also build websites and run WhatsApp, Facebook and Instagram ads."

# ----------------------------------------------------------------------------------------------- per practice type
GROUPS: dict[str, dict] = {
    "dental": {
        "audience": "dental clinics", "people": "patients", "topic": "missed calls and patients who do not come back",
        "subjects": ["Missed calls at {clinic}", "{business}: patients who miss the next sitting",
                     "a question about {clinic}"],
        "pain": ["Most dental clinics miss calls while the dentist is with a patient or after closing, and a caller "
                 "who gets no answer usually books somewhere else.",
                 "Patients who are asked to come back for the next sitting or a six-month check usually mean to, and "
                 "many never book."],
        "what": _WHAT.format(extra="Patients you asked to come back for a next sitting or a check are reminded when "
                                   "it is due."),
        "math": "if {business} misses 4 calls a day and only 1 of them would have booked, that is about 25 "
                "appointments a month going elsewhere",
    },
    "skin": {
        "audience": "skin and cosmetic clinics", "people": "patients", "topic": "missed calls and unfinished courses",
        "subjects": ["Missed calls at {clinic}", "{business}: patients who stop mid-course",
                     "a question about {clinic}"],
        "pain": ["Most skin clinics miss calls during procedures and after closing, and a new patient who gets no "
                 "answer usually calls the next clinic.",
                 "A course of sittings only works when the patient comes back, and many stop after the second visit "
                 "because nobody reminded them."],
        "what": _WHAT.format(extra="Patients who are due for the next sitting of a course you planned are reminded "
                                   "in time."),
        "math": "if {business} misses 4 calls a day and only 1 of them would have booked, that is about 25 "
                "consultations a month going elsewhere",
    },
    "eye": {
        "audience": "eye clinics", "people": "patients", "topic": "missed calls and review visits",
        "subjects": ["Missed calls at {clinic}", "{business}: review visits that are never booked",
                     "a question about {clinic}"],
        "pain": ["Most eye clinics miss calls while the doctor is examining or operating, and a caller who gets no "
                 "answer usually books somewhere else.",
                 "Patients who are asked to come back after a procedure or for a yearly check often forget, and "
                 "nobody at the desk has the time to call each of them."],
        "what": _WHAT.format(extra="Patients you asked to return for a review or a yearly check are reminded when it "
                                   "is due."),
        "math": "if {business} misses 4 calls a day and only 1 of them would have booked, that is about 25 "
                "appointments a month going elsewhere",
    },
    "women": {
        "audience": "women's health and fertility clinics", "people": "patients",
        "topic": "missed calls and follow-up visits",
        "subjects": ["Missed calls at {clinic}", "{business}: follow-up visits that are never booked",
                     "a question about {clinic}"],
        "pain": ["A first call to a women's health or fertility clinic is often a hard one to make, and a patient "
                 "who gets no answer may not try again.",
                 "Most clinics miss calls while the doctor is in consultation or in theatre, and follow-up visits "
                 "the doctor asked for slip when nobody reminds the patient."],
        "what": _WHAT.format(extra="Patients are reminded, discreetly and without any medical detail in the message, "
                                   "of the follow-up visit you asked for."),
        "math": "if {business} misses 3 calls a day and only 1 of them would have booked, that is about 25 "
                "consultations a month going elsewhere",
    },
    "physio": {
        "audience": "orthopaedic and physiotherapy clinics", "people": "patients",
        "topic": "missed calls and unfinished treatment plans",
        "subjects": ["Missed calls at {clinic}", "{business}: patients who stop mid-treatment",
                     "a question about {clinic}"],
        "pain": ["Most clinics miss calls while the doctor or therapist is with a patient, and a caller who gets no "
                 "answer usually books somewhere else.",
                 "A treatment plan of several sessions only helps when the patient finishes it, and many stop "
                 "halfway because nobody followed up."],
        "what": _WHAT.format(extra="Patients are reminded of the next session of the plan you set and of the review "
                                   "visit you asked for."),
        "math": "if {business} misses 4 calls a day and only 1 of them would have booked, that is about 25 "
                "appointments a month going elsewhere",
    },
    "doctor": {
        "audience": "doctors' clinics", "people": "patients", "topic": "missed calls and review visits",
        "subjects": ["Missed calls at {clinic}", "{business}: the phone during hospital hours",
                     "a question about {clinic}"],
        "pain": ["Many doctors run their own clinic around hospital hours, and nobody answers the clinic phone while "
                 "they are on the ward or in theatre.",
                 "Most clinics miss calls during consultations and after closing, and patients who are told to come "
                 "back in two weeks often do not book."],
        "what": _WHAT.format(extra="Patients you asked to come back for a review are reminded when it is due."),
        "math": "if {business} misses 4 calls a day and only 1 of them would have booked, that is about 25 "
                "consultations a month going elsewhere",
    },
    # The wider audience (India, 30 Nov 2026): practices that book patients and advertise.
    "diagnostics": {
        "audience": "diagnostic centres and labs", "people": "patients", "topic": "missed calls and test bookings",
        "subjects": ["Missed calls at {clinic}", "{business}: test bookings that come in after hours",
                     "a question about {clinic}"],
        "pain": ["Most diagnostic centres miss calls when the front desk is busy, and a patient who wants to book a "
                 "test or a home sample collection usually calls the next lab.",
                 "Many patients ask about a test on WhatsApp late in the evening, and by the morning they have booked "
                 "elsewhere."],
        "what": ("We set that up for your centre: a receptionist that answers every call and WhatsApp message, day and "
                 "night, books the test or the home sample collection and sends the reminder with the instructions you "
                 "give. It handles bookings only and never gives medical advice; anything clinical is passed to you."),
        "math": "if {business} misses 5 calls a day and only 1 of them would have booked, that is about 30 "
                "tests a month going elsewhere",
    },
    "mind": {
        "audience": "psychologists and counselling practices", "people": "clients",
        "topic": "missed calls and missed sessions",
        "subjects": ["Missed calls at {clinic}", "{business}: sessions that are missed",
                     "a question about {clinic}"],
        "pain": ["No one can answer the phone during a session, and someone who has finally decided to call and gets "
                 "no answer may not call again.",
                 "Clients who miss a session often drift away because nobody gently offered them a new time."],
        "what": ("We set that up for your practice: a receptionist that answers every call and WhatsApp message, day "
                 "and night, books the session and sends the reminder. A client who missed a session is offered a new "
                 "time, discreetly and with no detail in the message. It handles appointments only and never gives "
                 "advice of any kind; anything clinical is passed to you."),
        "math": "if {business} misses 3 calls a day and only 1 of them would have booked, that is about 20 "
                "sessions a month going elsewhere",
    },
    "ayush": {
        "audience": "homeopathy and ayurveda clinics", "people": "patients",
        "topic": "missed calls and follow-up visits",
        "subjects": ["Missed calls at {clinic}", "{business}: follow-up visits that are never booked",
                     "a question about {clinic}"],
        "pain": ["Most clinics miss calls during consultations and after closing, and a caller who gets no answer "
                 "usually goes to the next clinic.",
                 "Patients who are asked to come back every few weeks often stop coming because nobody reminded "
                 "them."],
        "what": _WHAT.format(extra="Patients are reminded of the follow-up visit you asked for."),
        "math": "if {business} misses 4 calls a day and only 1 of them would have booked, that is about 25 "
                "consultations a month going elsewhere",
    },
    "speech": {
        "audience": "hearing and speech clinics", "people": "patients",
        "topic": "missed calls and therapy sessions",
        "subjects": ["Missed calls at {clinic}", "{business}: therapy sessions that are missed",
                     "a question about {clinic}"],
        "pain": ["Most hearing and speech clinics miss calls while the audiologist or therapist is with a patient, and "
                 "a caller who gets no answer usually books somewhere else.",
                 "A course of speech therapy runs over many sessions, and many families stop halfway because nobody "
                 "reminded them."],
        "what": _WHAT.format(extra="Patients are reminded of their next session and of the hearing check you asked "
                                   "for."),
        "math": "if {business} misses 4 calls a day and only 1 of them would have booked, that is about 25 "
                "appointments a month going elsewhere",
    },
    # The world robot's extra practices (config/shared/categories-intl.toml), outside India only.
    "wellness": {
        "audience": "med spas and aesthetic clinics", "people": "clients", "topic": "missed calls and unfinished courses",
        "subjects": ["Missed calls at {clinic}", "{business}: clients who stop after one session",
                     "a question about {clinic}"],
        "pain": ["Most med spas miss calls while the team is with a client, and a new client who gets no answer "
                 "usually books with the next place on the map.",
                 "A course of treatments only works when the client comes back, and many stop after the first visit "
                 "because nobody reminded them."],
        "what": _WHAT.format(extra="Clients who are due for the next session of their plan are reminded in time."),
        "math": "if {business} misses 4 calls a day and only 1 of them would have booked, that is about 25 "
                "appointments a month going elsewhere",
    },
    "therapy": {
        "audience": "therapy and counselling practices", "people": "clients", "topic": "first calls and missed sessions",
        "subjects": ["Calls that reach {clinic}'s voicemail", "{business}: the first call from a new client",
                     "a question about {clinic}"],
        "pain": ["A first call to a therapist is often a hard one to make, and someone who reaches voicemail may not "
                 "try again.",
                 "Most practices cannot answer the phone during sessions, and missed sessions are rarely rebooked "
                 "unless someone reaches out."],
        "what": _WHAT.format(extra="Clients get a discreet reminder of their session, with no detail of why they "
                                   "come."),
        "math": "if {business} misses 3 calls a week from new clients and only 1 of them would have booked, that is "
                "about 4 new clients a month going elsewhere",
    },
    "holistic": {
        "audience": "chiropractic, acupuncture and massage practices", "people": "patients",
        "topic": "missed calls and unfinished treatment plans",
        "subjects": ["Missed calls at {clinic}", "{business}: patients who stop mid-plan",
                     "a question about {clinic}"],
        "pain": ["Most practices miss calls while the practitioner is with a patient, and a caller who gets no answer "
                 "usually books somewhere else.",
                 "A plan of several visits only helps when the patient finishes it, and many stop halfway because "
                 "nobody followed up."],
        "what": _WHAT.format(extra="Patients are reminded of the next visit in the plan you set."),
        "math": "if {business} misses 4 calls a day and only 1 of them would have booked, that is about 25 "
                "appointments a month going elsewhere",
    },
    "hearing": {
        "audience": "optometry and hearing practices", "people": "patients", "topic": "missed calls and yearly checks",
        "subjects": ["Missed calls at {clinic}", "{business}: yearly checks that are never booked",
                     "a question about {clinic}"],
        "pain": ["Most practices miss calls during tests and fittings, and a caller who gets no answer usually books "
                 "somewhere else.",
                 "Patients who are due for a yearly check or an aftercare visit often forget, and nobody at the desk "
                 "has time to call each of them."],
        "what": _WHAT.format(extra="Patients are reminded when their yearly check or aftercare visit is due."),
        "math": "if {business} misses 4 calls a day and only 1 of them would have booked, that is about 25 "
                "appointments a month going elsewhere",
    },
    "default": {
        "audience": "clinics", "people": "patients", "topic": "missed calls and review visits",
        "subjects": ["Missed calls at {clinic}", "{business}: review visits that are never booked",
                     "a question about {clinic}"],
        "pain": ["Most clinics miss calls while the front desk is busy and after closing, and a caller who gets no "
                 "answer usually books somewhere else.",
                 "Patients who are told to come back for a review usually mean to, and many never book because "
                 "nobody reminded them."],
        "what": _WHAT.format(extra="Patients the doctor asked to come back are reminded when the visit is due."),
        "math": "if {business} misses 4 calls a day and only 1 of them would have booked, that is about 25 "
                "appointments a month going elsewhere",
    },
}

# Our category keys (config/shared/categories.toml) -> the wording group.
_GROUP_WORDS = {
    "wellness": ("aesthetic_wellness", "wellness", "medspa"),
    "therapy": ("mental_health", "counsel", "psycholog"),
    "holistic": ("holistic", "acupunct", "chiropract"),
    "hearing": ("vision_hearing", "hearing", "optometr"),
    "dental": ("dental", "dentist", "orthodont"),
    "skin": ("skin", "derma", "cosmetic", "hair"),
    "eye": ("eye", "ophthal", "vision"),
    "women": ("fertility", "women", "gyn", "ivf", "matern"),
    "physio": ("ortho", "physio", "spine", "rehab", "specialist_therapy"),
    "doctor": ("doctor", "physician", "pediatric", "paediatric"),
    "diagnostics": ("diagnostic", "patholog", "imaging"),
    "mind": ("mind", "psycholog", "counsel"),
    "ayush": ("ayush", "homeo", "ayurved"),
    "speech": ("speech", "audiolog"),
}


# The one offer of the first e-mail, where a practice type needs its own point (relaunch, 11 Dec 2026)
GROUPS["diagnostics"]["offer"] = ("We set up a receptionist that answers every call and WhatsApp message, day and night, "
                                  "and books the test or the home sample collection. It never gives medical advice.")
for _g in ("mind", "therapy"):
    GROUPS[_g]["offer"] = ("We set up a receptionist that answers every call and WhatsApp message, day and night, and "
                           "books the session, discreetly, with no detail in the message. It never gives advice of any "
                           "kind.")


def doctor_of(business: str) -> str:
    """The doctor a practice is named after ("Dr. Rakesh Rajput - Best Orthopedic Surgeon" -> "Dr. Rakesh Rajput"),
    or "" for a practice with a business name ("Smile Care Dental Studio", "Dr. Sen's Dental Clinic")."""
    from clinicleads.shortlist import doctor_name, is_person

    name = (business or "").strip()
    if "'" in name or "\u2019" in name or not is_person(name):
        return ""
    return doctor_name(name)


def possessive(name: str) -> str:
    return name + ("'" if name.endswith("s") else "'s")


def category_group(key: str) -> str:
    k = (key or "").lower()
    for group, words in _GROUP_WORDS.items():
        if any(w in k for w in words):
            return group
    return "default"


# ------------------------------------------------------------------------------- the offer, chosen per clinic
# Both robots (17 Dec 2026: the world robot first, then India the same day): what the clinic's own website shows (the lead finder's "Signals" column) decides which ONE offer the first e-mail makes, and
# its first line says what was seen - a true, checkable fact about that clinic. Nothing is claimed without its signal.
# The lines name no ad platform and offer no reviews, so they suit India too (NMC rules, docs/STRATEGY.md).
OFFERS: dict[str, dict] = {
    "receptionist": {},                  # the practice type's own receptionist offer, with the line about booking
    "recall": {
        "topic": "patients who never book their next visit",
        "subjects": ["Patients due back at {clinic}", "{business}: next visits that never get booked",
                     "a question about {clinic}"],
        "pain": ["The patients most clinics lose now are the ones asked to come back, who mean to and never book."],
        "offer": "We set up friendly reminders by text, WhatsApp or e-mail that bring them back when the next visit is "
                 "due. They handle appointments only and never give medical advice.",
        "math": "if {business} has 300 patients due for a next visit and 1 in 10 more come back, that is 30 visits",
    },
    "speed": {
        "topic": "answering every new enquiry first",
        "subjects": ["New enquiries at {clinic}", "{business}: enquiries from your ads", "a question about {clinic}"],
        "pain": ["People who click a clinic's ad usually contact two or three clinics and book with the one that "
                 "answers first."],
        "offer": "We set up a system that answers every new enquiry within a minute, day and night, and books the "
                 "visit. It never gives medical advice.",
        "math": "if {business} gets 40 enquiries a month and answers 4 more of them first, that is 4 more new "
                "patients a month",
    },
    "website": {
        "topic": "a website patients can book from",
        "subjects": ["A website for {clinic}", "{business} online", "a question about {clinic}"],
        "pain": ["Most patients look a clinic up online before they call, and many move on when there is no website."],
        "offer": "We build a fast website for {business} where patients find you and book a visit, and look after it "
                 "for you.",
        "math": "if 300 people a month look {business} up and 2 in 100 more book, that is 6 new patients a month",
    },
}
# The lines that say what we saw. Only ever used when the matching signal is in the lead's Signals.
SEEN = {
    "receptionist": ["I looked at your website and couldn't see a way to book online, so I guess most patients call.",
                     "I couldn't find online booking on your website, so I guess most patients phone."],
    "recall": ["I saw that you already take bookings online, which many clinics still don't.",
               "I noticed your website already takes online bookings."],
    "speed": ["I noticed you advertise online, so new enquiries probably come in at all hours.",
              "I saw that you run online ads, so I guess enquiries arrive at all hours."],
    "website": ["I looked your clinic up and couldn't find a website.",
                "When I looked your clinic up, I couldn't find a website."],
}
NO_RECALL = {"therapy", "mind", "diagnostics"}      # sessions and tests are not "due back" visits to remind about
FREE_MAIL = {"gmail.com", "googlemail.com", "yahoo.com", "hotmail.com", "outlook.com", "live.com", "icloud.com",
             "aol.com", "protonmail.com", "proton.me", "ymail.com", "msn.com", "me.com", "mail.com", "gmx.com", "rediffmail.com",
             "yahoo.co.in", "hotmail.co.in", "outlook.in",
             "yahoo.co.uk", "hotmail.co.uk", "btinternet.com", "sky.com", "comcast.net", "att.net", "verizon.net",
             "sbcglobal.net", "bigpond.com", "xtra.co.nz", "shaw.ca", "rogers.com", "sympatico.ca", "eircom.net"}


def offer_for(lead, o: dict | None = None) -> str:
    """The offer the first e-mail makes this clinic: one of OFFERS, or "" for its practice type's own offer.
    [email] signal_offers = false in config/outreach.toml switches it off."""
    if o is not None and not (o.get("email") or {}).get("signal_offers", True):
        return ""
    group = category_group(lead.category_key)
    signals = (getattr(lead, "signals", "") or "").lower()
    domains = {e.rsplit("@", 1)[-1].lower() for e in (lead.emails or []) if "@" in e}
    if not (getattr(lead, "website", "") or "").strip() and domains and domains <= FREE_MAIL:
        return "website"
    if "runs " in signals and " ads" in signals and "live chat on website" not in signals:
        return "speed"
    if "no online booking seen" in signals:
        return "receptionist"
    if "online booking on website" in signals and group not in NO_RECALL:
        return "recall"
    return ""


def offer_name(lead, o: dict | None = None) -> str:
    """What the conversation records as its offer (the daily summary counts replies per offer)."""
    return offer_for(lead, o) or "receptionist"


# ------------------------------------------------------------------------------------------------- the e-mails
EN = {
    # The relaunch (owner, 11 Dec 2026: 714 e-mails, 0 replies; Plant Parlour's short, no-PDF e-mail got 14 asks):
    # under 90 words, one offer, no attachment, ending with the one question. The PDF goes only to whoever says yes.
    "first": """{greeting}

{intro} {pain}

{offer}

Shall I send the 2-page overview?

{sender_first}
{footer}""",
    # Three e-mails in all (first, day 4, day 9); each follow-up adds one new fact.
    "follow_ups": [
        """{greeting}

A short follow-up on my note about {topic}. One number to consider: {math}.

Shall I send the 2-page overview?

{sender_first}
{footer}""",
        """{greeting}

Last note from me. {extra_offer} If any of it is useful for {business}, reply "yes" and {next_step}{whatsapp_or}. If not, no problem at all, and I won't write again.

All the best,
{sender_first}
{footer}""",
        """{greeting}

I said I would not write again, so only this: the offer stands whenever the front desk becomes a priority for {business}. A one-word reply is enough.

{sender_first}
{footer}""",
    ],
    "intro_usp": ['I came across {business} and noted this line on your website: "{usp}".',
                  'I was reading about {business}, and this line on your website stayed with me: "{usp}".'],
    "intro_plain": ["I came across {business} while looking at {audience} in {place}.",
                    "I found {business} while going through {audience} in {place}.",
                    "{business} came up while I was looking at {audience} in {place}."],
    "intro_noplace": ["I came across {business} while looking at {audience}.",
                      "{business} came up while I was looking at {audience}."],
    "cta": ["Shall I send the 2-page overview?"],
    "cta2": ["Shall I send the 2-page overview?"],
    "next_step": "I'll send you the 2-page overview",
    "greeting_named": ["Hi {first_name},"],
    "greeting_team": ["Hello,", "Hi there,", "Hello {business} team,"],
    # The end of every e-mail. US and Canadian law ask for the sender's postal address and a way to say no in every
    # sales e-mail; the UK and EU ask to say who writes, where the address came from and how to object.
    "footer": """{sender_business}{phone_line}
{address_line}{source_line}Not interested? Reply "no" and I won't write again.""",
    "source_line": 'I found this address on your website or public listing; reply "delete" and I erase it. ',
    "offer_line": "This e-mail is a business offer from {sender_business}. ",
    # To a business that answered "yes" / "send details": the overview, at once, in the same conversation.
    "auto_reply": """{greeting}

Thanks for getting back to me. The two-page overview is attached: what we would set up for {business}, what a call and the reminder messages look like, how a trial works, and the website we can build for you.

The easiest next step is a 15-minute call.{booking_line} Just reply with a day and time that suits you{whatsapp_line}.

{sender_first}
{sender_business}""",
    "whatsapp_cold": ("Hello {business} team, this is {sender_first} from {sender_business}. We set up a receptionist "
                      "for {audience} that answers every call and WhatsApp message, books the visit and reminds the "
                      "patient. May I send a two-page overview? If you'd rather not hear from us, reply STOP."),
    "whatsapp_opted_in": ("Hi {first_name_or_there}, this is {sender_first} from {sender_business} - thanks for your "
                          "reply to my e-mail about {business}. Happy to answer any questions here, or to set up a "
                          "short call whenever suits you."),
}
LANGS = {"en": EN}

PLACEHOLDERS = {"greeting", "extra_offer", "control_line", "intro", "pain", "what", "offer", "math", "topic", "cta", "cta2",
                "business", "first_name",
                "first_name_or_there", "audience", "people", "place", "usp", "sender_name", "sender_first",
                "sender_business", "sender_phone", "sender_address", "sender_website", "footer", "phone_line",
                "address_line", "source_line", "booking_line", "whatsapp_line", "whatsapp_cta", "whatsapp_or",
                "next_step"}


class _Keep(dict):
    def __missing__(self, key):          # an unknown {placeholder} stays visible (the lint then refuses the e-mail)
        return "{" + key + "}"


def render(template: str, ctx: dict) -> str:
    text = str(template).format_map(_Keep(ctx))
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def unknown_placeholders(template: str) -> set[str]:
    return {f for _, f, _, _ in string.Formatter().parse(str(template)) if f} - PLACEHOLDERS


def pick(options, seed: str) -> str:
    """The same choice for the same business every time; different businesses get different ones."""
    if isinstance(options, str):
        return options
    if not options:
        return ""
    return options[int(hashlib.sha256(seed.encode("utf-8")).hexdigest()[:8], 16) % len(options)]


def tidy_address(text: str) -> str:
    """The postal address as typed in the settings, on one line, tidily."""
    parts = [re.sub(r"\s+", " ", p).strip(" ,") for p in re.split(r"[\n,]+", text or "")]
    out = ", ".join(p for p in parts if p)
    return string.capwords(out, " ") if out and out == out.lower() else out


def texts(o: dict, lang: str = "en") -> dict:
    """The language's texts with the owner's replacements ([texts] in config/outreach.toml)."""
    return {**LANGS.get(lang, EN), **{k: v for k, v in (o.get("texts") or {}).items() if v}}


def group_words(o: dict, group: str) -> dict:
    return {**GROUPS["default"], **GROUPS.get(group, {}), **((o.get("hooks") or {}).get(group) or {})}


_NAME_CUT = re.compile(r"\s+[-|–—:(]\s*|\s*[|–—(]\s*|[-:]\s+|,\s")


def short_business(name: str) -> str:
    """The practice's name as a person says it, without the keywords a map listing adds:
    'Orocare Dental Hub Behala - Root Canal Treatment | Braces' -> 'Orocare Dental Hub Behala',
    'SMILE POINT | Multi Speciality Dental Clinic' -> 'Smile Point', 'HomeoDot- Classical Homeopathy' -> 'HomeoDot'."""
    full = re.sub(r"\s+", " ", name or "").strip()
    head = _NAME_CUT.split(full, maxsplit=1)[0].strip(" -,:|")
    out = head if len(head) >= 3 else full
    if out.isupper() and len(out) > 4:
        out = string.capwords(out.lower())
    return out


def context(lead, o: dict, *, mailbox_name: str = "") -> dict:
    """Everything a template can use for one lead. o = the outreach config."""
    pack = PACKS.get(lead.country or "US", PACKS["US"])
    t = texts(o, pack.language)
    s = o["sender"]
    g = group_words(o, category_group(lead.category_key))
    chosen = offer_for(lead, o)
    if chosen:
        g = {**g, **OFFERS[chosen]}
    seed = lead.key
    name = (mailbox_name or s.get("name") or "").strip()
    first = lead.first_name
    usp = re.sub(r"\s+", " ", lead.usp or "").strip().rstrip(".!?").replace('"', "'")
    place = (lead.city or lead.area or "").strip()
    address = tidy_address(s.get("postal_address", ""))
    phone = str(s.get("phone") or "").strip()
    ctx = {
        "business": short_business(lead.business), "first_name": first, "first_name_or_there": first or "there",
        "audience": g["audience"], "people": g["people"], "topic": g["topic"], "place": place, "usp": usp,
        "sender_name": name, "sender_first": name.split(" ")[0] if name else "",
        "sender_business": str(s.get("business") or "").strip(), "sender_phone": phone,
        "sender_address": address, "sender_website": str(s.get("website") or "").strip(),
        "phone_line": f"\nWhatsApp / phone: {phone}" if phone else "",
        "address_line": f"{address}\n\n" if address else "\n",
        "booking_line": "", "whatsapp_line": f", or message me on WhatsApp: {phone}" if phone else "",
        "whatsapp_cta": f" Or message me on WhatsApp: {phone}." if phone else "",
        "whatsapp_or": f", or message me on WhatsApp: {phone}" if phone else "",
    }
    if s.get("booking_link"):
        ctx["booking_line"] = f" You can pick a time here: {s['booking_link']}"
    doctor = doctor_of(lead.business)
    if doctor:                       # "Dr Shaveta Gupta": write to the doctor, about the doctor's clinic
        ctx["business"] = possessive(doctor) + " clinic"
    ctx["greeting"] = render(pick(t["greeting_named"] if first else t["greeting_team"], seed + "|g"), ctx)
    if doctor and not first:
        ctx["greeting"] = f"Dear {doctor},"
    if chosen in SEEN:                    # what we saw on (or missing from) their website, and only then
        ctx["intro"] = render(pick(SEEN[chosen], seed + "|i"), ctx)
    elif usp and 20 <= len(usp) <= 70:      # a longer line would push the first e-mail over 90 words
        ctx["intro"] = render(pick(t["intro_usp"], seed + "|i"), ctx)
    else:
        ctx["intro"] = render(pick(t["intro_plain"] if place else t["intro_noplace"], seed + "|i"), ctx)
    ctx["pain"] = render(pick(g["pain"], seed + "|p"), ctx)
    ctx["what"] = render(g["what"], ctx)
    # The first follow-up's last offer: outside India the ad campaigns and the website (owner, 30 Nov 2026), in India
    # the website. (The first e-mail has no room left under the 130-word limit; the attached PDF shows the ads.)
    india = (lead.country or "US").upper() == "IN"
    ctx["extra_offer"] = render(WEBSITE_LINE if india else t.get("ads_line", ADS_LINE), ctx)
    # Outside India the ads line takes the place of this sentence (the attached PDF says it), so the follow-up stays
    # under 90 words even for a long clinic name; India's follow-up is unchanged.
    ctx["control_line"] = CONTROL_LINE if india else ""
    ctx["math"] = render(g["math"], ctx)
    ctx["offer"] = render(g.get("offer") or OFFER, ctx)
    ctx["cta"] = render(pick(t["cta"], seed + "|c"), ctx)
    ctx["cta2"] = render(pick(t["cta2"], seed + "|c2"), ctx)
    ctx["next_step"] = t["next_step"]
    rules = pack.rules
    source = t["source_line"] if rules.privacy_notice else (t["offer_line"] if rules.postal_address_required else "")
    ctx["source_line"] = (render(source, ctx) + " ") if source else ""
    ctx["footer"] = render(t["footer"], ctx)
    return ctx


def subject_for(lead, o: dict) -> str:
    pack = PACKS.get(lead.country or "US", PACKS["US"])
    t = texts(o, pack.language)
    g = group_words(o, category_group(lead.category_key))
    chosen = offer_for(lead, o)
    options = t.get("subjects") or {**g, **OFFERS.get(chosen, {})}["subjects"]
    doctor = doctor_of(lead.business)
    name = doctor or short_business(lead.business)
    template = pick(options, lead.key + "|s")
    text = render(template, {"business": name, "clinic": possessive(doctor) + " clinic" if doctor else name})
    room = 60 - len(pack.rules.subject_prefix)
    while len(text) > room and len(name.split()) > 2:       # a long listing name: its first words, never cut mid-word
        name = " ".join(name.split()[:-1])
        text = render(template, {"business": name, "clinic": possessive(doctor) + " clinic" if doctor else name})
    return pack.rules.subject_prefix + text[:1].upper() + text[1:]


FIRST_MAX_WORDS = 89      # relaunch, 11 Dec 2026: under 90 words, the footer not counted


def first_email(lead, o: dict, *, mailbox_name: str = "") -> tuple[str, str]:
    """The first e-mail, under 90 words: when a long clinic name and the line from its website make it longer, the
    line from the website goes first, then the shorter of the practice type's two pain sentences is used."""
    from ..mail.lint import body_without_footer, words

    ctx = context(lead, o, mailbox_name=mailbox_name)
    t = texts(o, PACKS.get(lead.country or "US", PACKS["US"]).language)
    body = render(t["first"], ctx)
    if words(body_without_footer(body, ctx["footer"])) > FIRST_MAX_WORDS:
        place = ctx["place"]
        ctx["intro"] = render(pick(t["intro_plain"] if place else t["intro_noplace"], lead.key + "|i"), ctx)
        body = render(t["first"], ctx)
    if words(body_without_footer(body, ctx["footer"])) > FIRST_MAX_WORDS:
        chosen = offer_for(lead, o)
        pains = {**group_words(o, category_group(lead.category_key)), **OFFERS.get(chosen, {})}["pain"]
        pains = [pains] if isinstance(pains, str) else pains
        ctx["pain"] = render(min(pains, key=lambda p: words(render(p, ctx))), ctx)
        body = render(t["first"], ctx)
    return subject_for(lead, o), body


def follow_up(lead, o: dict, n: int, *, mailbox_name: str = "") -> str:
    """The n-th follow-up (1 = the first one)."""
    ctx = context(lead, o, mailbox_name=mailbox_name)
    options = texts(o, PACKS.get(lead.country or "US", PACKS["US"]).language)["follow_ups"]
    return render(options[min(n - 1, len(options) - 1)], ctx)


def auto_reply(lead, o: dict, *, mailbox_name: str = "") -> str:
    ctx = context(lead, o, mailbox_name=mailbox_name)
    return render(texts(o)["auto_reply"], ctx)


def whatsapp_text(lead, o: dict, reason: str) -> str:
    ctx = context(lead, o)
    return render(texts(o)["whatsapp_opted_in" if reason == "opted_in" else "whatsapp_cold"], ctx)
