"""The lead table the owner works from: one row per clinic, with the doctor, the speciality, the degrees the listing
shows, the hospital the doctor is also listed at, every contact route, and which of our services fit and why.

Everything comes from the listing itself, from rules written here, or from research (research.py): what a public
page says about the doctor, with the page it came from. Nothing is guessed about the person: a column stays empty
unless a source has it (the "Read me" sheet says how to look a doctor up by hand).
"""
from __future__ import annotations

import re

from . import shortlist as sl
from .model import norm_text

# Filled by research (clinicleads/research.py and web searches), only with what a page publishes; blank otherwise.
RESEARCH_COLUMNS = ["Degrees (researched)", "Qualified (year, as published)", "Approx. age",
                    "Experience (as published)", "Hospitals (researched)", "Research: same doctor?",
                    "Registration no. (as published)", "Research notes", "Research sources", "Researched on"]
COLUMNS = ["Priority", "Lead ID", "Doctor", "Clinic / listing", "Speciality", "Degrees (as listed)",
           "Degrees (researched)", "Qualified (year, as published)", "Approx. age", "Experience (as published)",
           "Hospitals (researched)", "Also listed at hospital", "City", "Country", "Area", "Address", "Phone", "Phone type",
           "WhatsApp", "E-mail", "Website", "Facebook", "Instagram", "Services that fit (our suggestion)", "Why these",
           "Extra", "Research: same doctor?", "Registration no. (as published)", "Research notes", "Research sources",
           "Researched on", "Google Maps", "Where the contacts came from", "Key"]
READ_ME = [
    ("What this is", "Every clinic found for these cities, best first. One row per clinic."),
    ("Priority", "High: a hospital doctor with an own clinic, or a strong lead with e-mail. Medium: has e-mail. "
                 "Low: phone only. The e-mail robot writes to High first."),
    ("Doctor", "Filled when the clinic is named after a doctor (\"Dr. Anita Rao ...\"). Otherwise the listing does "
               "not say who the doctor is: ask on the phone."),
    ("Speciality", "From the listing's own name (\"... Best Cardiologist\") or its map category."),
    ("Degrees (as listed)", "Only when the clinic wrote them into its own name (\"Dr X, MBBS, MD\"). Few do. To "
                            "check a doctor's degrees and the year they qualified, search their name on the "
                            "National Medical Commission's Indian Medical Register (nmc.org.in), by hand."),
    ("Researched columns", "Degrees (researched), Qualified, Experience, Hospitals (researched), Registration no.: "
                           "what a public page says about the doctor (their own website, doctor directories, hospital "
                           "pages), in the page's words. Where sites disagree, every figure is shown with the site's "
                           "name. Blank means nothing published was found: nothing is guessed. The pages are in "
                           "Research sources. cg research fills more from the doctors' own websites."),
    ("Approx. age", "Blank unless a page publishes the age or year of birth (none found so far does). The year the "
                    "doctor qualified (Qualified column, or the NMC register) is the nearest real fact: most qualify "
                    "at about 23-24."),
    ("Research: same doctor?", "Sure: the page names this clinic, its website or its phone. Likely: same name and "
                               "same field. Unsure: the name is common or two pages disagree; ask on the call."),
    ("Registration no.", "As the page published it. Check it on the NMC's Indian Medical Register (nmc.org.in) or "
                         "the state dental council before relying on it."),
    ("Also listed at hospital", "The doctor's name also appears on that hospital group's own website (Apollo, "
                                "Fortis, Max ...). A name match, not a confirmation: two doctors can share a name."),
    ("Phone type", "Mobile or landline, from the number itself. A mobile number may be on WhatsApp; that is not "
                   "confirmed. WhatsApp shows a number only where the clinic published one as WhatsApp."),
    ("Services that fit", "Our suggestion from the speciality and the listing, for your call: the receptionist and "
                          "reminders fit every clinic; the rest depends on the kind of practice."),
    ("Status", "Write call results in the Google Sheet's Status column, not here: anything typed there stops "
               "the robot's e-mails to that clinic."),
]

