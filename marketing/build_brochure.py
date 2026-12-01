"""The overview PDF for clinics: two pages, US Letter. Two editions:

    in    India (marketing/brochure.json -> brochure.pdf): no review service. Indian doctors may not ask patients
          for reviews (NMC guidelines, 6 October 2026; docs/STRATEGY.md), so it offers private feedback instead.
    intl  every other market (brochure-intl.json -> brochure-intl.pdf): Google reviews within Google's rules.

    python marketing/build_brochure.py --all                 # both editions (no phone or e-mail in them)
    python marketing/build_brochure.py --edition intl --png  # one edition, with page images to check the layout
    python marketing/build_brochure.py --phone "+91 ..." --email you@x.com --out marketing/own/Aurenflow-Clinics-India-v2.pdf
                                                             # your own copy with your contact details (never uploaded)
    Own copies are named Aurenflow-Clinics-India-vN.pdf / Aurenflow-Clinics-International-vN.pdf: raise N with every
    new version, so a newly saved PDF never shares a name with the old one ( cg pdf  takes the highest N).

Taken over from WorldReach's brochure (Aurenflow International, 13 November 2026) with clinic illustrations.

The look follows financial-services brochures: a serif headline face (Playfair Display) with a clean sans body
(Inter), deep navy with a muted gold accent, warm white, generous space, very little text. Every service is one
short line with a drawn illustration (inline SVG, made here: no stock images, nothing to license). No logo and no
prices (the owner's decision, 13 November 2026). The words live in marketing/brochure.json.

Printed to PDF by Chromium (Playwright, through node), with the fonts embedded (marketing/fonts).
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
INK, NAVY, NAVY2 = "#0E1A2B", "#13294B", "#1F3A63"
GOLD, GOLD_L, GOLD_XL = "#B08D57", "#E6D7BC", "#F4ECDD"
IVORY, PANEL = "#FBF9F4", "#F3EEE4"
SKY, SKY_D = "#D3DDEA", "#8EA6C6"
SKIN, HAIR = "#E7B48E", "#3B2A22"
GREY, LINE = "#566070", "#E4DDCF"


def esc(s) -> str:
    return html.escape(str(s or ""), quote=True)


def fonts_css() -> str:
    out = []
    for f in sorted((HERE / "fonts").glob("*.woff2")):
        family = "Serif" if f.name.startswith("playfair") else "Sans"
        parts = f.stem.split("-")
        weight, style = parts[-2], parts[-1]
        data = base64.b64encode(f.read_bytes()).decode("ascii")
        out.append(f"@font-face {{ font-family: B{family}; font-weight: {weight}; font-style: {style}; "
                   f"src: url(data:font/woff2;base64,{data}) format('woff2'); }}")
    return "\n".join(out)


# ------------------------------------------------------------------------------------------- illustrations
def svg(body: str, w: int = 160, h: int = 120, bg: bool = True) -> str:
    back = (f'<ellipse cx="{w / 2}" cy="{h / 2 + 4}" rx="{w * 0.36}" ry="{h * 0.43}" fill="{PANEL}"/>'
            f'<ellipse cx="{w / 2}" cy="{h - 10}" rx="{w * 0.33}" ry="5" fill="{GOLD_L}" opacity=".55"/>' if bg else "")
    return (f'<svg viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg" stroke-linecap="round" '
            f'stroke-linejoin="round">{back}{body}</svg>')


def star(cx: float, cy: float, r: float, fill: str = GOLD) -> str:
    import math

    pts = []
    for k in range(10):
        rad = r if k % 2 == 0 else r * 0.45
        a = -math.pi / 2 + k * math.pi / 5
        pts.append(f"{cx + rad * math.cos(a):.1f},{cy + rad * math.sin(a):.1f}")
    return f'<polygon points="{" ".join(pts)}" fill="{fill}"/>'


def heart(x: float, y: float, s: float, fill: str) -> str:
    return (f'<path transform="translate({x} {y}) scale({s})" d="M0 -3 C-2 -8 -10 -7 -10 -1 C-10 4 -3 8 0 11 '
            f'C3 8 10 4 10 -1 C10 -7 2 -8 0 -3z" fill="{fill}"/>')


def person(x: float, y: float, coat: str, s: float = 1.0, hair: str = HAIR, walk: bool = False) -> str:
    legs = ('<path d="M-5 24 L-9 40 M5 24 L10 40" stroke="{c}" stroke-width="5"/>' if walk else
            '<path d="M-4 24 L-4 40 M4 24 L4 40" stroke="{c}" stroke-width="5"/>').format(c=INK)
    return (f'<g transform="translate({x} {y}) scale({s})">{legs}'
            f'<path d="M-11 26 C-11 8 11 8 11 26 Z" fill="{coat}"/>'
            f'<rect x="-3" y="2" width="6" height="6" fill="{SKIN}"/>'
            f'<circle cx="0" cy="-4" r="8" fill="{SKIN}"/>'
            f'<path d="M-8 -5 C-8 -14 8 -14 8 -5 C5 -9 -3 -10 -8 -5z" fill="{hair}"/></g>')


ART = {
    "sales": lambda: svg(
        f'<rect x="28" y="54" width="66" height="48" fill="#fff" stroke="{NAVY}" stroke-width="2.4"/>'
        f'<rect x="24" y="40" width="74" height="15" rx="2" fill="{NAVY}"/>'
        + "".join(f'<path d="M{24 + i * 12.33} 55 a6.17 6.17 0 0 0 12.33 0z" fill="{NAVY if i % 2 else GOLD}"/>'
                  for i in range(6))
        + f'<rect x="51" y="70" width="20" height="32" fill="{SKY}" stroke="{NAVY}" stroke-width="2"/>'
          f'<circle cx="66" cy="87" r="1.6" fill="{NAVY}"/>'
          f'<rect x="34" y="66" width="12" height="12" fill="{SKY_D}"/><rect x="76" y="66" width="12" height="12" fill="{SKY_D}"/>'
          f'<rect x="104" y="80" width="9" height="22" rx="1.5" fill="{GOLD_L}"/>'
          f'<rect x="117" y="68" width="9" height="34" rx="1.5" fill="{GOLD_L}"/>'
          f'<rect x="130" y="54" width="9" height="48" rx="1.5" fill="{GOLD}"/>'
          f'<path d="M100 74 L118 58 L126 63 L142 40" fill="none" stroke="{NAVY}" stroke-width="3"/>'
          f'<path d="M134 39 L143 38 L142 47" fill="none" stroke="{NAVY}" stroke-width="3"/>'),
    "social": lambda: svg(
        f'<rect x="52" y="14" width="50" height="94" rx="9" fill="{NAVY}"/>'
        f'<rect x="57" y="23" width="40" height="76" rx="3" fill="#fff"/>'
        f'<circle cx="63" cy="30" r="3.6" fill="{GOLD}"/><rect x="69" y="28" width="20" height="3.2" rx="1.6" fill="{SKY_D}"/>'
        f'<rect x="60" y="37" width="34" height="26" rx="2" fill="{SKY}"/>'
        f'<path d="M77 40.5 L87 48 H67z" fill="{NAVY2}"/><rect x="70" y="48" width="14" height="11" fill="#fff"/>'
        f'<rect x="75" y="52" width="4" height="7" fill="{GOLD}"/>'
        f'<rect x="60" y="67" width="28" height="3" rx="1.5" fill="{SKY}"/><rect x="60" y="73" width="20" height="3" rx="1.5" fill="{SKY}"/>'
        f'<rect x="60" y="81" width="34" height="10" rx="5" fill="{GOLD}"/>'
        f'<text x="77" y="88.4" text-anchor="middle" font-family="BSans" font-weight="700" font-size="6.4" fill="#fff">BOOK</text>'
        f'<circle cx="112" cy="30" r="13" fill="{GOLD}"/>' + heart(112, 29, 0.75, "#fff")
        + f'<rect x="14" y="52" width="32" height="21" rx="10.5" fill="{GOLD_L}"/><path d="M22 72 L19 80 L29 73z" fill="{GOLD_L}"/>'
          f'<circle cx="23" cy="62.5" r="2.2" fill="{NAVY}"/><circle cx="30" cy="62.5" r="2.2" fill="{NAVY}"/>'
          f'<circle cx="37" cy="62.5" r="2.2" fill="{NAVY}"/>'
          f'<path d="M111 80 L131 69 L131 99 L111 89z" fill="{NAVY}"/><rect x="105" y="79" width="7" height="11" rx="2" fill="{NAVY2}"/>'
          f'<path d="M114 89 L118 100" stroke="{NAVY}" stroke-width="3.2"/>'
          f'<path d="M137 75 q5 9 0 18 M143 70 q8 14 0 28" fill="none" stroke="{GOLD}" stroke-width="2.4"/>'),
    "reviews": lambda: svg(
        f'<rect x="46" y="16" width="56" height="92" rx="10" fill="{NAVY}"/>'
        f'<rect x="51" y="25" width="46" height="74" rx="4" fill="#fff"/>'
        f'<circle cx="62" cy="37" r="6" fill="{SKY}"/><rect x="71" y="33" width="20" height="3.5" rx="1.7" fill="{SKY_D}"/>'
        f'<rect x="71" y="39" width="13" height="3" rx="1.5" fill="{SKY}"/>'
        + "".join(star(57 + i * 8.6, 55, 3.9) for i in range(5))
        + f'<rect x="56" y="65" width="36" height="3" rx="1.5" fill="{SKY}"/>'
          f'<rect x="56" y="72" width="30" height="3" rx="1.5" fill="{SKY}"/>'
          f'<rect x="56" y="79" width="33" height="3" rx="1.5" fill="{SKY}"/>'
          f'<rect x="96" y="22" width="44" height="30" rx="11" fill="{GOLD}"/>'
          f'<path d="M106 50 L102 60 L114 51z" fill="{GOLD}"/>' + heart(118, 35, 0.95, "#fff")
        + star(30, 86, 11, GOLD) + star(132, 84, 7, GOLD_L)),
    "followup": lambda: svg(
        f'<rect x="32" y="50" width="80" height="52" rx="5" fill="#fff" stroke="{NAVY}" stroke-width="2.4"/>'
        f'<path d="M32 52 L72 80 L112 52" fill="none" stroke="{NAVY}" stroke-width="2.4"/>'
        f'<path d="M32 100 L62 74 M112 100 L82 74" stroke="{SKY_D}" stroke-width="2"/>'
        f'<circle cx="112" cy="52" r="10" fill="{GOLD}"/>'
        f'<text x="112" y="56.5" text-anchor="middle" font-family="BSans" font-weight="700" font-size="12" fill="#fff">1</text>'
        f'<path d="M58 40 C70 22 98 20 112 30" fill="none" stroke="{GOLD}" stroke-width="2" stroke-dasharray="3 5"/>'
        f'<path d="M116 16 L144 10 L130 34 L124 25z" fill="{NAVY}"/><path d="M124 25 L144 10 L120 30z" fill="{NAVY2}"/>'),
    "reminder": lambda: svg(
        f'<rect x="30" y="30" width="72" height="72" rx="7" fill="#fff" stroke="{NAVY}" stroke-width="2.4"/>'
        f'<path d="M30 48 V37 a7 7 0 0 1 7 -7 H95 a7 7 0 0 1 7 7 V48z" fill="{NAVY}"/>'
        f'<rect x="44" y="23" width="5" height="13" rx="2.5" fill="{GOLD}"/><rect x="83" y="23" width="5" height="13" rx="2.5" fill="{GOLD}"/>'
        + "".join(f'<rect x="{39 + c * 14}" y="{56 + r * 13}" width="8" height="7" rx="1.5" fill="{SKY}"/>'
                  for r in range(3) for c in range(4) if (r, c) != (1, 2))
        + f'<circle cx="71" cy="72.5" r="8.5" fill="{GOLD}"/>'
          f'<path d="M67 72.5 l3 3 l5.5 -6" fill="none" stroke="#fff" stroke-width="2.2"/>'
          f'<path d="M118 52 c-9 0 -12 8 -12 16 v8 l-5 6 h34 l-5 -6 v-8 c0 -8 -3 -16 -12 -16z" fill="{GOLD}"/>'
          f'<circle cx="118" cy="86" r="4.5" fill="{GOLD}"/><circle cx="118" cy="49" r="3" fill="{GOLD}"/>'
          f'<path d="M140 56 q6 10 0 20 M96 56 q-6 10 0 20" fill="none" stroke="{GOLD_L}" stroke-width="2.4"/>'),
    "winback": lambda: svg(
        f'<rect x="84" y="28" width="44" height="76" rx="2" fill="{NAVY}"/>'
        f'<rect x="89" y="33" width="34" height="71" fill="{GOLD_XL}"/>'
        f'<path d="M89 33 L111 40 L111 108 L89 104z" fill="#fff" stroke="{NAVY}" stroke-width="2"/>'
        f'<circle cx="106" cy="72" r="1.8" fill="{NAVY}"/>'
        f'<rect x="80" y="104" width="52" height="5" rx="2" fill="{GOLD}"/>'
        + person(54, 58, SKY_D, 1.05, walk=True)
        + f'<path d="M62 72 Q70 70 76 64" fill="none" stroke="{SKY_D}" stroke-width="5"/><circle cx="77" cy="63" r="3" fill="{SKIN}"/>'
        + heart(106, 14, 1.0, GOLD) + heart(72, 30, 0.6, GOLD_L)),
    "payment": lambda: svg(
        f'<rect x="28" y="44" width="84" height="56" rx="8" fill="{NAVY}"/>'
        f'<rect x="28" y="56" width="84" height="10" fill="{INK}"/>'
        f'<rect x="38" y="74" width="15" height="11" rx="2" fill="{GOLD}"/>'
        f'<rect x="60" y="78" width="40" height="3.5" rx="1.7" fill="{SKY_D}"/>'
        f'<rect x="60" y="86" width="26" height="3.5" rx="1.7" fill="{SKY_D}"/>'
        f'<circle cx="114" cy="46" r="17" fill="{GOLD}"/>'
        f'<path d="M106 46 l6 6 l11 -12" fill="none" stroke="#fff" stroke-width="3.6"/>'
        f'<circle cx="40" cy="30" r="7" fill="{GOLD_L}"/><circle cx="52" cy="24" r="5" fill="{GOLD_L}"/>'),
    "website": lambda: svg(
        f'<rect x="20" y="20" width="120" height="84" rx="8" fill="#fff" stroke="{NAVY}" stroke-width="2.4"/>'
        f'<path d="M20 36 V28 a8 8 0 0 1 8 -8 H132 a8 8 0 0 1 8 8 V36z" fill="{NAVY}"/>'
        f'<circle cx="30" cy="28" r="2.6" fill="{GOLD}"/><circle cx="38" cy="28" r="2.6" fill="{GOLD_L}"/>'
        f'<circle cx="46" cy="28" r="2.6" fill="{SKY_D}"/>'
        f'<rect x="30" y="44" width="56" height="32" rx="4" fill="{SKY}"/>'
        f'<path d="M34 72 L50 56 L60 66 L68 59 L82 72z" fill="{SKY_D}"/><circle cx="74" cy="52" r="4" fill="{GOLD}"/>'
        f'<rect x="94" y="46" width="36" height="5" rx="2.5" fill="{NAVY}"/>'
        f'<rect x="94" y="56" width="30" height="3.5" rx="1.7" fill="{SKY}"/>'
        f'<rect x="94" y="63" width="34" height="3.5" rx="1.7" fill="{SKY}"/>'
        f'<rect x="94" y="72" width="26" height="9" rx="4.5" fill="{GOLD}"/>'
        f'<rect x="30" y="84" width="100" height="3.5" rx="1.7" fill="{SKY}"/>'
        f'<rect x="30" y="91" width="70" height="3.5" rx="1.7" fill="{SKY}"/>'),
    "receptionist": lambda: svg(
        f'<rect x="56" y="12" width="46" height="90" rx="9" fill="{NAVY}"/>'
        f'<rect x="60" y="20" width="38" height="72" rx="3" fill="#fff"/>'
        f'<circle cx="79" cy="42" r="12" fill="{GOLD}"/>'
        f'<g transform="translate(72 35) scale(0.58)" fill="none" stroke="#fff" stroke-width="2.6">{ICONS["phone"]}</g>'
        f'<rect x="66" y="60" width="26" height="4" rx="2" fill="{SKY_D}"/><rect x="70" y="68" width="18" height="3.5" rx="1.7" fill="{SKY}"/>'
        f'<circle cx="70" cy="82" r="4.5" fill="{SKY_D}"/><circle cx="88" cy="82" r="4.5" fill="{GOLD}"/>'
        f'<path d="M110 40 q8 12 0 24 M118 33 q13 19 0 38" fill="none" stroke="{GOLD}" stroke-width="3"/>'
        f'<rect x="10" y="24" width="42" height="26" rx="9" fill="{GOLD_L}"/><path d="M40 49 L48 57 L48 48z" fill="{GOLD_L}"/>'
        f'<text x="31" y="42" text-anchor="middle" font-family="BSerif" font-weight="700" font-size="12" fill="{NAVY}">24/7</text>'),
    "rebook": lambda: svg(
        f'<rect x="24" y="32" width="72" height="70" rx="7" fill="#fff" stroke="{NAVY}" stroke-width="2.4"/>'
        f'<path d="M24 48 V39 a7 7 0 0 1 7 -7 H89 a7 7 0 0 1 7 7 V48z" fill="{NAVY}"/>'
        f'<rect x="38" y="25" width="5" height="13" rx="2.5" fill="{GOLD}"/><rect x="77" y="25" width="5" height="13" rx="2.5" fill="{GOLD}"/>'
        + "".join(f'<rect x="{33 + c * 15}" y="{56 + r * 14}" width="9" height="8" rx="1.5" fill="{SKY}"/>'
                  for r in range(3) for c in range(4) if (r, c) not in ((0, 1), (2, 2)))
        + f'<rect x="48" y="56" width="9" height="8" rx="1.5" fill="{SKY_D}"/>'
          f'<path d="M50 58 l5 4 M55 58 l-5 4" stroke="#fff" stroke-width="1.8"/>'
          f'<circle cx="67.5" cy="88" r="7.5" fill="{GOLD}"/><path d="M64 88 l2.6 2.6 l5 -5.6" fill="none" stroke="#fff" stroke-width="2.2"/>'
          f'<path d="M112 50 a20 20 0 1 1 -3 28" fill="none" stroke="{GOLD}" stroke-width="3.4"/>'
          f'<path d="M104 71 L108 80 L117 76" fill="none" stroke="{GOLD}" stroke-width="3.4"/>'),
    "postvisit": lambda: svg(
        person(52, 62, SKY_D, 1.05)
        + f'<rect x="74" y="16" width="64" height="40" rx="12" fill="#fff" stroke="{NAVY}" stroke-width="2.4"/>'
          f'<path d="M84 55 L78 68 L96 55z" fill="#fff" stroke="{NAVY}" stroke-width="2.4"/><path d="M83 54.5 H97" stroke="#fff" stroke-width="3.5"/>'
        + heart(95, 36, 0.95, GOLD)
        + f'<path d="M110 32 h18 M110 41 h13" stroke="{SKY_D}" stroke-width="3"/>'
          f'<circle cx="120" cy="86" r="13" fill="{GOLD}"/><path d="M114 86 l4.5 4.5 l8 -9" fill="none" stroke="#fff" stroke-width="3"/>'),
    "sheet": lambda: svg(
        f'<rect x="34" y="20" width="64" height="86" rx="6" fill="#fff" stroke="{NAVY}" stroke-width="2.4"/>'
        f'<rect x="52" y="14" width="28" height="12" rx="4" fill="{NAVY}"/>'
        + "".join(f'<path d="M44 {42 + i * 15} l3 3 l6 -7" fill="none" stroke="{GOLD}" stroke-width="2.4"/>'
                  f'<rect x="58" y="{40 + i * 15}" width="{30 - (i % 2) * 8}" height="4" rx="2" fill="{SKY_D if i == 0 else SKY}"/>'
                  for i in range(4))
        + f'<rect x="106" y="72" width="8" height="30" rx="1.5" fill="{GOLD_L}"/>'
          f'<rect x="118" y="60" width="8" height="42" rx="1.5" fill="{GOLD}"/>'
          f'<rect x="130" y="80" width="8" height="22" rx="1.5" fill="{SKY_D}"/>'
          f'<circle cx="122" cy="34" r="13" fill="{GOLD_XL}" stroke="{GOLD}" stroke-width="2"/>'
          f'<path d="M122 26 v8 l6 3" fill="none" stroke="{NAVY}" stroke-width="2.2"/>'),
    "feedback": lambda: svg(
        f'<rect x="30" y="22" width="76" height="52" rx="12" fill="#fff" stroke="{NAVY}" stroke-width="2.4"/>'
        f'<path d="M48 73 L42 88 L62 73z" fill="#fff" stroke="{NAVY}" stroke-width="2.4"/><path d="M47 72.5 H63" stroke="#fff" stroke-width="3.5"/>'
        f'<rect x="42" y="36" width="44" height="4" rx="2" fill="{SKY_D}"/><rect x="42" y="46" width="52" height="4" rx="2" fill="{SKY}"/>'
        f'<rect x="42" y="56" width="34" height="4" rx="2" fill="{SKY}"/>'
        f'<rect x="102" y="62" width="34" height="28" rx="5" fill="{GOLD}"/>'
        f'<path d="M108 62 v-8 a11 11 0 0 1 22 0 v8" fill="none" stroke="{NAVY}" stroke-width="3.4"/>'
        f'<circle cx="119" cy="74" r="3.6" fill="#fff"/><rect x="117.6" y="75" width="2.8" height="8" rx="1.4" fill="#fff"/>'),
    "talk": lambda: svg(
        person(62, 66, NAVY, 1.0) + person(114, 66, GOLD, 1.0, hair="#6B4A32")
        + f'<rect x="36" y="16" width="50" height="30" rx="10" fill="#fff" stroke="{NAVY}" stroke-width="2"/>'
          f'<path d="M54 45 L56 54 L64 45z" fill="#fff" stroke="{NAVY}" stroke-width="2"/>'
          f'<path d="M54 44.5 H65" stroke="#fff" stroke-width="3"/>'
          f'<circle cx="49" cy="31" r="3" fill="{SKY_D}"/><circle cx="61" cy="31" r="3" fill="{SKY_D}"/>'
          f'<circle cx="73" cy="31" r="3" fill="{SKY_D}"/>'
          f'<rect x="96" y="20" width="40" height="26" rx="9" fill="{GOLD_L}"/><path d="M116 45 L112 53 L123 45z" fill="{GOLD_L}"/>'
          f'<text x="116" y="39" text-anchor="middle" font-family="BSerif" font-weight="700" font-size="17" fill="{NAVY}">?</text>'),
    "dig": lambda: svg(
        f'<rect x="26" y="24" width="78" height="74" rx="6" fill="#fff" stroke="{NAVY}" stroke-width="2.4"/>'
        f'<rect x="36" y="70" width="10" height="18" rx="1.5" fill="{SKY}"/><rect x="51" y="58" width="10" height="30" rx="1.5" fill="{SKY_D}"/>'
        f'<rect x="66" y="46" width="10" height="42" rx="1.5" fill="{GOLD_L}"/><rect x="81" y="36" width="10" height="52" rx="1.5" fill="{GOLD}"/>'
        f'<circle cx="104" cy="58" r="20" fill="#ffffff" fill-opacity=".55" stroke="{NAVY}" stroke-width="5"/>'
        f'<path d="M118 72 L136 92" stroke="{NAVY}" stroke-width="8"/>'
        f'<path d="M96 58 l6 6 l10 -12" fill="none" stroke="{GOLD}" stroke-width="3"/>'),
    "list": lambda: svg(
        f'<rect x="36" y="26" width="88" height="58" rx="5" fill="{NAVY}"/>'
        f'<rect x="41" y="31" width="78" height="48" rx="2" fill="#fff"/>'
        + "".join(f'<circle cx="50" cy="{40 + i * 11}" r="3.6" fill="{GOLD if i == 1 else SKY}"/>'
                  f'<rect x="58" y="{38 + i * 11}" width="{50 - (i % 2) * 14}" height="4" rx="2" fill="{SKY_D if i == 1 else SKY}"/>'
                  for i in range(4))
        + f'<path d="M26 92 L36 84 H124 L134 92z" fill="{SKY_D}"/><rect x="26" y="92" width="108" height="5" rx="2" fill="{NAVY}"/>'),
    "approve": lambda: svg(
        f'<rect x="42" y="18" width="62" height="86" rx="5" fill="#fff" stroke="{NAVY}" stroke-width="2.4"/>'
        + "".join(f'<rect x="52" y="{32 + i * 9}" width="{42 - (i % 3) * 8}" height="3.5" rx="1.7" fill="{SKY}"/>'
                  for i in range(6))
        + f'<path d="M52 92 q6 -8 12 0 t12 0" fill="none" stroke="{NAVY}" stroke-width="2"/>'
          f'<circle cx="106" cy="88" r="15" fill="{GOLD}"/>'
          f'<path d="M99 88 l5 5 l10 -11" fill="none" stroke="#fff" stroke-width="3.4"/>'
          f'<path d="M122 26 L92 70 L88 80 L96 74 L126 30z" fill="{NAVY2}"/><path d="M122 26 l4 4" stroke="{GOLD}" stroke-width="4"/>'),
    "growth": lambda: svg(
        person(52, 62, NAVY, 0.95) + person(80, 56, GOLD, 1.05, hair="#6B4A32") + person(108, 62, SKY_D, 0.95)
        + f'<path d="M36 34 L64 22 L84 28 L120 10" fill="none" stroke="{GOLD}" stroke-width="3"/>'
          f'<path d="M111 9 L121 9 L119 19" fill="none" stroke="{GOLD}" stroke-width="3"/>'),
}

ICONS = {
    "search": '<circle cx="10.5" cy="10.5" r="6"/><path d="M15 15l5.5 5.5"/>',
    "people": '<circle cx="8" cy="8" r="3"/><circle cx="16.5" cy="9" r="2.5"/><path d="M2.5 19c.5-4 3-6 5.5-6s5 2 5.5 6M13.5 14.5c1-1 2-1.5 3-1.5 2 0 4 1.6 4.5 5"/>',
    "chat": '<path d="M4 18.5l1.3-3.6A7.5 7.5 0 1 1 8.6 18z"/><path d="M9 10.5h6M9 13.5h4"/>',
    "play": '<rect x="3" y="5.5" width="18" height="13" rx="3.5"/><path d="M10.5 9.5v5l4.3-2.5z"/>',
    "plus": '<circle cx="12" cy="12" r="8.5"/><path d="M12 8.5v7M8.5 12h7"/>',
    "target": '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r="1"/>',
    "pin": '<path d="M12 21s-6.5-5.9-6.5-11a6.5 6.5 0 0 1 13 0c0 5.1-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.4"/>',
    "form": '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8.5 8h7M8.5 12h7M8.5 16h3.5"/>',
    "ab": '<rect x="3" y="5" width="7.5" height="14" rx="1.5"/><rect x="13.5" y="5" width="7.5" height="14" rx="1.5"/>'
          '<path d="M15.6 12.4l1.5 1.5 2.4-3"/><path d="M5.6 12h2.3"/>',
    "chart": '<path d="M4 20h16"/><path d="M7 17v-5M12 17V8M17 17V5"/>',
    "trend": '<path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
    "bolt": '<path d="M13 2.5L5 13.5h6l-1 8 8-11h-6z"/>',
    "cycle": '<path d="M19.5 10.5A7.5 7.5 0 0 0 6 7L4.5 8.5"/><path d="M4.5 4v4.5H9"/>'
             '<path d="M4.5 13.5A7.5 7.5 0 0 0 18 17l1.5-1.5"/><path d="M19.5 20v-4.5H15"/>',
    "megaphone": '<path d="M4 10v4h3l7 4.5V5.5L7 10z"/><path d="M17.5 9a4 4 0 0 1 0 6M7 14l1.5 5h2.5L10 15"/>',
    "gym": '<path d="M5 12h14M3 9v6M21 9v6M6 7v10M18 7v10"/>',
    "yoga": '<circle cx="12" cy="4" r="2"/><path d="M12 7v7M12 9l-6-3M12 9l6-3M4 18c3-3 5-4 8-4s5 1 8 4M6 20h12"/>',
    "karate": '<path d="M2 10.5h7M15 10.5h7M2 13.5h7M15 13.5h7M10.5 14l-3 6M13.5 14l3 6"/><rect x="9" y="9" width="6" height="6" rx="1.2"/>',
    "scissors": '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M8.1 8.1 20 20M8.1 15.9 20 4"/>',
    "bed": '<path d="M3 18V7M3 13h18v5M21 13a3 3 0 0 0-3-3h-8v3"/><circle cx="7" cy="10.5" r="1.8"/>',
    "cup": '<path d="M4 9h13v5a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5zM17 10h1.5a2.5 2.5 0 0 1 0 5H17M8 3c0 2 2 2 2 4M12 3c0 2 2 2 2 4"/>',
    "paw": '<circle cx="7" cy="9" r="1.8"/><circle cx="11" cy="6" r="1.8"/><circle cx="15" cy="7" r="1.8"/>'
           '<circle cx="18" cy="11" r="1.8"/><path d="M8 17c0-3 2-6 5-6s4 3 4 5-1.5 3-4 2.5S8 20 8 17z"/>',
    "tooth": '<path d="M7 3c-2.5 0-4 2-4 4.5 0 3 1.5 5 2 7.5.5 3 1 6 2.5 6s1.5-4 3-6c.4-.6.6-.6 1 0 1.5 2 1.5 6 3 6'
             's2-3 2.5-6c.5-2.5 2-4.5 2-7.5C21 5 19.5 3 17 3c-2 0-3 1-5 1S9 3 7 3z"/>',
    "sparkle": '<path d="M11 3l1.8 5.2L18 10l-5.2 1.8L11 17l-1.8-5.2L4 10l5.2-1.8z"/><path d="M19 14l.7 2 2 .7-2 .7-.7 2-.7-2-2-.7 2-.7z"/>',
    "eye": '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    "care": '<path d="M12 20s-7-4.5-7-10a4 4 0 0 1 7-2.5A4 4 0 0 1 19 10c0 5.5-7 10-7 10z"/><path d="M12 9v5M9.5 11.5h5"/>',
    "bone": '<path d="M17 10c.7-.7 1.7 0 2.5 0a2.5 2.5 0 1 0 0-5 .5.5 0 0 1-.5-.5 2.5 2.5 0 1 0-5 0c0 .8.7 1.8 0 2.5l-7 7'
            'c-.7.7-1.7 0-2.5 0a2.5 2.5 0 0 0 0 5c.3 0 .5.2.5.5a2.5 2.5 0 1 0 5 0c0-.8-.7-1.8 0-2.5z"/>',
    "stethoscope": '<path d="M5 3H4a2 2 0 0 0-2 2v4a6 6 0 0 0 12 0V5a2 2 0 0 0-2-2h-1M8 15a6 6 0 0 0 12 0v-3"/><circle cx="20" cy="10" r="2"/>',
    "wrench": '<path d="M14.7 6.3a4 4 0 0 0 5 5L12 19a2.1 2.1 0 0 1-3-3l7.7-7.7a4 4 0 0 0-2-2zM14.7 6.3 17 4"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "phone": '<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 '
             '2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1 1 .4 1.9.7 2.8a2 2 0 0 1-.5 2.1L8 9.9a16 16 0 0 0 6 6l1.3-1.3a2 2 '
             '0 0 1 2.1-.5c.9.3 1.8.6 2.8.7a2 2 0 0 1 1.7 2z"/>',
    "mail": '<rect x="2.5" y="5" width="19" height="14" rx="2"/><path d="M3 6.5l9 6.5 9-6.5"/>',
}


def icon(name: str, size: int = 22, color: str = GOLD, width: float = 1.7) -> str:
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="{width}" '
            f'stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>')


# ------------------------------------------------------------------------------------------- the pages
CSS = f"""
@page {{ size: 8.5in 11in; margin: 0; }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ font-family: BSans, Arial, sans-serif; color: {INK}; font-size: 10.5pt; line-height: 1.45; background: #fff; }}
.page {{ width: 8.5in; height: 11in; padding: 0.55in 0.65in 0.45in; position: relative; overflow: hidden;
         page-break-after: always; display: flex; flex-direction: column; background: #fff; }}
.page > * {{ flex-shrink: 0; }}   /* nothing may be squeezed: too much text must show up as overflow */
.top {{ display: flex; justify-content: space-between; align-items: baseline; padding-bottom: 10px;
        border-bottom: 1px solid {GOLD}; }}
.mark {{ font-family: BSerif; font-weight: 600; font-size: 13pt; letter-spacing: 3.5px; color: {NAVY}; }}
.tag {{ font-size: 7.8pt; letter-spacing: 2.2px; text-transform: uppercase; color: {GREY}; font-weight: 600; }}
.hero {{ margin-top: 0.2in; background: {NAVY}; border-radius: 18px; padding: 20px 30px 22px; position: relative;
         overflow: hidden; }}
.hero::before {{ content: ""; position: absolute; right: -70px; top: -70px; width: 250px; height: 250px;
                 border-radius: 50%; border: 1.5px solid rgba(176, 141, 87, .45); }}
.hero::after {{ content: ""; position: absolute; right: 40px; bottom: -120px; width: 220px; height: 220px;
                border-radius: 50%; border: 1.5px solid rgba(176, 141, 87, .28); }}
.eyebrow {{ color: {GOLD}; font-size: 8.6pt; letter-spacing: 2.8px; text-transform: uppercase; font-weight: 700;
            position: relative; }}
h1 {{ font-family: BSerif; font-weight: 500; font-size: 31pt; line-height: 1.08; letter-spacing: -0.5px;
      color: #fff; margin-top: 10px; max-width: 6.4in; position: relative; }}
h1 em {{ font-style: italic; font-weight: 400; color: {GOLD_L}; }}
.sub {{ font-size: 11pt; color: #C9D3E2; margin-top: 10px; max-width: 6.2in; line-height: 1.5; position: relative; }}
.figs {{ display: grid; grid-template-columns: repeat(3, 1fr); margin-top: 0.2in; border-top: 1px solid {LINE};
         border-bottom: 1px solid {LINE}; }}
.fig {{ padding: 12px 14px; display: flex; align-items: center; gap: 12px; }}
.fig + .fig {{ border-left: 1px solid {LINE}; }}
.fig .v {{ font-family: BSerif; font-weight: 500; font-size: 26pt; line-height: 1; color: {GOLD}; letter-spacing: -0.5px;
           flex: none; }}
.fig .v sup {{ font-family: BSans; font-size: 9pt; color: {GREY}; margin-left: 2px; vertical-align: top; }}
.fig .t {{ font-size: 8.9pt; color: {GREY}; line-height: 1.3; }}
.grow {{ display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }}
.gtile {{ background: {NAVY}; border-radius: 16px; padding: 10px 16px 10px 10px; display: grid;
          grid-template-columns: 1.15in 1fr; gap: 14px; align-items: center; }}
.gtile .art {{ background: {IVORY}; border-radius: 12px; height: 1.0in; display: flex; align-items: center;
               justify-content: center; }}
.gtile .art svg {{ height: 0.94in; width: auto; }}
.gtile b {{ display: block; font-family: BSerif; font-weight: 600; font-size: 13pt; line-height: 1.2; color: #fff; }}
.gtile p {{ color: #C9D3E2; font-size: 9.3pt; margin-top: 4px; line-height: 1.38; }}
.ads {{ margin-top: 0.14in; border: 1.6px solid {GOLD}; background: {GOLD_XL}; border-radius: 18px;
        padding: 12px 16px 13px 20px; display: grid; grid-template-columns: 2.75in 1fr; gap: 16px; align-items: center; }}
.ads .k {{ display: flex; align-items: center; gap: 8px; color: {GOLD}; font-size: 8pt; letter-spacing: 2.6px;
           text-transform: uppercase; font-weight: 700; }}
.ads h2 {{ font-family: BSerif; font-weight: 600; font-size: 19pt; line-height: 1.1; color: {NAVY}; margin-top: 6px; }}
.ads p {{ color: {GREY}; font-size: 9.2pt; margin-top: 6px; line-height: 1.38; }}
.chips {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }}
.chip {{ display: flex; align-items: center; gap: 9px; background: #fff; border: 1px solid {GOLD_L}; border-radius: 11px;
         padding: 5px 9px; font-size: 9.2pt; font-weight: 600; color: {NAVY}; line-height: 1.15; white-space: nowrap; }}
.chip small {{ display: block; font-weight: 500; color: {GREY}; font-size: 7.6pt; }}
.chip.all small {{ display: inline; color: {GOLD_L}; margin-left: 6px; }}
.chip .i {{ width: 25px; height: 25px; border-radius: 50%; background: {NAVY}; display: flex; align-items: center;
            justify-content: center; flex: none; }}
.chip.all {{ grid-column: 1 / -1; background: {NAVY}; color: #fff; border-color: {NAVY}; }}
.chip.all .i {{ background: {GOLD}; }}
/* the edition with the ad band: everything below it a little tighter, so page one still fits (India unchanged) */
.with-ads .hero {{ margin-top: 0.14in; padding: 15px 28px 16px; }}
.with-ads h1 {{ font-size: 25pt; margin-top: 6px; }}
.with-ads .sub {{ font-size: 10pt; margin-top: 7px; }}
.with-ads .figs {{ margin-top: 0.12in; }}
.with-ads .fig {{ padding: 8px 14px; }}
.with-ads .label {{ margin: 0.16in 0 10px; }}
.with-ads .tile .art {{ height: 0.74in; }}
.with-ads .tile .art svg {{ height: 0.7in; }}
.with-ads .tile b {{ font-size: 13.2pt; margin-top: 6px; }}
.with-ads .tile p {{ font-size: 9.5pt; }}
.growline {{ margin-top: 0.15in; display: flex; align-items: center; gap: 14px; background: {NAVY}; border-radius: 14px;
             padding: 8px 18px 8px 8px; }}
.growline .art {{ background: {IVORY}; border-radius: 10px; width: 0.95in; height: 0.62in; display: flex;
                  align-items: center; justify-content: center; flex: none; }}
.growline .art svg {{ height: 0.6in; width: auto; }}
.growline b {{ font-family: BSerif; font-weight: 600; font-size: 12.5pt; color: #fff; }}
.growline p {{ color: #C9D3E2; font-size: 9pt; margin-top: 2px; line-height: 1.35; }}
/* ---- the ads-first layout (international edition v4, owner 1 Dec 2026): page 1 the ad campaigns, page 2 the
   automation. Its own classes only, so the India edition is unchanged. */
.af-hero {{ margin-top: 0.16in; background: {NAVY}; border-radius: 20px; padding: 18px 26px 18px; position: relative;
            overflow: hidden; display: grid; grid-template-columns: 1fr 2.15in; gap: 22px; align-items: center; }}
.af-hero::before {{ content: ""; position: absolute; right: -80px; top: -90px; width: 260px; height: 260px;
                    border-radius: 50%; border: 1.5px solid rgba(176, 141, 87, .4); }}
.af-hero h1 {{ font-size: 28pt; margin-top: 8px; max-width: none; }}
.af-hero .sub {{ font-size: 10.8pt; margin-top: 10px; max-width: none; }}
.price {{ position: relative; background: {GOLD_XL}; border-radius: 16px; padding: 16px 16px 14px; text-align: center; }}
.price .from {{ font-size: 8pt; letter-spacing: 2.4px; text-transform: uppercase; color: {GREY}; font-weight: 700; }}
.price .amt {{ font-family: BSerif; font-weight: 600; font-size: 44pt; line-height: 1; color: {NAVY}; margin-top: 4px; }}
.price .amt.long {{ font-size: 37pt; }}
.price .amt .cur {{ font-size: 0.8em; margin-right: 2px; }}
.price .amt small {{ display: block; font-family: BSans; font-size: 11.5pt; font-weight: 600; color: {GOLD};
                    margin-top: 4px; letter-spacing: 0.5px; }}
.price .note {{ font-size: 8.4pt; color: {GREY}; margin-top: 7px; line-height: 1.35; }}
.chan {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }}
.ch {{ border: 1px solid {LINE}; border-radius: 14px; padding: 10px 12px 10px; background: #fff; }}
.ch .i {{ width: 36px; height: 36px; border-radius: 50%; background: {NAVY}; display: flex; align-items: center;
          justify-content: center; }}
.ch b {{ display: block; font-family: BSerif; font-weight: 600; font-size: 12.4pt; color: {NAVY}; margin-top: 7px;
         line-height: 1.15; }}
.ch p {{ font-size: 9pt; color: {GREY}; margin-top: 4px; line-height: 1.35; }}
.anyp {{ margin-top: 10px; display: flex; align-items: center; gap: 10px; font-size: 9.6pt; color: {NAVY};
         font-weight: 600; }}
.anyp span.i {{ width: 24px; height: 24px; border-radius: 50%; background: {GOLD}; display: flex; align-items: center;
                justify-content: center; flex: none; }}
.ben {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; }}
.ben .b {{ background: {IVORY}; border-radius: 16px; overflow: hidden; }}
.ben .b .art {{ height: 0.8in; display: flex; align-items: center; justify-content: center; }}
.ben .b .art svg {{ height: 0.78in; width: auto; }}
.ben .b .t {{ padding: 0 14px 11px; }}
.ben .b b {{ display: block; font-family: BSerif; font-weight: 600; font-size: 14pt; color: {NAVY}; line-height: 1.15; }}
.ben .b p {{ font-size: 9.5pt; color: {GREY}; margin-top: 4px; line-height: 1.38; }}
.flow {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 0; border: 1px solid {LINE}; border-radius: 14px;
         overflow: hidden; }}
.flow div {{ padding: 8px 12px; font-size: 9pt; color: {INK}; line-height: 1.35; }}
.flow div + div {{ border-left: 1px solid {LINE}; }}
.flow em {{ display: block; font-family: BSerif; font-style: italic; color: {GOLD}; font-size: 13pt; }}
.flow b {{ color: {NAVY}; }}
.af2-head {{ margin-top: 0.16in; }}
.chips-line {{ position: relative; margin-top: 12px; color: {GOLD_L}; font-size: 8.2pt; letter-spacing: 1.1px;
               text-transform: uppercase; font-weight: 700; }}
.funnel {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 0; }}
.fs {{ position: relative; padding: 12px 22px 12px 26px; color: #fff; min-height: 1.18in;
       clip-path: polygon(0 0, calc(100% - 16px) 0, 100% 50%, calc(100% - 16px) 100%, 0 100%, 16px 50%); }}
.fs1 {{ background: {NAVY2}; clip-path: polygon(0 0, calc(100% - 16px) 0, 100% 50%, calc(100% - 16px) 100%, 0 100%);
        border-radius: 12px 0 0 12px; padding-left: 16px; }}
.fs2 {{ background: {NAVY}; margin-left: -6px; }}
.fs3 {{ background: #0E1F3A; margin-left: -6px; }}
.fs4 {{ background: {GOLD}; margin-left: -6px; }}
.fs .k {{ font-size: 7.2pt; letter-spacing: 1.2px; white-space: nowrap; text-transform: uppercase; font-weight: 700; color: {GOLD_L}; }}
.fs4 .k {{ color: {NAVY}; }}
.fs b {{ display: block; font-family: BSerif; font-weight: 600; font-size: 13.2pt; line-height: 1.15; margin-top: 4px; }}
.fs p {{ font-size: 8.6pt; color: #C9D3E2; margin-top: 3px; line-height: 1.3; }}
.fs4 p {{ color: {NAVY}; }}
.two {{ display: grid; grid-template-columns: 1fr 3.05in; gap: 22px; margin-top: 0.2in; }}
.inc {{ list-style: none; display: grid; gap: 7px; }}
.inc li {{ display: flex; gap: 8px; align-items: flex-start; font-size: 9.3pt; color: {GREY}; line-height: 1.33; }}
.inc li svg {{ flex: none; margin-top: 1px; }}
.inc li b {{ color: {NAVY}; }}
.dash svg {{ width: 100%; height: auto; display: block; }}
.stat {{ margin-top: 0.18in; display: flex; align-items: center; gap: 18px; border-top: 1px solid {LINE};
         border-bottom: 1px solid {LINE}; padding: 10px 4px; }}
.stat .v {{ font-family: BSerif; font-weight: 600; font-size: 34pt; color: {GOLD}; line-height: 1; flex: none; }}
.stat .v sup {{ font-family: BSans; font-size: 9pt; color: {GREY}; vertical-align: top; }}
.stat .t {{ font-size: 10pt; color: {GREY}; line-height: 1.4; }}
.stat .t b {{ color: {NAVY}; }}
.ads1 .label {{ margin: 0.19in 0 10px; }}
.af2-head h2 {{ font-family: BSerif; font-weight: 500; font-size: 25pt; line-height: 1.1; color: {NAVY}; }}
.af2-head h2 em {{ color: {GOLD}; }}
.af2-head p {{ font-size: 10.6pt; color: {GREY}; margin-top: 7px; max-width: 6.6in; }}
.steps.short .step .art {{ height: 1.05in; }}
.with-ads .ind {{ padding: 7px 12px; }}
.with-ads .cta {{ padding: 20px 28px; }}
.with-ads .af2-head + .label + .grid .tile .art {{ height: 0.64in; }}
.with-ads .af2-head + .label + .grid .tile .art svg {{ height: 0.6in; }}
.steps.short .step .art svg {{ height: 0.86in; margin-top: 6px; }}
.steps.short .step b {{ font-size: 11.6pt; margin-top: 8px; }}
.steps.short .step p {{ font-size: 9.2pt; }}
/* ---- the leads-first page one (India v5, owner 1 Dec 2026): performance campaigns, the funnel, the numbers we
   manage, the playbook and a sample report. Its own classes only (lf-), so the other layouts are unchanged. */
.lf .af-hero {{ padding: 17px 24px 17px 26px; grid-template-columns: 1fr 2.05in; }}
.lf .af-hero h1 {{ font-size: 27pt; }}
.lf .price .amt, .lf-rep strong {{ font-variant-numeric: lining-nums; font-feature-settings: "lnum"; }}
.lf .af-hero .sub {{ font-size: 10pt; margin-top: 8px; }}
.lf .af-hero .strap {{ margin-top: 9px; color: {GOLD_L}; font-size: 9.6pt; font-weight: 600; position: relative; }}
.lf .label {{ margin: 0.17in 0 8px; }}
.lf-pills {{ display: flex; gap: 6px; margin-top: 10px; }}
.lf-pills div {{ flex: 1 1 auto; display: flex; align-items: center; gap: 6px; border: 1px solid {LINE}; border-radius: 999px;
                 padding: 4px 8px 4px 4px; font-size: 8pt; font-weight: 600; color: {NAVY}; white-space: nowrap; }}
.lf-pills .i {{ width: 21px; height: 21px; border-radius: 50%; background: {NAVY}; display: flex; align-items: center;
                justify-content: center; flex: none; }}
.lf-pills div.all {{ background: {NAVY}; color: #fff; border-color: {NAVY}; }}
.lf-pills div.all .i {{ background: {GOLD}; }}
.lf-kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }}
.lf-kpi {{ border: 1px solid {LINE}; border-radius: 13px; padding: 9px 12px 9px; position: relative; background: #fff; }}
.lf-kpi .ab {{ font-family: BSerif; font-weight: 600; font-size: 21pt; line-height: 1; color: {NAVY}; }}
.lf-kpi svg.spark {{ position: absolute; right: 11px; top: 12px; }}
.lf-kpi .dir {{ display: inline-block; margin-top: 5px; font-size: 6.9pt; letter-spacing: 1.4px; text-transform: uppercase;
                font-weight: 700; color: {GOLD}; background: {GOLD_XL}; border-radius: 6px; padding: 2px 6px; }}
.lf-kpi b {{ display: block; font-size: 9.2pt; color: {NAVY}; margin-top: 5px; line-height: 1.2; }}
.lf-kpi p {{ font-size: 8.4pt; color: {GREY}; margin-top: 2px; line-height: 1.32; }}
.lf-funnel svg {{ display: block; }}
.lf-fsteps {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 0; margin-top: 4px; }}
.lf-fsteps div {{ padding: 0 10px 0 2px; font-size: 8.5pt; color: {GREY}; line-height: 1.32; }}
.lf-fsteps b {{ color: {NAVY}; }}
.lf-row {{ display: grid; grid-template-columns: 1fr 2.95in; gap: 16px; align-items: stretch; }}
.lf-play {{ display: grid; grid-template-columns: 1fr 1fr; column-gap: 12px; row-gap: 9px; align-content: start; }}
.lf-play div {{ display: grid; grid-template-columns: 27px 1fr; gap: 8px; align-items: start; }}
.lf-play .i {{ width: 27px; height: 27px; border-radius: 50%; background: {NAVY}; display: flex; align-items: center;
               justify-content: center; }}
.lf-play b {{ display: block; font-size: 9.1pt; color: {NAVY}; line-height: 1.2; }}
.lf-play p {{ font-size: 8.2pt; color: {GREY}; line-height: 1.3; margin-top: 1px; }}
.lf-rep {{ background: {NAVY}; border-radius: 15px; padding: 11px 13px 10px; color: #fff; display: flex;
           flex-direction: column; }}
.lf-rep .h {{ display: flex; justify-content: space-between; align-items: center; font-size: 8pt; font-weight: 700;
              letter-spacing: 1.6px; text-transform: uppercase; color: {GOLD_L}; }}
.lf-rep .h span:last-child {{ background: {GOLD}; color: #fff; border-radius: 6px; padding: 2px 7px; letter-spacing: 1px; }}
.lf-rep .t {{ font-family: BSerif; font-size: 12pt; font-weight: 600; margin-top: 2px; }}
.lf-rep .k {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 5px; margin-top: 6px; }}
.lf-rep .k div {{ background: rgba(255, 255, 255, .07); border-radius: 8px; padding: 5px 6px; }}
.lf-rep .k small {{ display: block; font-size: 6.5pt; color: #AEBBD0; letter-spacing: .2px; line-height: 1.15; white-space: nowrap; }}
.lf-rep .k strong {{ display: block; font-family: BSerif; font-size: 12.5pt; font-weight: 600; line-height: 1.1;
                     margin-top: 2px; }}
.lf-rep .k strong.g {{ color: {GOLD_L}; }}
.lf-rep svg {{ display: block; margin-top: 6px; }}
.lf-rep .lg {{ display: flex; gap: 12px; font-size: 7pt; color: #AEBBD0; margin-top: 3px; }}
.lf-rep .lg i {{ display: inline-block; width: 8px; height: 8px; border-radius: 2px; margin-right: 4px;
                 vertical-align: -1px; }}
.lf-rep .note {{ font-size: 6.8pt; color: #8FA0BA; margin-top: auto; padding-top: 5px; }}
.foot .s {{ text-transform: none; letter-spacing: 0; font-size: 7.2pt; max-width: 6.4in; }}
.foot span:last-child {{ white-space: nowrap; }}
.label {{ display: flex; align-items: center; gap: 12px; margin: 0.24in 0 12px; font-size: 8pt; letter-spacing: 2.6px;
          text-transform: uppercase; color: {GOLD}; font-weight: 700; }}
.label::after {{ content: ""; flex: 1; height: 1px; background: {LINE}; }}
.grid {{ display: grid; grid-template-columns: repeat(3, 1fr); column-gap: 22px; row-gap: 13px; }}
.tile .art {{ background: {IVORY}; border-radius: 16px; height: 0.84in; display: flex; align-items: center;
              justify-content: center; }}
.tile .art svg {{ height: 0.8in; width: auto; }}
.tile b {{ display: block; font-family: BSerif; font-weight: 600; font-size: 14.2pt; line-height: 1.2; color: {NAVY};
           margin-top: 8px; }}
.tile p {{ color: {GREY}; font-size: 10pt; margin-top: 4px; line-height: 1.4; }}
.tile.wide {{ grid-column: 1 / -1; display: grid; grid-template-columns: 2.2in 1fr; gap: 22px; align-items: center;
              background: {NAVY}; border-radius: 16px; padding: 10px 26px 10px 10px; }}
.tile.wide .art {{ height: 1.05in; background: {IVORY}; }}
.tile.wide .art svg {{ height: 0.98in; }}
.tile.wide b {{ color: #fff; margin-top: 0; font-size: 15.5pt; }}
.tile.wide p {{ color: #C9D3E2; font-size: 10.4pt; }}
.strip {{ margin-top: auto; display: flex; justify-content: space-between; align-items: center; gap: 16px;
          border-top: 1px solid {LINE}; padding-top: 13px; }}
.strip .ask {{ font-family: BSerif; font-size: 13.5pt; color: {NAVY}; font-weight: 500; }}
.contact {{ display: flex; gap: 22px; align-items: center; font-weight: 600; font-size: 10.4pt; color: {INK}; }}
.contact span {{ display: inline-flex; align-items: center; gap: 7px; white-space: nowrap; }}
.steps {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px; }}
.step .art {{ background: {IVORY}; border-radius: 16px; height: 1.6in; display: flex; align-items: center;
              justify-content: center; position: relative; }}
.step .art svg {{ height: 1.32in; max-width: 100%; width: auto; margin-top: 10px; }}
.step .n {{ position: absolute; top: 7px; left: 11px; font-family: BSerif; font-style: italic; font-size: 15pt; color: {GOLD}; }}
.step b {{ display: block; font-family: BSerif; font-weight: 600; font-size: 12.6pt; color: {NAVY}; margin-top: 11px; }}
.step p {{ color: {GREY}; font-size: 9.6pt; margin-top: 3px; }}
.inds {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }}
.ind {{ display: flex; align-items: center; gap: 10px; border: 1px solid {LINE}; border-radius: 12px; padding: 14px 12px;
        font-size: 9.8pt; font-weight: 600; color: {NAVY}; }}
.ind .i {{ width: 34px; height: 34px; border-radius: 50%; background: {GOLD_XL}; display: flex; align-items: center;
           justify-content: center; flex: none; }}
.promise {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; margin-bottom: 0.35in; }}
.promise div {{ display: flex; gap: 10px; align-items: flex-start; font-size: 10.6pt; color: {INK}; font-weight: 600;
                line-height: 1.35; }}
.promise svg {{ flex: none; margin-top: 1px; }}
.cta {{ margin-top: auto; margin-bottom: 4px; background: {NAVY}; border-radius: 18px; color: #fff; padding: 28px 30px;
        display: flex; justify-content: space-between; align-items: center; gap: 26px; }}
.cta h2 {{ font-family: BSerif; font-weight: 500; font-size: 25pt; line-height: 1.1; }}
.cta p {{ font-size: 10.6pt; color: #C9D3E2; margin-top: 8px; max-width: 3.7in; }}
.cta .contact {{ flex-direction: column; align-items: flex-start; gap: 10px; color: #fff; font-size: 11.6pt; }}
.foot {{ display: flex; justify-content: space-between; color: #8A92A0; font-size: 7.8pt; letter-spacing: 1px;
         margin-top: 14px; text-transform: uppercase; }}
"""


def contact_html(d: dict, light: bool = False) -> str:
    color = "#fff" if light else GOLD
    items = []
    if d.get("phone"):
        items.append(f'<span>{icon("phone", 17, color)}{esc(d["phone"])} <small style="font-weight:500;opacity:.8">'
                     f'call or WhatsApp</small></span>')
    if d.get("email"):
        items.append(f'<span>{icon("mail", 17, color)}{esc(d["email"])}</span>')
    if not items:
        items.append(f'<span>{icon("mail", 17, color)}{esc(d.get("contact_fallback"))}</span>')
    return f'<div class="contact">{"".join(items)}</div>'


def headline(text: str) -> str:
    """The last few words of the headline in gold italics ("... the customers <em>you already have.</em>")."""
    words = [f'<span style="white-space:nowrap">{w}</span>' if "-" in w else w for w in esc(text).split(" ")]
    cut = max(1, len(words) - 3)
    head, tail = " ".join(words[:cut]), " ".join(words[cut:])
    # two sentences ("Every call answered. Every follow-up kept."): one line each
    return head + ("<br>" if head.endswith(".") else " ") + "<em>" + tail + "</em>"


def top(d: dict) -> str:
    return f'<div class="top"><span class="mark">{esc(d["brand"]).upper()}</span><span class="tag">{esc(d["tagline"])}</span></div>'


def ads_band(d: dict) -> str:
    """The ad-campaign band at the top of page one (international edition: the owner, 30 Nov 2026)."""
    a = d.get("ads")
    if not a:
        return ""
    chips = []
    for c in a.get("channels", []):
        cls = "chip all" if c.get("all") else "chip"
        chips.append(f'<div class="{cls}"><span class="i">{icon(c["icon"], 16, "#fff", 1.9)}</span>'
                     f'<span>{esc(c["name"])}<small>{esc(c.get("note", ""))}</small></span></div>')
    return (f'<div class="ads"><div><div class="k">{icon("megaphone", 15, GOLD, 2)}{esc(a.get("label", ""))}</div>'
            f'<h2>{esc(a["title"])}</h2><p>{esc(a.get("text", ""))}</p></div>'
            f'<div class="chips">{"".join(chips)}</div></div>')


def page_one(d: dict) -> str:
    """The first page sells: a navy headline band, three figures with their sources, the services, and the two ways
    we help a practice grow. No contact details here (the owner, 29 Nov 2026): they are on page two."""
    tiles = "".join(f'<div class="tile"><div class="art">{ART[s["art"]]()}</div><b>{esc(s["title"])}</b>'
                    f'<p>{esc(s["text"])}</p></div>' for s in d["services"])
    figs = "".join(f'<div class="fig"><div class="v">{esc(f["value"])}'
                   + (f'<sup>{esc(f["src"])}</sup>' if f.get("src") else "")
                   + f'</div><div class="t">{esc(f["text"])}</div></div>' for f in d.get("figures", []))
    grow = "".join(f'<div class="gtile"><div class="art">{ART[g["art"]]()}</div><div><b>{esc(g["title"])}</b>'
                   f'<p>{esc(g["text"])}</p></div></div>' for g in d.get("grow", []))
    if d.get("ads") and d.get("grow"):         # with the ad band, the rest of "grow" is one slim line each
        grow_html = "".join(f'<div class="growline"><div class="art">{ART[g["art"]]()}</div><div><b>{esc(g["title"])}</b>'
                            f'<p>{esc(g["text"])}</p></div></div>' for g in d["grow"])
    else:
        grow_html = (f'<div class="label">{esc(d.get("grow_label", "Grow your practice"))}</div><div class="grow">{grow}</div>'
                     if grow else "")
    return f"""<section class="page{' with-ads' if d.get('ads') else ''}">{top(d)}
{ads_band(d)}
<div class="hero"><div class="eyebrow">{esc(d.get("eyebrow", ""))}</div>
<h1>{headline(d["headline"])}</h1>
<p class="sub">{esc(d["subline"])}</p></div>
{f'<div class="figs">{figs}</div>' if figs else ""}
<div class="label">What we do for you</div>
<div class="grid">{tiles}</div>
{grow_html}
<div class="foot" style="margin-top:auto;padding-top:12px"><span class="s">{esc(d.get("sources", ""))}</span><span>1 / 2</span></div>
</section>"""


def page_two(d: dict) -> str:
    steps = "".join(f'<div class="step"><div class="art"><span class="n">0{i}</span>{ART[s["art"]]()}</div>'
                    f'<b>{esc(s["title"])}</b><p>{esc(s["text"])}</p></div>' for i, s in enumerate(d["steps"], start=1))
    inds = "".join(f'<div class="ind"><span class="i">{icon(x["icon"], 19, NAVY, 1.6)}</span>{esc(x["label"])}</div>'
                   for x in d["industries"])
    promise = "".join(f'<div>{icon("check", 20, GOLD, 2.4)}<span>{esc(p)}</span></div>' for p in d["promises"])
    return f"""<section class="page">{top(d)}
<div class="label" style="margin-top:0.4in">How it works</div>
<div class="steps">{steps}</div>
<div class="label">Made for</div>
<div class="inds">{inds}</div>
<div class="label">Our promise</div>
<div class="promise">{promise}</div>
<div class="cta"><div><h2>{esc(d["cta_title"])}</h2><p>{esc(d["cta_text"])}</p></div>{contact_html(d, light=True)}</div>
<div class="foot"><span>{esc(d["brand"])} · {esc(d["tagline"])}</span><span>2 / 2</span></div>
</section>"""


def amount(text: str) -> str:
    """The price figure. A long one ("₹5,000", India) is set smaller, its currency sign smaller still, so it fits
    the box; a short one ("$100") stays as it was."""
    if len(text) > 4 and not text[0].isdigit():
        return f'<span class="cur">{esc(text[0])}</span>{esc(text[1:])}'
    return esc(text)


def dashboard_svg() -> str:
    """The monthly performance report as a picture: four KPI cards with trend lines and a weekly bar chart. Labels
    only, no figures (we promise no results)."""
    cards = ""
    for i, (label, pts) in enumerate((("Leads", "4,30 22,26 40,27 58,18 76,15 94,8"),
                                      ("Cost per lead", "4,8 22,12 40,10 58,18 76,20 94,26"),
                                      ("Booked patients", "4,30 22,27 40,22 58,20 76,12 94,9"),
                                      ("Return on ad spend", "4,28 22,25 40,20 58,21 76,14 94,10"))):
        x, y = 12 + (i % 2) * 150, 40 + (i // 2) * 62
        cards += (f'<rect x="{x}" y="{y}" width="140" height="54" rx="8" fill="#fff" stroke="{LINE}"/>'
                  f'<text x="{x + 10}" y="{y + 17}" font-family="BSans" font-size="9.5" font-weight="600" '
                  f'fill="{GREY}">{label}</text>'
                  f'<rect x="{x + 10}" y="{y + 26}" width="34" height="9" rx="2" fill="{NAVY}"/>'
                  f'<rect x="{x + 10}" y="{y + 39}" width="22" height="5" rx="2" fill="{GOLD_L}"/>'
                  f'<g transform="translate({x + 42} {y + 12})"><polyline points="{pts}" fill="none" '
                  f'stroke="{GOLD}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></g>')
    bars = "".join(f'<rect x="{24 + i * 24}" y="{250 - h}" width="14" height="{h}" rx="2" '
                   f'fill="{NAVY if i % 2 else SKY_D}"/>' for i, h in enumerate((22, 27, 25, 33, 37, 35, 43, 47, 45, 52, 56, 62)))
    return (f'<svg viewBox="0 0 312 270" xmlns="http://www.w3.org/2000/svg">'
            f'<rect x="1" y="1" width="310" height="268" rx="14" fill="{IVORY}" stroke="{LINE}"/>'
            f'<circle cx="18" cy="17" r="4" fill="{GOLD}"/><circle cx="31" cy="17" r="4" fill="{GOLD_L}"/>'
            f'<text x="46" y="21" font-family="BSans" font-size="10" font-weight="700" fill="{NAVY}" '
            f'letter-spacing="1.2">MONTHLY PERFORMANCE REPORT</text>{cards}'
            f'<text x="12" y="176" font-family="BSans" font-size="9.5" font-weight="600" fill="{GREY}">'
            f'Enquiries per week (calls, forms, WhatsApp)</text>{bars}'
            f'<line x1="14" y1="250.5" x2="300" y2="250.5" stroke="{LINE}"/></svg>')


def page_one_ads(d: dict) -> str:
    """Ads-first page one: performance ad campaigns built for leads - the offer and budget, the funnel, what every
    campaign includes, the monthly report, and the speed-to-lead fact our receptionist answers."""
    a = d["ads_page"]
    pr = a["price"]
    funnel = "".join(f'<div class="fs fs{i}"><div class="k">{esc(f["kpi"])}</div><b>{esc(f["title"])}</b>'
                     f'<p>{esc(f["text"])}</p></div>' for i, f in enumerate(a["funnel"], start=1))
    inc = "".join(f'<li>{icon("check", 16, GOLD, 2.6)}<span><b>{esc(x["title"])}</b> {esc(x["text"])}</span></li>'
                  for x in a["included"])
    stat = a["stat"]
    return f"""<section class="page ads1">{top(d)}
<div class="af-hero"><div><div class="eyebrow">{esc(a["eyebrow"])}</div>
<h1>{headline(a["headline"])}</h1><p class="sub">{esc(a["subline"])}</p>
<div class="chips-line">{esc(a["channels_line"])}</div></div>
<div class="price"><div class="from">{esc(pr["from"])}</div><div class="amt">{esc(pr["amount"])}<small>{esc(pr["per"])}</small></div>
<div class="note">{esc(pr["note"])}</div></div></div>
<div class="label">{esc(a["funnel_label"])}</div>
<div class="funnel">{funnel}</div>
<div class="two"><div><div class="label" style="margin-top:0">{esc(a["included_label"])}</div><ul class="inc">{inc}</ul></div>
<div><div class="label" style="margin-top:0">{esc(a["report_label"])}</div><div class="dash">{dashboard_svg()}</div></div></div>
<div class="stat"><div class="v">{esc(stat["value"])}<sup>1</sup></div><div class="t"><b>{esc(stat["title"])}</b> {esc(stat["text"])}</div></div>
<div class="foot" style="margin-top:auto;padding-top:10px"><span class="s">{esc(a["sources"])}</span><span>1 / 2</span></div>
</section>"""


def spark(down: bool) -> str:
    """A small trend line for a metric tile: falling for a cost (CPL), rising for a rate."""
    ys = [6, 9, 8, 13, 15, 20] if down else [20, 17, 18, 12, 10, 5]
    pts = " ".join(f"{i * 10},{y}" for i, y in enumerate(ys))
    return (f'<svg class="spark" width="52" height="24" viewBox="-2 0 54 24"><polyline points="{pts}" fill="none" '
            f'stroke="{GOLD}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<circle cx="50" cy="{ys[-1]}" r="2.6" fill="{GOLD}"/></svg>')


def funnel_svg(stages: list, rates: list, width: int = 691) -> str:
    """The funnel from ad to appointment: four segments narrowing left to right, the stage names inside, the
    conversion rate between two stages in a pill above the join."""
    hs = [84, 68, 54, 42, 32]
    cy, n = 66, len(stages)
    seg = width / n
    fills = [NAVY, NAVY2, "#2F5384", GOLD]
    out = []
    for i, st in enumerate(stages):
        x0, x1 = i * seg + (0 if i == 0 else 2), (i + 1) * seg - (0 if i == n - 1 else 2)
        h0, h1 = hs[i], hs[i + 1]
        out.append(f'<polygon points="{x0:.1f},{cy - h0 / 2} {x1:.1f},{cy - h1 / 2} {x1:.1f},{cy + h1 / 2} '
                   f'{x0:.1f},{cy + h0 / 2}" fill="{fills[i % 4]}"/>')
        mx = (x0 + x1) / 2
        out.append(f'<text x="{mx:.1f}" y="{cy - 1}" text-anchor="middle" font-family="BSerif" font-weight="600" '
                   f'font-size="15" fill="#fff">{esc(st["title"])}</text>')
        out.append(f'<text x="{mx:.1f}" y="{cy + 13}" text-anchor="middle" font-family="BSans" font-weight="600" '
                   f'font-size="8.6" letter-spacing="1.2" fill="{GOLD_XL}">{esc(st["kpi"]).upper()}</text>')
    for i, r in enumerate(rates, start=1):
        x = i * seg
        top = cy - hs[i] / 2
        w = 11 + 5.6 * len(r)
        out.append(f'<line x1="{x:.1f}" y1="{top - 2}" x2="{x:.1f}" y2="21" stroke="{GOLD}" stroke-width="1.2" '
                   f'stroke-dasharray="2 2"/>')
        out.append(f'<rect x="{x - w / 2:.1f}" y="3" width="{w:.1f}" height="18" rx="9" fill="{GOLD_XL}" '
                   f'stroke="{GOLD}" stroke-width="1"/>')
        out.append(f'<text x="{x:.1f}" y="15.6" text-anchor="middle" font-family="BSans" font-weight="700" '
                   f'font-size="8.8" fill="{NAVY}">{esc(r)}</text>')
    return f'<svg width="{width}" height="{cy + hs[0] / 2 + 2:.0f}" viewBox="0 0 {width} {cy + hs[0] / 2 + 2:.0f}">{"".join(out)}</svg>'


def report_svg(weeks: list, spend: int, width: int = 255, height: int = 64) -> str:
    """The sample report's chart: leads per week as bars (lower band), the cost per lead as a line above them
    (spend shared evenly over the weeks), each point labelled."""
    n = len(weeks)
    per = spend / n
    cpls = [per / w["leads"] for w in weeks]
    top_l, lo_c, hi_c = max(w["leads"] for w in weeks), min(cpls), max(cpls)
    base, bar_max, col = height - 11, 30, width / n
    out = [f'<line x1="0" y1="{base}" x2="{width}" y2="{base}" stroke="rgba(255,255,255,.25)" stroke-width="1"/>']
    pts = []
    for i, w in enumerate(weeks):
        cx = col * i + col / 2
        bh = bar_max * w["leads"] / top_l
        out.append(f'<rect x="{cx - 13:.1f}" y="{base - bh:.1f}" width="26" height="{bh:.1f}" rx="3" fill="#3C5F91"/>')
        out.append(f'<text x="{cx:.1f}" y="{base - bh + 10:.1f}" text-anchor="middle" font-family="BSans" font-size="8" '
                   f'font-weight="700" fill="#fff">{w["leads"]}</text>')
        out.append(f'<text x="{cx:.1f}" y="{height - 1}" text-anchor="middle" font-family="BSans" font-size="7" '
                   f'fill="#AEBBD0">{esc(w["w"])}</text>')
        y = 9 + 10 * (hi_c - cpls[i]) / ((hi_c - lo_c) or 1)        # the line lives in y 9..19, above the bars
        pts.append((cx, y))
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    out.append(f'<polyline points="{line}" fill="none" stroke="{GOLD}" stroke-width="2" stroke-linejoin="round"/>')
    for (x, y), c in zip(pts, cpls):
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.6" fill="{GOLD}"/>')
        out.append(f'<text x="{x + 5:.1f}" y="{y - 3:.1f}" font-family="BSans" font-size="7" font-weight="700" '
                   f'fill="{GOLD_L}">{esc(d_cur(c))}</text>')
    return f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}">{"".join(out)}</svg>'


def d_cur(v: float) -> str:
    return "\u20b9" + f"{round(v):,}"


def page_one_leads(d: dict) -> str:
    """Leads-first page one (India v5): performance ad campaigns built for leads, the price, the platforms, the
    numbers we manage, the funnel from ad to booked visit, the playbook and a sample monthly report."""
    a = d["leads_page"]
    pr = a["price"]
    pills = "".join(f'<div class="{"all" if c.get("all") else ""}"><span class="i">{icon(c["icon"], 12, "#fff", 2.1)}'
                    f'</span>{esc(c["name"])}</div>' for c in a["channels"])
    kpis = "".join(f'<div class="lf-kpi">{spark(k.get("down", False))}<div class="ab">{esc(k["abbr"])}</div>'
                   f'<span class="dir">{esc(k["dir"])}</span><b>{esc(k["name"])}</b><p>{esc(k["text"])}</p></div>'
                   for k in a["kpis"])
    steps = "".join(f'<div><b>{esc(s["title"])}:</b> {esc(s["text"])}</div>' for s in a["funnel"])
    play = "".join(f'<div><span class="i">{icon(p["icon"], 14, "#fff", 2)}</span><span><b>{esc(p["title"])}</b>'
                   f'<p>{esc(p["text"])}</p></span></div>' for p in a["playbook"])
    r = a["report"]
    leads = sum(w["leads"] for w in r["weeks"])
    vals = [(r["labels"][0], d_cur(r["spend"]), ""), (r["labels"][1], str(leads), ""),
            (r["labels"][2], d_cur(r["spend"] / leads), "g"), (r["labels"][3], str(r["booked"]), "")]
    k = "".join(f'<div><small>{esc(l)}</small><strong class="{c}">{esc(v)}</strong></div>' for l, v, c in vals)
    return f"""<section class="page ads1 lf">{top(d)}
<div class="af-hero"><div><div class="eyebrow">{esc(a["eyebrow"])}</div>
<h1>{headline(a["headline"])}</h1><p class="sub">{esc(a["subline"])}</p><p class="strap">{esc(a["strap"])}</p></div>
<div class="price"><div class="from">{esc(pr["from"])}</div><div class="amt{" long" if len(pr["amount"]) > 4 else ""}">{amount(pr["amount"])}<small>{esc(pr["per"])}</small></div>
<div class="note">{esc(pr["note"])}</div></div></div>
<div class="lf-pills">{pills}</div>
<div class="label">{esc(a["kpis_label"])}</div>
<div class="lf-kpis">{kpis}</div>
<div class="label">{esc(a["funnel_label"])}</div>
<div class="lf-funnel">{funnel_svg(a["funnel"], a["rates"])}<div class="lf-fsteps">{steps}</div></div>
<div class="label">{esc(a["play_label"])}</div>
<div class="lf-row"><div class="lf-play">{play}</div>
<div class="lf-rep"><div class="h"><span>{esc(r["kicker"])}</span><span>{esc(r["tag"])}</span></div>
<div class="t">{esc(r["title"])}</div><div class="k">{k}</div>{report_svg(r["weeks"], r["spend"])}
<div class="lg"><span><i style="background:#3C5F91"></i>{esc(r["bars"])}</span><span><i style="background:{GOLD}"></i>{esc(r["line"])}</span></div>
<div class="note">{esc(r["note"])}</div></div></div>
<div class="foot" style="margin-top:auto;padding-top:10px"><span class="s">{esc(a["sources"])}</span><span>1 / 2</span></div>
</section>"""


def page_two_auto(d: dict) -> str:
    """Ads-first page two: the automation that turns the people the ads bring into kept appointments, then the
    contact."""
    p2 = d["auto_page"]
    tiles = "".join(f'<div class="tile"><div class="art">{ART[s["art"]]()}</div><b>{esc(s["title"])}</b>'
                    f'<p>{esc(s["text"])}</p></div>' for s in p2["services"])
    steps = "".join(f'<div class="step"><div class="art"><span class="n">0{i}</span>{ART[s["art"]]()}</div>'
                    f'<b>{esc(s["title"])}</b><p>{esc(s["text"])}</p></div>' for i, s in enumerate(d["steps"], start=1))
    promise = "".join(f'<div>{icon("check", 20, GOLD, 2.4)}<span>{esc(x)}</span></div>' for x in d["promises"])
    inds = "".join(f'<div class="ind"><span class="i">{icon(x["icon"], 19, NAVY, 1.6)}</span>{esc(x["label"])}</div>'
                   for x in d["industries"])
    return f"""<section class="page with-ads">{top(d)}
<div class="af2-head"><div class="eyebrow" style="color:{GOLD}">{esc(p2["eyebrow"])}</div>
<h2>{headline(p2["headline"])}</h2><p>{esc(p2["subline"])}</p></div>
<div class="label">{esc(p2["services_label"])}</div>
<div class="grid">{tiles}</div>
{f'<div class="label">How it works</div><div class="steps short">{steps}</div>' if p2.get("show_steps") else ""}
{f'<div class="label">Made for</div><div class="inds">{inds}</div>' if p2.get("show_industries") else ""}
<div class="promise" style="margin:0.18in 0 0.1in">{promise}</div>
<div class="cta"><div><h2>{esc(d["cta_title"])}</h2><p>{esc(d["cta_text"])}</p></div>{contact_html(d, light=True)}</div>
<div class="foot"><span>{esc(d["brand"])} · {esc(d["tagline"])}</span><span>2 / 2</span></div>
</section>"""


def build_html(d: dict) -> str:
    title = f"{d['brand']} overview, edition {d.get('edition', '')}"
    layout = d.get("layout")
    if layout == "leads-first":
        pages = page_one_leads(d) + page_two_auto(d)
    elif layout == "ads-first":
        pages = page_one_ads(d) + page_two_auto(d)
    else:
        pages = page_one(d) + page_two(d)
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{esc(title)}</title>'
            f"<style>{fonts_css()}\n{CSS}</style></head><body>{pages}</body></html>")


NODE = """
const { chromium } = require('playwright');
(async () => {
  const [html, pdf, png] = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 816, height: 1056 }, deviceScaleFactor: 2 });
  await page.goto('file://' + html);
  await page.evaluate(() => document.fonts.ready);
  const over = await page.evaluate(() => [...document.querySelectorAll('section.page')]
    .map((s, i) => [i + 1, s.scrollHeight > s.clientHeight + 1]).filter(x => x[1]).map(x => x[0]));
  if (over.length) { console.error('content runs off page ' + over.join(', ')); process.exit(3); }
  await page.pdf({ path: pdf, width: '8.5in', height: '11in', printBackground: true });
  if (png) {
    const pages = await page.$$('section.page');
    for (let i = 0; i < pages.length; i++) await pages[i].screenshot({ path: png.replace('%d', String(i + 1)) });
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
"""


EDITIONS = {"in": ("brochure.json", "brochure.pdf"), "intl": ("brochure-intl.json", "brochure-intl.pdf")}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--edition", choices=sorted(EDITIONS), default="in")
    ap.add_argument("--all", action="store_true", help="build every edition")
    ap.add_argument("--out", default="")
    ap.add_argument("--png", action="store_true", help="also page images next to the PDF")
    ap.add_argument("--html", action="store_true", help="only write the HTML (no Chromium needed)")
    ap.add_argument("--phone", default="")
    ap.add_argument("--email", default="")
    a = ap.parse_args(argv)
    if a.all:
        rest = [x for x in (argv if argv is not None else sys.argv[1:]) if x != "--all"]
        return max(main(rest + ["--edition", e]) for e in sorted(EDITIONS))
    source, default_out = EDITIONS[a.edition]
    a.out = a.out or str(HERE / default_out)
    d = json.loads((HERE / source).read_text(encoding="utf-8"))
    d["phone"], d["email"] = a.phone.strip(), a.email.strip()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    page = build_html(d)
    if a.html:
        out.with_suffix(".html").write_text(page, encoding="utf-8")
        print(f"wrote {out.with_suffix('.html')}")
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "brochure.html"
        src.write_text(page, encoding="utf-8")
        js = Path(tmp) / "print.js"
        js.write_text(NODE, encoding="utf-8")
        png = str(out.with_name(out.stem + "-page%d.png")) if a.png else ""
        env = {**os.environ, "NODE_PATH": os.environ.get("NODE_PATH", "") or subprocess.run(
            ["npm", "root", "-g"], capture_output=True, text=True).stdout.strip()}
        r = subprocess.run(["node", str(js), str(src), str(out), png], env=env)
        if r.returncode != 0:
            print("Could not print the PDF (needs node with Playwright and Chromium; on the tablet use the PDF that "
                  "comes with the code)." if r.returncode != 3 else "The text is too long for the page: shorten it.")
            return 1
    print(f"wrote {out} (edition {d.get('edition')})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