# Where to check a doctor by hand, per country (cities.csv cc). The register is the source of truth, not us.
REGISTERS = {
    "IN": "the National Medical Commission's Indian Medical Register (nmc.org.in) or the state dental council",
    "US": "the NPI Registry (npiregistry.cms.hhs.gov) and the state medical or dental board's licence lookup",
    "GB": "the GMC's medical register (gmc-uk.org) or, for dentists, the GDC register (gdc-uk.org)",
    "IE": "the Medical Council's register (medicalcouncil.ie) or the Dental Council's (dentalcouncil.ie)",
    "CA": "the College of Physicians and Surgeons of Ontario (cpso.on.ca), or the Collège des médecins du Québec "
          "for Gatineau; dentists: the Royal College of Dental Surgeons of Ontario",
    "AU": "the Ahpra register of practitioners (ahpra.gov.au)",
    "NZ": "the Medical Council of New Zealand register (mcnz.org.nz) or the Dental Council's (dcnz.org.nz)",
    "AE": "the Abu Dhabi Department of Health's professional search (doh.gov.ae)",
    "SG": "the Singapore Medical Council's register (SPRS, prs.moh.gov.sg) or the Singapore Dental Council's",
}
# Google reviews are offered only where the regulator allows them (docs/STRATEGY.md, REVIEW_COUNTRIES).
REVIEW_COUNTRIES = {"US", "GB"}


def read_me(cc: str = "IN") -> list[tuple[str, str]]:
    """The "Read me" sheet, with the register of this country."""
    cc = (cc or "IN").upper()
    if cc == "IN":
        return READ_ME
    reg = REGISTERS.get(cc, "the country's medical register")
    out = []
    for k, v in READ_ME:
        if k == "Degrees (as listed)":
            v = ("Only when the clinic wrote them into its own name (\"Dr X, MD, FACS\"). Few do. To check a doctor's "
                 f"degrees and licence, search their name on {reg}, by hand.")
        elif k == "Approx. age":
            v = ("Blank unless a page publishes the age or year of birth. The year the doctor qualified (Qualified "
                 "column, or the register) is the nearest real fact.")
        elif k == "Registration no.":
            v = f"As the page published it. Check it on {reg} before relying on it."
        elif k == "Also listed at hospital":
            v = ("The doctor's name also appears on a hospital's own website. A name match, not a confirmation: two "
                 "doctors can share a name.")
        elif k == "Services that fit":
            v += (" Google reviews are suggested only in the US and the UK, and only within Google's rules: every "
                  "patient asked, never only the happy ones, no reward of any kind." if cc in REVIEW_COUNTRIES else
                  " No Google reviews here: the rules of this country do not allow us to offer them.")
        out.append((k, v))
    out.append(("Time zone", "E-mails go out in the clinic's own office hours (its city's time zone). Call it in its "
                             "hours too: the City column says where it is."))
    return out


# (words in the listing, the speciality shown). The first that matches wins, so narrower names come first.
SPECIALITIES = [
    (("orthodont", "braces", "aligner"), "Orthodontics"),
    (("implant",), "Dental implants"),
    (("dental", "dentist", "dentistry", "endodont", "periodont", "prosthodont", "tooth", "teeth", "root canal",
      "smile"), "Dentistry"),
    (("ivf", "fertility", "infertility", "test tube"), "Fertility (IVF)"),
    (("gynae", "gynec", "gyneco", "gynaeco", "obstet", "maternity", "women"), "Obstetrics & gynaecology"),
    (("cardio", "heart"), "Cardiology"),
    (("paediatric", "pediatric", "child", "children", "kids", "neonat"), "Paediatrics"),
    (("physio", "rehab", "chiropract"), "Physiotherapy"),
    (("orthop", "ortho ", "spine", "knee", "joint", "bone", "sports injur"), "Orthopaedics"),
    (("derma", "skin", "cosmet", "aesthetic", "hair", "laser", "trichol"), "Dermatology & cosmetic"),
    (("ophthal", "eye", "lasik", "retina", "cataract", "vision", "netralaya"), "Ophthalmology"),
    ((" ent ", "ent clinic", "ear nose", "otorhino", "hearing"), "ENT"),
    (("neuro", "brain"), "Neurology"),
    (("urolog", "kidney stone", "andrology"), "Urology"),
    (("nephro", "kidney", "dialysis"), "Nephrology"),
    (("gastro", "liver", "hepat", "endoscop"), "Gastroenterology"),
    (("diabet", "endocrin", "thyroid", "obesity"), "Diabetes & endocrinology"),
    (("psychiat", "mental", "psycholog", "counsel", "de-addiction"), "Psychiatry & mental health"),
    (("pulmo", "chest", "asthma", "lung", "respir"), "Pulmonology"),
    (("onco", "cancer"), "Oncology"),
    (("piles", "fistula", "proctolog", "laparoscop", "surgeon", "surgery"), "Surgery"),
    (("homoeo", "homeo"), "Homeopathy"),
    (("ayurved", "ayush", "panchakarma"), "Ayurveda"),
    (("physician", "general", "family", "medicine", "polyclinic", "medical centre", "medical center"),
     "General medicine"),
]
CATEGORY_SPECIALITY = {"Dental clinic": "Dentistry", "Skin / Hair / Cosmetic clinic": "Dermatology & cosmetic",
                       "Eye clinic": "Ophthalmology", "Fertility / Women's clinic": "Obstetrics & gynaecology",
                       "Orthopaedic / Physiotherapy clinic": "Orthopaedics", "Doctor's clinic": "",
                       "Clinic / Polyclinic": "General medicine"}
DEGREES = re.compile(r"\b(MBChB|MBBS|DDS|DMD|MRCGP|FRACP|FRACS|FRCSC|FRCPC|MFDS|M\.B\.B\.S|BDS|MDS|MD|M\.D|MS|M\.S|DNB|DM|MCh|M\.Ch|FRCS|MRCP|MRCOG|DGO|DCH|DDVL|DVD|"
                     r"DLO|DOMS|DO|BPT|MPT|BAMS|BHMS|BUMS|FCPS|FICS|FACS|FIAGES|PhD|MPH|FRCP|FRCOG|DPM)\b\.?")

SERVICES = {
    "receptionist": "Receptionist 24/7",
    "reminders": "Appointment reminders",
    "followups": "Follow-ups the doctor advises",
    "rebook": "Missed visits rebooked",
    "postvisit": "Post-visit check",
    "feedback": "Private patient feedback",
    "reviews": "Google reviews (Google's rules)",
    "sheet": "Morning sheet",
    "website": "Website",
}
# Specialities whose patients come back on the doctor's advice (sittings, courses, reviews, recalls).
FOLLOW_UP = {"Orthodontics", "Dental implants", "Dentistry", "Fertility (IVF)", "Obstetrics & gynaecology",
             "Cardiology", "Paediatrics", "Physiotherapy", "Orthopaedics", "Dermatology & cosmetic", "Ophthalmology",
             "Diabetes & endocrinology", "Nephrology", "Oncology", "Psychiatry & mental health", "ENT", "Urology",
             "Gastroenterology", "Pulmonology", "Neurology", "Surgery"}
# Treatments spread over several visits, where a missed one breaks the plan.
MULTI_VISIT = {"Orthodontics", "Dental implants", "Dentistry", "Physiotherapy", "Dermatology & cosmetic",
               "Fertility (IVF)"}
# Procedures after which a check the next day is kind and catches problems early.
PROCEDURES = {"Dental implants", "Dentistry", "Ophthalmology", "Dermatology & cosmetic", "Orthopaedics", "Surgery",
              "Fertility (IVF)", "Obstetrics & gynaecology", "Urology"}
WHY = {
    "Orthodontics": "monthly brace adjustments", "Dental implants": "implants need several sittings",
    "Dentistry": "next sittings and six-month checks", "Fertility (IVF)": "visits on exact cycle days",
    "Obstetrics & gynaecology": "antenatal check-ups on a schedule", "Cardiology": "regular reviews and tests",
    "Paediatrics": "vaccination and growth visits", "Physiotherapy": "treatment plans of many sessions",
    "Orthopaedics": "post-fracture and post-surgery reviews", "Dermatology & cosmetic": "courses of sittings",
    "Ophthalmology": "post-operative and yearly eye checks", "Diabetes & endocrinology": "three-monthly reviews",
}


def speciality(name: str, category: str) -> str:
    text = f" {norm_text(name)} "
    for words, label in SPECIALITIES:
        if any(f" {w.strip()}" in text if w.startswith(" ") else w in text for w in words):
            return label
    return CATEGORY_SPECIALITY.get(category, "")


def degrees(name: str) -> str:
    found = []
    for m in DEGREES.finditer(name or ""):
        d = m.group(1).replace(".", "")
        d = {"MCh": "MCh", "MBBS": "MBBS"}.get(d, d)
        if d not in found:
            found.append(d)
    return ", ".join(found)


def phone_type(phone: str, region: str = "IN") -> str:
    line = (phone or "").split("\n")[0].strip()
    first, _, label = line.partition("(")
    first, label = first.strip(), label.rstrip(")").strip().lower()
    if not first:
        return ""
    if label.startswith("mobile/landline") or label.startswith("landline/mobile"):
        return "Mobile or landline"
    if label.startswith("mobile"):
        return "Mobile (may be on WhatsApp)"
    if label.startswith("landline") or label.startswith("fixed"):
        return "Landline"
    try:
        import phonenumbers

        n = phonenumbers.parse(first, (region or "IN").upper())
        t = phonenumbers.number_type(n)
    except Exception:  # noqa: BLE001 - an odd number is still shown, just without a type
        return ""
    from phonenumbers import PhoneNumberType as P

    if t == P.MOBILE:
        return "Mobile (may be on WhatsApp)"
    if t == P.FIXED_LINE:
        return "Landline"
    if t == P.FIXED_LINE_OR_MOBILE:
        return "Mobile or landline"
    return ""


def services(spec: str, *, hospital: bool, own_site: bool, has_mail: bool, country: str = "IN") -> tuple[list[str], str]:
    """Our suggestion of which services fit this clinic, and why, in a sentence for the call."""
    pick = ["receptionist", "reminders"]
    why = []
    if hospital:
        why.append("also works at a hospital: nobody answers the clinic phone while the doctor is there")
    else:
        why.append("every missed call can go to another clinic")
    if spec in FOLLOW_UP:
        pick.append("followups")
        if spec in WHY:
            why.append(f"{spec.lower()} means {WHY[spec]}")
    if spec in MULTI_VISIT:
        pick.append("rebook")
    if spec in PROCEDURES:
        pick.append("postvisit")
    if hospital:
        pick.append("sheet")
    if not own_site:
        pick.append("website")
        why.append("no website of its own")
    pick.append("feedback")
    if (country or "").upper() in REVIEW_COUNTRIES:
        pick.append("reviews")
    return [SERVICES[p] for p in pick], "; ".join(why).capitalize() + "."


def rows_for(exports: list[tuple[dict, list[dict]]]) -> list[dict]:
    """The table for these cities (city row from config/cities.csv, that city's lead finder export), best first."""
    out = []
    for city, leads in exports:
        lists = sl.build([(city, leads)])
        rosters = sl.roster_domains(leads)
        consult = {h["Key"]: h for h in lists["Consultants"]}
        for r in lists["Clinics"]:
            name = r.get("Business Name", "")
            hit = consult.get(r.get("Key"))
            doctor = hit["Hospital Doctor"] if hit else ""
            if not doctor:
                from clinicreach.outreach.templates import doctor_of

                doctor = doctor_of(name)
            has_mail = bool(r.get("Emails", "").strip())
            own = sl.own_site(r.get("Website", ""), rosters)
            spec = speciality(name, r.get("Category", ""))
            if hit and hit.get("Hospital Specialty") and not spec:
                spec = CATEGORY_SPECIALITY.get(hit["Hospital Specialty"], "")
            cc = (city.get("cc") or "IN").upper()
            fits, why = services(spec, hospital=bool(hit), own_site=own, has_mail=has_mail, country=cc)
            if hit and hit["Match"] == "strong":
                priority = "High"
            elif has_mail and r["Score"] >= 85:
                priority = "High"
            else:
                priority = "Medium" if has_mail else "Low"
            extra = []
            if hit:
                extra.append(f"{hit['Match']} name match with a doctor on {hit['Listed on']}: confirm before calling "
                             f"it a hospital connection")
            if not r.get("Phones", "").strip():
                extra.append("no phone published")
            if r.get("Website") and not own:
                extra.append(f"its only web page is a listing ({sl.domain(r['Website'])})")
            out.append({
                "Priority": priority, "Lead ID": r.get("Lead ID", ""), "Doctor": doctor, "Clinic / listing": name,
                "Speciality": spec or "Not stated", "Degrees (as listed)": degrees(name),
                "Also listed at hospital": hit["Listed on"] if hit else "", "City": city["city"],
                "Area": r.get("Area", ""), "Address": r.get("Address", ""), "Phone": r.get("Phones", ""),
                "Phone type": phone_type(r.get("Phones", ""), cc), "Country": city.get("country", ""), "WhatsApp": r.get("WhatsApp", ""),
                "E-mail": r.get("Emails", ""), "Website": r.get("Website", "") if own else "",
                "Facebook": r.get("Facebook", ""), "Instagram": r.get("Instagram", ""),
                "Services that fit (our suggestion)": ", ".join(fits), "Why these": why, "Extra": "; ".join(extra),
                "Google Maps": r.get("Google Maps", ""), "Where the contacts came from": r.get("Contact Sources", ""),
                "Key": r.get("Key", ""), "_score": r["Score"]})
    rank = {"High": 0, "Medium": 1, "Low": 2}
    out.sort(key=lambda x: (rank[x["Priority"]], -x["_score"], not x["Doctor"]))
    return out


COUNTRY_CC = {"India": "IN", "United States": "US", "United Kingdom": "GB", "Ireland": "IE", "Canada": "CA",
              "Australia": "AU", "New Zealand": "NZ", "United Arab Emirates": "AE", "Singapore": "SG"}


def write_xlsx(rows: list[dict], path: str, title: str, cc: str = "") -> int:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    info = wb.active
    info.title = "Read me"
    info.append([title])
    info["A1"].font = Font(bold=True, size=13)
    info.append([])
    if not cc:                  # a table read back (cg research): its Country column says which register
        found = {COUNTRY_CC.get(str(r.get("Country") or ""), "") for r in rows} - {""}
        cc = found.pop() if len(found) == 1 else "IN"
    for k, v in read_me(cc):
        info.append([k, v])
    info.column_dimensions["A"].width = 24
    info.column_dimensions["B"].width = 110
    for row in info.iter_rows(min_row=3):
        row[0].font = Font(bold=True)
        row[1].alignment = Alignment(wrap_text=True, vertical="top")
    ws = wb.create_sheet("Clinics")
    ws.append(COLUMNS)
    for r in rows:
        ws.append([r.get(c, "") for c in COLUMNS])
    head = PatternFill("solid", fgColor="13294B")
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = head
    widths = {"Priority": 9, "Lead ID": 11, "Doctor": 24, "Clinic / listing": 34, "Speciality": 22,
              "Degrees (as listed)": 14, "Degrees (researched)": 36, "Qualified (year, as published)": 22,
              "Approx. age": 10, "Experience (as published)": 24, "Hospitals (researched)": 40,
              "Research: same doctor?": 28, "Registration no. (as published)": 22, "Research notes": 40,
              "Research sources": 50, "Researched on": 12, "Also listed at hospital": 22, "City": 12, "Country": 14, "Area": 16, "Address": 34,
              "Phone": 18, "Phone type": 22, "WhatsApp": 14, "E-mail": 28, "Website": 28, "Facebook": 22,
              "Instagram": 18, "Services that fit (our suggestion)": 46, "Why these": 60, "Extra": 40,
              "Google Maps": 20, "Where the contacts came from": 30, "Key": 14}
    from openpyxl.utils import get_column_letter

    for i, c in enumerate(COLUMNS, start=1):
        ws.column_dimensions[get_column_letter(i)].width = widths.get(c, 16)
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNS))}{len(rows) + 1}"
    wb.save(path)
    return len(rows)
