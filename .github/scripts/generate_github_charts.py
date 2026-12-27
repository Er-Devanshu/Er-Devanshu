"""Rebuild the animated profile images and the live parts of README.md.
 
Sources, read fresh on every run:
  - the devanshu-portfolio repo: role, results, projects, skills, communities,
    certifications, recognition
  - GitHub: contributions, languages
  - Medium: latest articles
 
README.md is hand-edited, except between <!-- live:NAME --> and <!-- /live -->.
"""
 
import base64
import io
import json
import math
import os
import random
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html import escape, unescape
from pathlib import Path
 
try:
    from fontTools import subset
except ImportError:  # Images still work, they are just larger.
    subset = None
 
USERNAME = "Er-Devanshu"
TOKEN = os.environ["GITHUB_TOKEN"]
SITE = "https://www.devanshutayal.com/"
PORTFOLIO = f"https://raw.githubusercontent.com/{USERNAME}/devanshu-portfolio/main/"
PROJECTS_PAGE = f"{SITE}projects"
DATAPILOT = f"https://github.com/{USERNAME}/datapilot-ai-analyst"
MEDIUM_FEED = "https://medium.com/feed/@Er.Devanshu"
FONT_CDN = "https://cdn.jsdelivr.net/npm/@fontsource/"
# Later versions dropped the Microsoft and Power BI logos.
ICON_CDN = "https://cdn.jsdelivr.net/npm/simple-icons@11.0.0/icons/"
 
ASSETS = Path("assets")
ARTICLES = ASSETS / "articles.json"  # the last list Medium gave
README = Path("README.md")
 
# Notebook file sizes include saved outputs, which would swamp the real code.
HIDDEN_LANGUAGES = {"Jupyter Notebook"}
ISSUER_LOGOS = {
    "Microsoft": "microsoft", "Salesforce": "salesforce", "Amazon Web Services": "amazonaws",
}
# A word in the group's name or link -> its logo.
COMMUNITY_LOGOS = {
    "tableau": "tableau", "databricks": "databricks", "aws": "amazonaws", "ibm": "ibm", "fabric": "microsoft",
}
ACRONYMS = {"ai", "aws", "bi", "etl", "llm", "ml", "nlp", "ocr", "rag", "sql"}
 
IST = timezone(timedelta(hours=5, minutes=30))
TODAY = datetime.now(IST).date()
CAREER_START = date(2018, 2, 9)  # years of experience count from here
 
NIGHT = "#0b0f2b"
PANEL = "#171d52"
LINE = "#333d86"
ICE = "#f0f2ff"
MUTED = "#b4bdec"
SUN = "#ffc83d"
CORAL = "#ff7a66"
MINT = "#45e0b4"
VIOLET = "#5a48d8"
# Checked for colour blindness against PANEL.
LANGUAGE_COLOURS = ("#c98a00", "#17a37f", "#ea5a47", "#7f70f5")
 
FONT_FILES = {
    "display": (
        "big-shoulders-display@5.3.1/files/big-shoulders-display-latin-800-normal.woff2",
        "Impact,sans-serif",
    ),
    "sans": ("inter@5.3.2/files/inter-latin-600-normal.woff2", "Arial,sans-serif"),
}
 
# Advance widths of Big Shoulders Display for the characters " " to "~", per 1000.
DISPLAY_WIDTHS = [
    217, 238, 370, 692, 441, 636, 582, 190, 277, 277, 254, 512, 240, 414, 238, 389,
    474, 256, 457, 470, 480, 480, 466, 446, 466, 466, 238, 240, 526, 492, 526, 441,
    666, 443, 441, 455, 461, 382, 378, 457, 455, 216, 422, 458, 374, 690, 508, 462,
    436, 462, 444, 441, 384, 453, 456, 732, 436, 430, 388, 329, 389, 329, 412, 656,
    256, 444, 464, 429, 464, 430, 311, 467, 470, 218, 219, 422, 218, 718, 470, 448,
    464, 464, 325, 408, 322, 466, 410, 706, 388, 416, 370, 364, 216, 361, 516,
]
 
# The world as dots, 4 degrees apart: latitude -> (dots around, land as hex bits).
# The first dot of each row is at 180 degrees west.
LAND = {
    80: (16, "0b40"),
    76: (22, "0cc140"),
    72: (28, "05b80f4"),
    68: (34, "bfcc1b7fc"),
    64: (39, "1fcb07fffe"),
    60: (45, "37e4009fffd0"),
    56: (50, "01f9801ffff90"),
    52: (55, "00ffe037ffffc0"),
    48: (60, "003ff403fffffc0"),
    44: (65, "001ff8004cffff800"),
    40: (69, "001ff80063f7fff000"),
    36: (73, "000ffc00060ffff8400"),
    32: (76, "0003f80007d3ffff000"),
    28: (79, "0000e00007ffffffe000"),
    24: (82, "0000600003fffe7ff0000"),
    20: (85, "0000300001fff78e700000"),
    16: (87, "00000e0000fffb830c0000"),
    12: (88, "0000010000fffe01020000"),
    8: (89, "0000003c003fff800410000"),
    4: (90, "0000003f8000ff800020000"),
    0: (90, "0000007f8000ff000274000"),
    -4: (90, "0000007ff000fe000111c00"),
    -8: (89, "0000007ff000fe000081c00"),
    -12: (88, "0000003fe000fc00000000"),
    -16: (87, "0000003fe001fd00003a00"),
    -20: (85, "0000003fc003e60001fc00"),
    -24: (82, "0000007e0007d0001ff00"),
    -28: (79, "000000f8001e00007fc0"),
    -32: (76, "000001f000380001de0"),
    -36: (73, "0000038000000000600"),
    -40: (69, "000006000000000000"),
    -44: (65, "00000800000000010"),
    -48: (60, "000030000000000"),
    -52: (55, "00004000000000"),
}
# Where the pin on the globe goes: latitude, longitude.
HOME = (23.0, 72.6)
 
LINK_LABELS = {
    "portfolio": "Portfolio", "linkedin": "LinkedIn", "medium": "Medium", "tableau": "Tableau", "email": "Email",
}
# The other links have a logo in simple-icons.
LINK_ICONS = {
    "portfolio": "M12 0a12 12 0 1 0 0 24 12 12 0 0 0 0-24zm7.9 7h-3.4a16 16 0 0 0-1.6-4.1A10 10 0 0 1 19.900 7zM12 "
        "2.200c.9 1.300 1.700 2.900 2.200 4.800H9.800C10.300 5.100 11.100 3.500 12 2.200zM2.500 14a9.600 "
        "9.600 0 0 1 0-4h4a20 20 0 0 0 0 4zm1.600 3h3.400c.4 1.500.9 2.900 1.600 4.100A10 10 0 0 1 4.100 "
        "17zm3.400-10H4.100a10 10 0 0 1 5-4.100A16 16 0 0 0 7.500 7zM12 "
        "21.800c-.9-1.300-1.700-2.900-2.200-4.800h4.400c-.5 1.900-1.300 3.500-2.200 4.800zM14.700 "
        "14H9.300a17 17 0 0 1 0-4h5.400a17 17 0 0 1 0 4zm.2 7.100c.7-1.200 1.200-2.600 "
        "1.600-4.100h3.400a10 10 0 0 1-5 4.100zM17.500 14a20 20 0 0 0 0-4h4a9.600 9.600 0 0 1 0 4z",
    "email": "M2 4h20a2 2 0 0 1 1.400.6L12 13 .6 4.600A2 2 0 0 1 2 4zM0 7v11a2 2 0 0 0 2 2h20a2 2 0 0 0 2-2V7L12 "
        "15.700z",
}
 
# Skills in the portfolio that have a logo: name there -> (label here, logo).
TECHNOLOGIES = {
    "Microsoft Fabric": ("Microsoft Fabric", "microsoft"),
    "Python": ("Python", "python"),
    "Databricks": ("Databricks", "databricks"),
    "Power BI": ("Power BI", "powerbi"),
    "Tableau": ("Tableau", "tableau"),
    "OpenAI API": ("OpenAI", "openai"),
    "PyTorch": ("PyTorch", "pytorch"),
    "Azure ML": ("Azure ML", "microsoftazure"),
    "TensorFlow / Keras": ("TensorFlow", "tensorflow"),
    "Scikit-learn": ("Scikit-learn", "scikitlearn"),
    "FastAPI": ("FastAPI", "fastapi"),
    "Power Automate": ("Power Automate", "powerautomate"),
}
 
QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date weekday contributionCount } }
      }
    }
    repositories(
      first: 100
      ownerAffiliations: OWNER
      privacy: PUBLIC
      isFork: false
    ) {
      nodes {
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
  }
}
"""
 
 
# ---------------------------------------------------------------- fetching
 
def fetch(url, data=None, headers=None):
    request = urllib.request.Request(
        url, data=data, headers={"User-Agent": "profile-readme", **(headers or {})}
    )
    for wait in (2, 6, None):
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                return response.read()
        except OSError as error:
            # A busy server or a dropped connection gets two more tries. A refusal, such as 403, does not.
            if wait is None or getattr(error, "code", 500) < 500:
                raise
            time.sleep(wait)
 
 
def fetch_github():
    body = json.dumps({"query": QUERY, "variables": {"login": USERNAME}}).encode()
    result = json.loads(fetch(
        "https://api.github.com/graphql", body,
        {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"},
    ))
    if result.get("errors"):
        raise RuntimeError(f"GitHub GraphQL error: {result['errors']}")
    return result["data"]["user"]
 
 
def fetch_content(name):
    return json.loads(fetch(f"{PORTFOLIO}src/content/{name}.json"))
 
 
def fetch_articles(limit=3):
    articles = []
    for item in ET.fromstring(fetch(MEDIUM_FEED)).iter("item"):
        title = item.findtext("title").strip()
        if not title:
            continue
        articles.append((
            title,
            item.findtext("link").split("?")[0],
            parsedate_to_datetime(item.findtext("pubDate")).date(),
            [category.text for category in item.iter("category") if category.text],
        ))
    if not articles:
        raise ValueError("the feed is empty")
    return sorted(articles, key=lambda article: article[2], reverse=True)[:limit]
 
 
def icon_path(name):
    path = ASSETS / "icons" / f"{name}.svg"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(fetch(f"{ICON_CDN}{name}.svg"))
    return re.search(r'<path d="([^"]+)"', path.read_text(encoding="utf-8"))[1]
 
 
def font_data(name, characters):
    path = ASSETS / "fonts" / f"{name}.woff2"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(fetch(FONT_CDN + FONT_FILES[name][0]))
    data = path.read_bytes()
    if subset:
        options = subset.Options(flavor="woff2")
        font = subset.load_font(io.BytesIO(data), options)
        font.recalcTimestamp = False
        subsetter = subset.Subsetter(options)
        subsetter.populate(text=characters)
        subsetter.subset(font)
        output = io.BytesIO()
        subset.save_font(font, output, options)
        data = output.getvalue()
    return base64.b64encode(data).decode()
 
 
# ---------------------------------------------------------------- drawing
 
def text(x, y, content, size, fill, font="sans", anchor="start", extra=""):
    return (
        f'<text class="{font}" x="{x:.1f}" y="{y:.1f}" font-size="{size}" '
        f'fill="{fill}" text-anchor="{anchor}" {extra}>{escape(content)}</text>'
    )
 
 
def display_width(content, size):
    return size * sum(
        DISPLAY_WIDTHS[ord(c) - 32] if 32 <= ord(c) < 127
        else 450 if ord(c) < 0x2e80 else 1000  # Chinese, Japanese, emoji
        for c in content
    ) / 1000
 
 
def wrap(content, fits):
    lines = [""]
    for word in content.split():
        # A word that is too long for any line is broken up.
        while len(word) > 1 and not fits(word):
            end = next(n for n in range(len(word) - 1, 0, -1) if n == 1 or fits(word[:n]))
            lines.append(word[:end])
            word = word[end:]
        candidate = f"{lines[-1]} {word}".strip()
        if lines[-1] and not fits(candidate):
            lines.append(word)
        else:
            lines[-1] = candidate
    return [line for line in lines if line]
 
 
def balance(content, room, measure):
    """Wrap into lines of similar length, so no word is left alone at the end."""
    lines = wrap(content, lambda line: measure(line) <= room)
    for width in range(int(room), 0, -8):
        closer = wrap(content, lambda line, width=width: measure(line) <= width)
        if len(closer) != len(lines) or " ".join(closer) != " ".join(lines):
            break
        lines = closer
    return lines
 
 
def rect(x, y, w, h, fill, radius=0, extra=""):
    return (
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
        f'rx="{radius}" fill="{fill}" {extra}/>'
    )
 
 
def path(d, stroke, width=2, extra=""):
    return (
        f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{width}" '
        f'stroke-linecap="round" stroke-linejoin="round" {extra}/>'
    )
 
 
def traveller(d, fill, seconds, delay=0.0, radius=4):
    """A dot that keeps moving along a path."""
    return (
        f'<circle class="traveller" r="{radius}" fill="{fill}">'
        f'<animateMotion dur="{seconds}s" begin="{-delay:.2f}s" '
        f'repeatCount="indefinite" path="{d}"/></circle>'
    )
 
 
# ---------------------------------------------------------------- the poster
 
# The page is one tall picture, cut into panels. Panels are drawn first, and get
# their part of the sky once the height of every row is known.
PAGE_WIDTH_PX = 846
PANELS = {}
# Kind of panel -> empty sky above and below it, and its scale.
FRAMES = {
    "hero": (0, 10, 1), "btn": (10, 10, 1), "skills": (9, 9, 1), "title": (30, 0, 1), "results": (15, 16, 1),
    "project": (13, 13, .955), "community": (4, 0, 1), "certifications": (58, 0, 1), "recognition": (7, 7, 1),
    "article": (12, 12, .955), "year": (0, 0, PAGE_WIDTH_PX / 840), "month": (8, 0, 1),
    "contact": (7, 0, PAGE_WIDTH_PX / 840),
}
# Panel -> colour of the sky at its top edge.
SKY = {
    "hero": "#080b22", "skills": "#0e1238", "title-results": "#181a58", "title-projects": "#252072",
    "title-communities": "#3a2585", "title-certifications": "#562d8d", "title-articles": "#7a3486",
    "year": "#93387f", "month-1": "#ff9a5a", "contact": "#ffb552",
}
MIDDAY = "#ffd97e"
 
 
STAR_CSS = "@keyframes star{50%{opacity:.08}}.star{animation:star 4s ease-in-out infinite}"
 
 
def save(name, width, height, label, body, css=""):
    """Keep a drawing until compose() puts it on the poster."""
    PANELS[name] = (width, height, label, body, css)
 
 
def frame(image):
    return FRAMES[image.split("-")[0]]
 
 
def compose(rows):
    """Write every panel with its own slice of one sky, from night to sunrise."""
    tops, heights, end = {}, {}, 0
    for row in rows:
        above, below, scale = frame(row[0])
        height = math.ceil(max(PANELS[image][1] for image in row) * scale + above + below)
        for image in row:
            tops[image], heights[image] = end, height
        end += height
    colours = sorted((tops[image], colour) for image, colour in SKY.items() if image in tops)
    # Behind the chart the sky turns pink long before the horizon.
    colours += [(tops["year"] + 330, "#d9506c"), (end, MIDDAY)]
    stops = "".join(f'<stop offset="{y / end:.4f}" stop-color="{colour}"/>' for y, colour in sorted(colours))
    dawn = tops["title-certifications"] + 1000
 
    for row in rows:
        full = PAGE_WIDTH_PX / len(row)
        for image in row:
            top, height = tops[image], heights[image]
            backdrop = (
                f'<linearGradient id="poster" gradientUnits="userSpaceOnUse" x1="0" x2="0" y1="{-top}" '
                f'y2="{end - top}">'
                f"{stops}</linearGradient>" + rect(-6, -6, full + 12, height + 12, "url(#poster)")
                + stars(full, height, int(full * height / 3600 * max(0, 1 - top / dawn)), image)
            )
            if image.startswith("title-") and top > tops["title-projects"]:
                backdrop += clouds(full, height, image)
            write_panel(image, full, height, backdrop)
 
 
def write_panel(image, full, height, backdrop):
    width, _, label, body, css = PANELS[image]
    above, _, scale = frame(image)
    characters = "".join(sorted(set(unescape(re.sub(r"<[^>]+>", "", body)))))
    faces = "".join(
        f"@font-face{{font-family:profile-{font};"
        f"src:url(data:font/woff2;base64,{font_data(font, characters)})}}"
        f".{font}{{font-family:profile-{font},{fallback}}}"
        for font, (_, fallback) in FONT_FILES.items()
        if f'class="{font}"' in body
    )
    # "none" stretches the picture by less than a pixel, so that panels meet without a line.
    (ASSETS / f"{image}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{full:g}" height="{height}" '
        f'viewBox="0 0 {full:g} {height}" preserveAspectRatio="none" role="img" aria-label="{escape(label)}">'
        f"<style>{faces}{css}{STAR_CSS}"
        "@media(prefers-reduced-motion:reduce){*{animation:none!important}"
        ".traveller{display:none}}</style>"
        f'{backdrop}<g transform="translate({(full - width * scale) / 2:.2f} {above}) scale({scale:.5g})">{body}</g>'
        '</svg>',
        encoding="utf-8",
    )
 
 
def stars(width, height, count, seed):
    """A quiet sky. A few of the stars twinkle."""
    dice, body = random.Random(seed), []
    for index in range(count):
        twinkle = f'class="star" style="animation-delay:{-dice.uniform(0, 4):.1f}s"' if index % 4 == 0 else ""
        body.append(
            f'<circle cx="{dice.uniform(0, width):.0f}" cy="{dice.uniform(0, height):.0f}" '
            f'r="{dice.uniform(.7, 2.1):.1f}" fill="{ICE}" opacity="{dice.uniform(.2, .8):.2f}" {twinkle}/>'
        )
    return "".join(body)
 
 
def clouds(width, height, seed):
    dice = random.Random(seed)
    return "".join(
        f'<g transform="translate({dice.uniform(0, width):.0f} {dice.uniform(.45, .7) * height:.0f}) '
        f'scale({dice.uniform(.8, 1.2):.2f})" fill="#fff" opacity=".07">'
        '<circle cx="-60" r="26"/><circle cx="-18" cy="-18" r="40"/><circle cx="36" cy="-6" r="32"/>'
        '<rect x="-86" y="-2" width="160" height="28" rx="14"/></g>'
        for _ in range(2)
    )
 
 
def globe(cx, cy, radius, logos, place):
    """A turning globe. Every dot of land rides its own circle of latitude."""
    # The pin sits left of the middle at first, and crosses it as the name appears.
    seconds, tilt, start, still = 44, -14, .14, .28
    css, dots = "", []
    # Dots stay just inside the edge, so none of them pokes out of the shading.
    land_radius = radius - 4
 
    def ride(latitude, longitude):
        # Where the dot is, as a share of one full turn from the left edge.
        turn = (longitude - HOME[1]) / 360
        rest = (turn + still) % 1
        x = land_radius * math.cos(math.radians(latitude)) * math.sin(math.radians(rest * 360 - 90))
        # Without motion, the far side of the globe waits outside the picture.
        return (
            f'class="lat{latitude:.0f}" style="animation-delay:{-((turn + start) % 1) * seconds:.2f}s;'
            f'transform:translateX({x if rest < .5 else 2000:.0f}px)"'
        ).replace("lat-", "south")
 
    for latitude in (*LAND, HOME[0]):
        reach = land_radius * math.cos(math.radians(latitude))
        name = f"lat{latitude:.0f}".replace("lat-", "south")
        css += (
            f"@keyframes {name}{{0%{{transform:translateX({-reach:.1f}px);"
            "animation-timing-function:cubic-bezier(.36,0,.68,.5)}"
            "25%{transform:translateX(0);animation-timing-function:cubic-bezier(.32,.5,.64,1)}"
            f"50%{{transform:translateX({reach:.1f}px);animation-timing-function:step-start}}"
            f"100%{{transform:translateX(2000px)}}}}.{name}{{animation:{name} {seconds}s infinite}}"
        )
    for latitude, (count, bits) in LAND.items():
        y = -land_radius * math.sin(math.radians(latitude))
        land = bin(int("1" + bits, 16))[3:]
        for index in range(count):
            if land[index] == "1":
                dots.append(f'<circle {ride(latitude, index * 360 / count - 180)} cy="{y:.0f}" r="3.4"/>')
 
    # The pin fades out before its label can reach the name or leave the globe.
    y = -land_radius * math.sin(math.radians(HOME[0]))
    pin = (
        f'<g {ride(*HOME)}><g class="town" transform="translate(0 {y:.0f}) rotate({-tilt})">'
        f'<circle class="ping" r="9" fill="none" stroke="{SUN}" stroke-width="3"/><circle r="9" fill="{SUN}"/>'
        f'<text class="sans" y="-20" font-size="19" fill="{ICE}" text-anchor="middle" stroke="{NIGHT}" '
        f'stroke-width="6" paint-order="stroke" stroke-linejoin="round">{escape(place)}</text></g></g>'
    )
    css += (
        "@keyframes town{0%,12%,39%,100%{opacity:0}15%,36%{opacity:1}}"
        f".town{{animation:town {seconds}s {-start * seconds:.2f}s linear infinite}}"
        "@keyframes ping{to{transform:scale(4);opacity:0}}.ping{animation:ping 1.8s ease-out infinite}"
    )
 
    # Logos circle the globe. One copy passes behind it, and one in front.
    rx, ry = radius * 1.15, radius * .34
    orbit = f"M{-rx:.0f} 0A{rx:.0f} {ry:.0f} 0 1 0 {rx:.0f} 0A{rx:.0f} {ry:.0f} 0 1 0 {-rx:.0f} 0"
    badges, moons, parked = "", "", ""
    for index, logo in enumerate(logos):
        badges += (
            f'<g id="logo{index}" transform="rotate({-tilt})"><circle r="23" fill="{ICE}"/>'
            f'<path transform="translate(-13 -13) scale(1.08)" fill="{NIGHT}" d="{icon_path(logo)}"/></g>'
        )
        moons += (
            f'<g class="traveller"><use href="#logo{index}"/><animateMotion dur="26s" '
            f'begin="{-index * 26 / len(logos):.2f}s" repeatCount="indefinite" path="{orbit}"/></g>'
        )
        angle = math.pi * (index + .5) / len(logos)
        parked += (
            f'<use href="#logo{index}" transform="translate({-rx * math.cos(angle):.0f} {ry * math.sin(angle):.0f})"/>'
        )
    css += ".parked{display:none}@media(prefers-reduced-motion:reduce){.parked{display:inline}}"
    ring = path(orbit, MUTED, 1.5, 'opacity=".5"')
    body = (
        f'<defs>{badges}</defs>'
        f'<radialGradient id="glow"><stop offset=".55" stop-color="{VIOLET}" stop-opacity=".85"/>'
        f'<stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/></radialGradient>'
        f'<radialGradient id="sea" cx=".36" cy=".3" r=".8"><stop stop-color="#3f4fd0"/>'
        f'<stop offset="1" stop-color="{PANEL}"/></radialGradient>'
        f'<radialGradient id="shade"><stop offset=".55" stop-color="#2a3696" stop-opacity="0"/>'
        f'<stop offset="1" stop-color="#2a3696" stop-opacity=".9"/></radialGradient>'
        f'<clipPath id="front"><rect x="-400" y="0" width="800" height="300"/></clipPath>'
        f'<g transform="translate({cx} {cy}) rotate({tilt})"><circle r="{radius * 1.45:.0f}" fill="url(#glow)"/>'
        f'<g class="hello">{ring}{moons}</g><circle r="{radius}" fill="url(#sea)"/>'
        f'<g fill="{MINT}">{"".join(dots)}</g><circle r="{radius + 1}" fill="url(#shade)"/>{pin}'
        f'<g class="hello"><g clip-path="url(#front)">{ring}{moons}</g><g class="parked">{parked}</g></g></g>'
    )
    return body, css
 
 
SHOOTING = (
    '<linearGradient id="tail"><stop stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff"/>'
    '</linearGradient>'
    + "".join(
        f'<g transform="translate({x} {y}) rotate(24)"><rect class="shoot" style="animation-delay:{delay}s" '
        f'x="-150" width="150" height="3" rx="1.5" fill="url(#tail)"/></g>'
        for x, y, delay in ((40, 20, 5), (300, -10, 9.5), (120, 300, 13))
    )
)
SHOOTING_CSS = (
    "@keyframes shoot{0%{transform:none;opacity:0}2%{opacity:1}9%,100%{transform:translateX(560px);opacity:0}}"
    ".shoot{opacity:0;animation:shoot 12s ease-in infinite}"
)
 
 
def draw_hero(first, last, role, lines, facts, logos, place):
    """A question breaks up into loose data points, and they become the name."""
    name, first, last = f"{first} {last}", first.upper(), last.upper()
    planet, planet_css = globe(634, 226, 164, logos, place)
    body = [
        SHOOTING, planet,
        '<pattern id="points" width="5" height="5" patternUnits="userSpaceOnUse">'
        f'<circle cx="2.5" cy="2.5" r="1.7" fill="{ICE}"/></pattern>',
    ]
 
    # The page opens with a question, and the answer is the name.
    for kind in ("question", "crumble"):
        body.append(f'<g class="{kind}">' + "".join(
            text(
                42, 126 + row * 84, line, 74,
                "url(#points)" if kind == "crumble" else SUN if row == 2 else ICE, "display",
            )
            for row, line in enumerate(("Who turns", "messy data", "into answers?"))
        ) + "</g>")
 
    body.append(f'<g class="hello">{text(46, 66, "Hi, I\'m", 38, ICE, "display")}</g>')
 
    # A fixed seed keeps the file identical between runs.
    dice = random.Random(8)
    name_width = max(display_width(first, 118), display_width(last, 118))
    for _ in range(190):
        x, y = dice.uniform(48, 40 + name_width), dice.uniform(88, 276)
        dx, dy = dice.uniform(-260, 420), dice.uniform(-230, 210)
        body.append(
            f'<circle class="point" cx="{x:.0f}" cy="{y:.0f}" r="{dice.uniform(1.8, 5):.1f}" '
            f'fill="{dice.choice((ICE, ICE, SUN, MINT))}" '
            f'style="--x:{dx:.0f}px;--y:{dy:.0f}px;animation-delay:{dice.uniform(1.4, 1.65):.2f}s"/>'
        )
 
    for word, y, fill in ((first, 176, ICE), (last, 284, SUN)):
        body.append(f'<g class="dotted">{text(42, y, word, 118, "url(#points)", "display")}</g>')
        body.append(f'<g class="solid">{text(42, y, word, 118, fill, "display")}</g>')
 
    share = 100 / len(lines)
    for index, line in enumerate(lines):
        body.append(
            f'<g class="line{" first" if index == 0 else ""}" style="animation-delay:{3.4 + index * 3:.1f}s">'
            + text(46, 381, line, 23, MUTED) + "</g>"
        )
    body.append(f'<g class="hello">{text(46, 347, role, 26, ICE)}</g>')
 
    # Live facts along the bottom.
    body.append(path("M42 448H798", LINE, 2))
    x = 42
    widths = [display_width(value, 50) + 11 + len(label) * 11.3 for value, label in facts]
    gap = (756 - sum(widths)) / (len(facts) - 1)
    for index, (value, label) in enumerate(facts):
        width = display_width(value, 50)
        body.append(
            f'<g class="fact" style="animation-delay:{.4 + index * .15:.2f}s">'
            + text(x, 507, value, 50, SUN, "display")
            + text(x + width + 11, 505, label, 21, ICE) + "</g>"
        )
        x += widths[index] + gap
 
    css = (
        "@keyframes question{0%{opacity:1;transform:translateY(20px)}14%,88%{opacity:1;transform:none}"
        "100%{opacity:0;transform:none}}.question{opacity:0;animation:question 1.6s both}"
        "@keyframes crumble{0%{opacity:0}25%,45%{opacity:1}100%{opacity:0;transform:scale(1.06)}}"
        ".crumble{opacity:0;animation:crumble .8s 1.3s both}"
        "@keyframes hello{from{opacity:0}}.hello{animation:hello .6s 2.3s both}"
        "@keyframes fly{0%{transform:none;opacity:0;animation-timing-function:cubic-bezier(.1,.7,.4,1)}10%{opacity:1}"
        "45%{transform:translate(var(--x),var(--y));animation-timing-function:cubic-bezier(.6,0,.2,1)}"
        "85%{transform:none;opacity:1}100%{transform:none;opacity:0}}"
        ".point{opacity:0;animation:fly 1.5s both}"
        "@keyframes dotted{0%,52%{opacity:0}66%,80%{opacity:1}100%{opacity:0}}"
        ".dotted{opacity:0;animation:dotted 2s 1.3s both}"
        "@keyframes solid{from{opacity:0}}.solid{animation:solid .4s 2.6s both}"
        "@keyframes fact{from{opacity:0;transform:translateY(40px)}}"
        ".fact{animation:fact .7s cubic-bezier(.2,.8,.2,1) both}"
        f"@keyframes swap{{0%{{opacity:0;transform:none}}"
        f"{share * .12:.1f}%,{share * .88:.1f}%{{opacity:1;transform:none}}"
        f"{share:.1f}%,100%{{opacity:0;transform:none}}}}"
        f".line{{opacity:0;animation:swap {len(lines) * 3}s infinite both}}"
        "@media(prefers-reduced-motion:reduce){.first{opacity:1}}"
        + planet_css + SHOOTING_CSS
    )
    label = f"Hi, I'm {name}, {role}. " + ". ".join([f"{value} {what}" for value, what in facts] + lines)
    save("hero", 840, 530, label, "".join(body), css)
 
 
def draw_title(name, line, note):
    size = min(82, 82 * 768 / display_width(line, 82))
    save(
        f"title-{name}", 840, 176, f"{line} {note}",
        text(36, 98, line, round(size, 1), ICE, "display") + text(38, 142, note, 25, "#d9d3ff"),
    )
 
 
def draw_links(names):
    fills = {"portfolio": SUN, "email": MINT}
    for index, name in enumerate(names):
        icon = LINK_ICONS.get(name) or icon_path(name)
        save(
            f"btn-{name}", 168, 120, LINK_LABELS[name],
            f'<g class="bob"><circle cx="84" cy="44" r="31" fill="{fills.get(name, ICE)}"/>'
            f'<path transform="translate(67.2 27.2) scale(1.4)" fill="{NIGHT}" d="{icon}"/></g>'
            + text(84, 106, LINK_LABELS[name], 22, ICE, anchor="middle"),
            "@keyframes bob{50%{transform:translateY(-5px)}}"
            f".bob{{animation:bob 3.4s {-index * .6:.1f}s ease-in-out infinite}}",
        )
 
 
def draw_skills(names):
    """A row of logo tiles and a row of other skills, moving in opposite directions."""
    technologies = [TECHNOLOGIES[name] for name in TECHNOLOGIES if name in names]
    others = [name for name in names if name not in TECHNOLOGIES]
    schemes = ((SUN, NIGHT), (VIOLET, ICE), (MINT, NIGHT), (CORAL, NIGHT))
    body, css = [""], ""
 
    tiles = []
    for index, (label, icon) in enumerate(technologies):
        fill, ink = schemes[index % 4]
        tiles.append(
            f'<g transform="translate({index * 200} 0)">{rect(0, 0, 184, 176, fill, 20)}'
            f'<g class="logo" style="animation-delay:{-index * .7:.1f}s">'
            f'<path transform="translate(53 26) scale(3.25)" fill="{ink}" d="{icon_path(icon)}"/></g>'
            + text(92, 150, label, 21.5, ink, anchor="middle") + "</g>"
        )
    pills, x = [], 0.0
    for index, label in enumerate(others):
        width = display_width(label, 32) + 44
        pills.append(
            rect(x, 1, width, 60, PANEL, 30, f'stroke="{LINE}" stroke-width="2"')
            + text(x + 22, 42, label, 32, ICE, "display")
        )
        x += width + 14
 
    # Two copies of each row make the loop seamless.
    for row, (strip, length, y) in enumerate((("".join(tiles), 200 * len(tiles), 26), ("".join(pills), x, 226))):
        start, end = (-length, 0) if row else (0, -length)
        css += (
            f"@keyframes row{row}{{from{{transform:translateX({start:.1f}px)}}"
            f"to{{transform:translateX({end:.1f}px)}}}}"
            f".row{row}{{animation:row{row} {length / 46:.0f}s linear infinite}}"
        )
        copies = "".join(f'<g transform="translate({length * copy:.1f} 0)">{strip}</g>' for copy in range(2))
        body.append(f'<g transform="translate(0 {y})"><g class="row{row}">{copies}</g></g>')
    # Both ends fade into the sky.
    body = [
        '<linearGradient id="fade"><stop stop-color="#000"/><stop offset=".12" stop-color="#fff"/>'
        '<stop offset=".88" stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient>'
        '<mask id="ends" maskUnits="userSpaceOnUse" x="0" y="0" width="840" height="312">'
        '<rect width="840" height="312" fill="url(#fade)"/></mask><g mask="url(#ends)">', *body, "</g>",
    ]
 
    save(
        "skills", 840, 312, "Skills: " + ", ".join([label for label, _ in technologies] + others), "".join(body),
        css + "@keyframes logo{50%{transform:translateY(-7px)}}.logo{animation:logo 3s ease-in-out infinite}",
    )
 
 
def draw_results(results):
    """Each digit shows its value from the first frame, then spins round to it now and then."""
    split = len(results) // 2 if len(results) > 3 else len(results)
    rows = [row for row in (results[:split], results[split:]) if row]
    body, css, digit, top = [], "", 0, 0
    for level, row in enumerate(rows):
        column = 840 / len(row)
        size = 138 if len(row) < 3 else 92
        base = (40 if len(row) < 3 else 34) + size * .8
        labels = [balance(label, column - 56, lambda line: len(line) * 11.4)[:3] for _, label in row]
        css += f"@keyframes roll{level}{{12%,100%{{transform:translateY({-size * 5:.0f}px)}}}}"
        height = base + size * .1 + 8 + max(map(len, labels)) * 28 + 30
        if level:
            body.append(path(f"M36 {top:.0f}H804", LINE, 2))
        for index, (value, _) in enumerate(row):
            left = x = index * column + 36
            if index:
                body.append(path(f"M{index * column:.0f} {top + 36:.0f}V{top + height - 34:.0f}", LINE, 2))
            for character in value:
                width = display_width(character, size)
                if character.isdigit():
                    gap = size * 1.25
                    strip = "".join(
                        text(x + width / 2, base + step * gap, str((int(character) + turn) % 10), size,
                             SUN, "display", "middle")
                        for step, turn in enumerate((0, 3, 5, 8, 10))
                    )
                    css += (
                        f".d{digit}{{animation:roll{level} 9s {.4 + digit * .07:.2f}s "
                        "cubic-bezier(.3,0,.1,1) infinite}"
                    )
                    window = f'width="840" height="{size * .95:.0f}"'
                    body.append(
                        f'<svg y="{top + 28:.1f}" {window} viewBox="0 28 840 {size * .95:.0f}">'
                        f'<g class="d{digit}">{strip}</g></svg>'
                    )
                    digit += 1
                else:
                    body.append(text(x, top + base, character, size, SUN, "display"))
                x += width
            for number, line in enumerate(labels[index]):
                body.append(text(left + 3, top + base + size * .1 + 30 + number * 28, line, 23, ICE))
        top += height
    save(
        "results", 840, round(top), ". ".join(f"{value} {label}" for value, label in results),
        "".join(body), css,
    )
 
 
def project_card(name, title, note, fill, ink, art, css):
    """A wide card: the moving picture on the left, the point of it on the right."""
    body = [rect(0, 0, 840, 300, fill, 28), f'<g transform="translate(14 20)">{art}</g>']
    for size, most in ((84, 1), (54, 2), (47, 3), (42, 3), (38, 3)):
        lines = balance(title, 356, lambda line, size=size: display_width(line, size))
        if len(lines) <= most:
            break
    lines = lines[:3]
    notes = balance(note, 362, lambda line: len(line) * 11.9)[:3]
    # Centre the block on its visible top and bottom, not on the baselines.
    y = 150 - (size * (.76 + (len(lines) - 1)) + 16 + len(notes) * 29) / 2 + size * .76
    for line in lines:
        body.append(text(446, y, line, size, ink, "display"))
        y += size
    y += 40 - size
    for line in notes:
        body.append(text(448, y, line, 22, ink))
        y += 29
    save(f"project-{name}", 840, 300, f"{title}: {note}", "".join(body), css)
 
 
def draw_projects(cases):
    """Each scene opens finished, then plays again over a faint copy, so it is never empty."""
    play = "9s -4.8s"
    show = (
        "@keyframes show{0%,{a}%{opacity:.22}{b}%,94%{opacity:1}100%{opacity:.22}}"
    )
 
    def reveal(name, start):
        frames = show.replace("{a}", str(start)).replace("{b}", str(start + 4))
        return frames.replace("show", name, 1) + f".{name}{{animation:{name} {play} infinite both}}"
 
    def pill(x, y, w, content, fill, ink):
        return rect(x, y, w, 48, fill, 24) + text(x + w / 2, y + 31, content, 19, ink, anchor="middle")
 
    # DataPilot: the question is typed, then each step appears.
    question = "Show total sales by region"
    body = (
        rect(22, 22, 316, 50, VIOLET, 25)
        + text(44, 54, question, 20, ICE)
        + rect(40, 28, 288, 38, VIOLET, extra='class="cover"')
        + path("M46 72V190", ICE)
        + "".join(
            f'<g class="s{n}"><circle cx="46" cy="{y}" r="7" fill="{SUN}" stroke="{ICE}" '
            f'stroke-width="2"/>' + text(68, y + 7, line, 20, ICE) + "</g>"
            for n, (y, line) in enumerate(((108, "Writes and checks the SQL"), (152, "Runs the analysis")))
        )
        + f'<g class="s2">{rect(22, 188, 374, 50, ICE, 25)}'
        + text(209, 220, "Answer, checked against evidence", 20, NIGHT, anchor="middle") + "</g>"
    )
    project_card(
        "datapilot", "DataPilot", "Ask your data in plain language, and check the answer",
        NIGHT, ICE, body,
        "@keyframes cover{0%{transform:scaleX(1)}14%,100%{transform:scaleX(0)}}"
        f".cover{{transform:scaleX(0);transform-origin:328px 0;animation:cover {play} linear infinite both}}"
        + reveal("s0", 16) + reveal("s1", 24) + reveal("s2", 32),
    )
 
    def client_card(scene, *rest):
        if scene in cases:
            case = cases[scene]
            project_card(scene, case["title"], "{value} {label}".format(**case["result"]), *rest)
 
    # Monitoring: the line climbs to the limit and sets off the alert.
    line = "M22 196L58 184 92 198 126 178 160 190 194 174 228 182 262 148 296 112"
    body = (
        text(22, 46, "App latency", 21, ICE)
        + path("M22 112H378", SUN, 2, 'stroke-dasharray="4 7"')
        + text(22, 100, "Alert limit", 19, MUTED)
        + path(line, ICE, 5, 'opacity=".22"')
        + path(line, ICE, 5, 'class="draw" pathLength="100"')
        + f'<g class="alert"><circle cx="296" cy="112" r="9" fill="{SUN}"/>'
        + f'<circle class="ping" cx="296" cy="112" r="9" fill="none" stroke="{SUN}" stroke-width="3"/>'
        + path("M296 104V70", SUN) + pill(218, 22, 156, "Alert sent", SUN, NIGHT) + "</g>"
        + text(22, 238, "Raised before users notice", 19, MUTED)
    )
    client_card(
        "latency", PANEL, ICE, body,
        "@keyframes draw{0%{stroke-dashoffset:100;opacity:1}40%{stroke-dashoffset:0}"
        "94%{stroke-dashoffset:0;opacity:1}100%{stroke-dashoffset:0;opacity:0}}"
        f".draw{{stroke-dasharray:100;animation:draw {play} linear infinite both}}"
        "@keyframes ping{from{transform:none;opacity:1}to{transform:scale(4.2);opacity:0}}"
        ".ping{transform-origin:296px 112px;animation:ping 1.4s ease-out infinite}" + reveal("alert", 40),
    )
 
    # Platform: data keeps flowing from both environments into one.
    left, right = "M107 64V82Q107 96 121 96H200V122", "M293 64V82Q293 96 279 96H200V122"
    down = "M200 160V194"
    body = (
        '<g transform="translate(8 0)">'
        + "".join(path(d, NIGHT, 13) for d in (left, right, down))
        + "".join(traveller(d, SUN, 2.4, delay, 4) for d in (left, right) for delay in (0, .8, 1.6))
        + "".join(traveller(down, SUN, 1.2, delay, 4) for delay in (0, .6))
        + pill(14, 22, 182, "Environment one", PANEL, ICE)
        + pill(204, 22, 182, "Environment two", PANEL, ICE)
        + pill(14, 118, 372, "One Microsoft Fabric platform", VIOLET, ICE)
        + pill(14, 190, 372, "Ask questions in plain language", NIGHT, ICE) + "</g>"
    )
    client_card("merge", MINT, NIGHT, body, "")
 
    # Forecast: the known line is drawn first, then the forecast is uncovered.
    known = "M22 182L60 162 98 176 138 140 178 158 214 144"
    body = (
        '<g class="future">'
        + f'<path d="M214 144L256 106 294 118 334 78 378 58V122L334 134 294 166 256 142Z" fill="{NIGHT}" '
          'opacity=".34"/>'
        + path("M214 144L256 123 294 142 334 106 378 90", ICE, 5, 'stroke-dasharray="7 9"') + "</g>"
        + rect(212, 50, 176, 122, CORAL, extra='class="cover" opacity=".78"')
        + text(22, 46, "Workforce demand", 21, NIGHT)
        + path(known, NIGHT, 5, 'opacity=".22"') + path(known, NIGHT, 5, 'class="known" pathLength="100"')
        + path("M24 231H50", NIGHT, 5) + text(60, 238, "Actual", 19, NIGHT)
        + rect(150, 221, 44, 20, NIGHT, 4, 'opacity=".34"')
        + path("M157 231H188", ICE, 5, 'stroke-dasharray="7 9"') + text(204, 238, "Forecast", 19, NIGHT)
    )
    client_card(
        "forecast", CORAL, NIGHT, body,
        "@keyframes cover{0%,24%{transform:scaleX(1)}50%,100%{transform:scaleX(0)}}"
        f".cover{{transform:scaleX(0);transform-origin:388px 0;animation:cover {play} linear infinite both}}"
        "@keyframes future{0%,94%{opacity:1}100%{opacity:.22}}"
        f".future{{animation:future {play} infinite both}}"
        "@keyframes known{0%{stroke-dashoffset:100;opacity:1}25%{stroke-dashoffset:0}"
        "94%{stroke-dashoffset:0;opacity:1}100%{stroke-dashoffset:0;opacity:0}}"
        f".known{{stroke-dasharray:100;animation:known {play} linear infinite both}}",
    )
 
 
def short_title(title):
    """Medium cuts long titles, so keep the part before the dash."""
    return re.split(r"\s+[\u2014\u2013]\s+", title)[0]
 
 
def draw_articles(articles):
    """The newest article gets a wide card with a page that writes itself."""
    for index, (title, _, day, categories) in enumerate(articles):
        wide = index == 0
        width, height = (840, 312) if wide else (412, 306)
        fill, ink, accent = (
            (ICE, NIGHT, VIOLET), (NIGHT, ICE, SUN), (CORAL, NIGHT, NIGHT),
        )[index % 3]
        size, room = (56, 520) if wide else (37, 362)
 
        limit = 3 if wide else 4
        lines = balance(title, room, lambda line: display_width(line, size))
        if len(lines) > limit:
            lines = lines[:limit]
            lines[-1] += "\u2026"
 
        words = (categories or ["article"])[0].split("-")
        topic = " ".join(word.upper() if word in ACRONYMS else word for word in words)
        topic = topic[0].upper() + topic[1:]
        body = [rect(0, 0, width, height, fill, 28), text(28, 52, topic, 24, accent)]
        for row, line in enumerate(lines):
            body.append(text(27, (118 if wide else 104) + row * size * 1.04, line, size, ink, "display"))
        foot = height - 30
        date_label = short_date(day, True)
        body.append(text(28, foot, date_label, 24, ink))
        arrow = 28 + len(date_label) * 13 + 18
        body.append(
            f'<g class="arrow">{path(f"M{arrow:.0f} {foot - 8}h38m-10 -9l10 9 -10 9", accent, 3.5)}</g>'
        )
        css = (
            "@keyframes arrow{0%,100%{transform:none}50%{transform:translateX(12px)}}"
            ".arrow{animation:arrow 1.8s ease-in-out infinite}"
        )
 
        if wide:
            page = [rect(0, 0, 200, 240, VIOLET, 14), rect(20, 20, 160, 58, SUN, 6)]
            for row, length in enumerate((160, 144, 156, 104, 132)):
                line = f"M23 {104 + row * 26}H{23 + length - 6}"
                page.append(path(line, ICE, 7, 'opacity=".25"'))
                page.append(path(
                    line, ICE, 7,
                    f'class="ink" pathLength="100" style="animation-name:ink{row}"',
                ))
                begin = 6 + row * 11
                css += (
                    f"@keyframes ink{row}{{0%,{begin}%{{stroke-dashoffset:101}}"
                    f"{begin + 10}%,95%{{stroke-dashoffset:0}}100%{{stroke-dashoffset:101}}}}"
                )
            css += (
                ".ink{stroke-dasharray:101;animation:8s -5s linear infinite both}"
                "@keyframes float{50%{transform:translateY(-10px)}}"
                ".page{animation:float 5s ease-in-out infinite}"
            )
            body.append(
                f'<g transform="rotate(7 698 156)"><g class="page"><g transform="translate(598 41)">'
                f'{"".join(page)}</g></g></g>'
            )
        save(f"article-{index + 1}", width, height, f"{title}, {date_label}", "".join(body), css)
 
 
def draw_communities(communities):
    """One event pass each, swinging from its strap."""
    schemes = ((SUN, NIGHT), (CORAL, NIGHT), (MINT, NIGHT), (VIOLET, ICE))
    # The biggest size at which every name fits on two lines.
    for size in range(54, 32, -1):
        names = [balance(c["name"], 318, lambda line: display_width(line, size)) for c in communities]
        if max(map(len, names)) <= 2:
            break
    for index, community in enumerate(communities):
        fill, ink = schemes[(index + index // 4) % 4]
        about = f"{community['name']} {community['url']}".lower()
        logo = next((icon for word, icon in COMMUNITY_LOGOS.items() if word in about), None)
        lines = names[index][:2]
 
        body = [
            '<clipPath id="pass"><rect x="24" y="78" width="364" height="336" rx="24"/></clipPath>',
            # The strap fades in, as the panel's top edge would cut it off.
            f'<linearGradient id="strap" gradientUnits="userSpaceOnUse" x1="0" x2="0" y1="0" y2="40">'
            f'<stop stop-color="{fill}" stop-opacity="0"/><stop offset="1" stop-color="{fill}"/></linearGradient>',
            path("M206 -30V60", "url(#strap)", 30), path("M206 14V60", ink, 2, 'stroke-dasharray="5 9" opacity=".6"'),
            '<g clip-path="url(#pass)">', rect(24, 78, 364, 336, fill),
        ]
        if logo:
            # The same logo twice: once to read, once as a big print that runs off the edge.
            drawing = icon_path(logo)
            body.append(f'<path transform="translate(212 82) scale(9)" fill="{ink}" opacity=".12" d="{drawing}"/>')
            body.append(f'<path transform="translate(50 122) scale(3.5)" fill="{ink}" d="{drawing}"/>')
        body.append(rect(24, 222, 364, 128, ICE))
        body.append('<path class="shine" d="M-70 60h70l-90 370h-70z" fill="#fff" opacity=".4"/>')
        scope = community["scope"]
        scope_size = min(34, round(34 * 176 / display_width(scope, 34), 1))
        chip = display_width(scope, scope_size) + 36
        body.append(rect(362 - chip, 142, chip, 48, NIGHT, 24))
        body.append(text(362 - chip / 2, 178, scope, scope_size, ICE, "display", "middle"))
        middle = 287 - (len(lines) - 1) * size / 2 + size * .38 - 3
        for row, line in enumerate(lines):
            body.append(text(48, middle + row * size, line, size, NIGHT, "display"))
        body.append(text(48, 393, community["role"], 34, ink, "display"))
        # Sound waves: this pass belongs to the person at the microphone.
        for bar, tall in enumerate((14, 26, 36, 20, 30, 12)):
            body.append(rect(
                300 + bar * 11, 382 - tall / 2, 6, tall, ink, 3,
                f'class="wave" style="transform-origin:0 382px;animation-delay:{-bar * .37:.2f}s"',
            ))
        # The strap ends in a clasp that goes through the slot.
        body.append(
            "</g>" + rect(170, 90, 72, 16, NIGHT, 8) + rect(186, 44, 40, 24, MUTED, 6)
            + f'<rect x="197" y="62" width="18" height="38" rx="8" fill="none" stroke="{MUTED}" stroke-width="6"/>'
        )
        save(
            f"community-{index + 1}", 412, 436, f"{community['name']}, {community['role']}, {scope}",
            f'<g class="swing" style="animation-delay:{-index * 1.3:.1f}s">{"".join(body)}</g>',
            "@keyframes swing{0%,100%{transform:rotate(-2deg)}50%{transform:rotate(2deg)}}"
            ".swing{transform-origin:206px -60px;animation:swing 5s ease-in-out infinite}"
            "@keyframes wave{50%{transform:scaleY(.3)}}.wave{animation:wave 1.1s ease-in-out infinite}"
            "@keyframes shine{0%,60%{transform:none}85%,100%{transform:translateX(640px)}}"
            f".shine{{animation:shine 7s {index * .9:.1f}s ease-in-out infinite}}",
        )
 
 
# ------------------------------------------------- passport: certifications
 
PAPER, PAPER_SHADE, PRINT = "#fff4df", "#ecd3b4", "#33205f"
COVER, COVER_DARK = "#ff7a66", "#c74a4f"
# Seconds for one stamp, between rounds, and into a beat until the rubber hits.
STAMP_BEAT, STAMP_REST, PRESS_AT = 2.0, 2.4, 1.1
PAGE_TOP, PAGE_WIDTH, SPINE, ROW = 78, 386, 420, 178
# All at least 4.5:1 on the paper.
INKS = (
    "#1d3fae", "#a3195b", "#0a6b4f", "#5b2aa8", "#a33a0c",
    "#0b5c7a", "#8a1f2f", "#3f5a12", "#403a9e",
)
STAMP_SHAPES = (
    "circle", "hexagon", "ticket", "scallop", "arch", "octagon", "oval", "house", "squircle",
)
STAMP_TILTS = (-8, 6, -5, 9, -6, 7, -9, 5, -4)
 
 
def stamp_outline(shape, grow, dice):
    """A closed outline around 0,0. The slight wobble makes it look inked by hand."""
    corners = {
        "hexagon": [(-120, 0), (-64, -104), (64, -104), (120, 0), (64, 104), (-64, 104)],
        "octagon": [(-114, -48), (-50, -108), (50, -108), (114, -48),
                    (114, 48), (50, 108), (-50, 108), (-114, 48)],
        "house": [(-108, -38), (0, -112), (108, -38), (108, 106), (-108, 106)],
    }
    points = []
    if shape in corners:
        ring = corners[shape]
        for (ax, ay), (bx, by) in zip(ring, ring[1:] + ring[:1]):
            points += [(ax + (bx - ax) * k / 12, ay + (by - ay) * k / 12) for k in range(12)]
    elif shape == "ticket":  # A rectangle with a bite out of every corner.
        for cx, cy, start in ((-114, -90, 90), (114, -90, 180), (114, 90, 270), (-114, 90, 360)):
            points += [
                (cx + 20 * math.cos(math.radians(start - a)), cy + 20 * math.sin(math.radians(start - a)))
                for a in range(0, 91, 15)
            ]
    elif shape == "arch":
        points = [
            (110 * math.cos(math.radians(a)), -4 + 106 * math.sin(math.radians(a)))
            for a in range(180, 361, 6)
        ] + [(110, 50), (110, 102), (60, 102), (0, 102), (-60, 102), (-110, 102), (-110, 50)]
    else:
        for step in range(144):
            a = math.tau * step / 144
            c, s = math.cos(a), math.sin(a)
            if shape == "scallop":
                r = 111 + 5 * math.cos(18 * a)
                points.append((r * c, r * s))
            elif shape == "oval":
                points.append((120 * c, 100 * s))
            elif shape == "squircle":
                points.append((110 * math.copysign(abs(c) ** .5, c), 104 * math.copysign(abs(s) ** .5, s)))
            else:
                points.append((112 * c, 112 * s))
    return "M" + "L".join(
        f"{x * grow + dice.uniform(-.7, .7):.1f},{y * grow + dice.uniform(-.7, .7):.1f}"
        for x, y in points
    ) + "Z"
 
 
def stamp_name(certification):
    """The exam code if there is one, else the name without the issuer's part."""
    code = re.search(r"\(([A-Z]+-\d+)\)", certification["name"])
    if code:
        return [code[1]], 80
    # Only the issuer's own name goes: "Tableau Next" from Salesforce keeps its Tableau.
    issuer = rf"\b(AWS|Certified|{re.escape(certification['issuer'])})\b:?\s*"
    name = re.sub(issuer, "", certification["name"]).upper() or certification["name"].upper()
    # Room for the longest word, so that no word is broken up.
    room = max([176] + [display_width(word, 46) for word in name.split()])
    lines = balance(name, room, lambda line: display_width(line, 46))
    if len(lines) > 4:
        lines = [*lines[:3], f"{lines[3]}\u2026"]
    return lines, {1: 64, 2: 46, 3: 36}.get(len(lines), 26)
 
 
def draw_stamp(certification, index):
    """One ink stamp, drawn around 0,0."""
    dice = random.Random(certification["name"])
    ink, shape = INKS[index % len(INKS)], STAMP_SHAPES[index % len(STAMP_SHAPES)]
    lines, size = stamp_name(certification)
    size = min([size] + [size * 182 / display_width(line, size) for line in lines])
    solid = index == 3
    band = not solid and index % 5 == 1 and len(lines) == 1
    paint = PAPER if solid else ink
    outline = stamp_outline(shape, 1, dice)
    body = [f'<path d="{outline}" fill="{ink if solid else PAPER}" fill-opacity="{1 if solid else 0}" '
            f'stroke="{ink}" stroke-width="6" stroke-linejoin="round"/>']
    body.append(path(stamp_outline(shape, .915, dice), paint, 1.8,
                     'stroke-dasharray="1.5 5"' if index % 2 else ""))
    # From top to bottom: logo, name, areas.
    # The longer one first: most shapes get narrower at the bottom.
    areas = sorted(certification.get("areas", [])[:2], key=len, reverse=True)
    areas = areas[:1] if len(lines) > 2 else areas
    logo = ISSUER_LOGOS.get(certification["issuer"])
    leading = size * .92
    total = 36 + 12 + size * .74 + leading * (len(lines) - 1) + 28 + 21 * (len(areas) - 1)
    y = -total / 2 + ({"arch": 0, "house": 2}.get(shape, -5))
    if logo:
        body.append(f'<path d="{icon_path(logo)}" fill="{paint}" transform="translate(-18 {y:.1f}) scale(1.5)"/>')
    else:
        issuer = certification["issuer"]
        body.append(text(0, y + 27, issuer, min(20, round(230 / len(issuer), 1)), paint, anchor="middle"))
    y += 48 + size * .74
    if band:
        body.append(rect(-126, y - size * .74 - 7, 252, size * .74 + 14, ink, 4))
    for number, line in enumerate(lines):
        body.append(text(0, y + number * leading, line, round(size, 1), PAPER if band else paint,
                         "display", "middle"))
    y += leading * (len(lines) - 1) + 28 + (3 if band else 0)
    for number, area in enumerate(areas):
        body.append(text(0, y + number * 21, area, 18, paint, anchor="middle"))
    # Paper showing through where the rubber missed.
    for _ in range(46):
        a, r = dice.uniform(0, math.tau), 118 * math.sqrt(dice.random())
        if abs(r * math.cos(a)) < 84 and r * math.sin(a) > 22:
            continue  # Never through the small print.
        body.append(f'<circle cx="{r * math.cos(a):.1f}" cy="{r * math.sin(a):.1f}" '
                    f'r="{dice.uniform(.4, 1.5):.1f}" fill="{PAPER}"/>')
    # Drops that the press threw out.
    drops = "".join(
        f'<circle cx="{r * math.cos(a):.1f}" cy="{r * math.sin(a):.1f}" r="{dice.uniform(1, 3):.1f}"/>'
        for a, r in ((dice.uniform(0, math.tau), dice.uniform(122, 134)) for _ in range(7))
    )
    delay = f'style="animation-delay:{index * STAMP_BEAT:.2f}s"'
    return (
        f'<g class="wet" {delay}><path d="{outline}" fill="{ink}" fill-opacity=".16" stroke="{ink}" '
        f'stroke-width="9"/></g>'
        f'<g class="mark" {delay}>{"".join(body)}<g fill="{ink}">{drops}</g></g>'
    )
 
 
def cloud(x, y, scale, fill, opacity=1.0):
    puffs = ((-104, 8, 34), (-62, -14, 44), (0, -30, 58), (58, -10, 46), (104, 10, 32),
             (-60, 20, 34), (-6, 24, 40), (52, 24, 32))
    return (
        f'<g transform="translate({x} {y}) scale({scale})" fill="{fill}" opacity="{opacity}">'
        + "".join(f'<circle cx="{cx}" cy="{cy}" r="{r}"/>' for cx, cy, r in puffs) + "</g>"
    )
 
 
def draw_stamper():
    """A wooden hand stamp. 0,0 is the middle of the rubber."""
    return (
        '<path d="M-86 4v12a86 30 0 0 0 172 0V4z" fill="#2b1a4d"/>'
        '<path d="M-90-18V4a90 32 0 0 0 180 0v-22z" fill="url(#wood)"/>'
        '<path d="M-90-6V0a90 32 0 0 0 180 0v-6a90 32 0 0 1-180 0z" fill="#ffc83d"/>'
        '<ellipse cy="-18" rx="90" ry="32" fill="#f7a869"/>'
        '<ellipse cy="-20" rx="76" ry="25" fill="none" stroke="#c9683f" stroke-width="2" opacity=".55"/>'
        '<path d="M-42-22c14-10 22-26 20-48h44c-2 22 6 38 20 48a42 14 0 0 1-84 0z" fill="url(#wood)"/>'
        '<path d="M-24-74h48v12a24 8 0 0 1-48 0z" fill="#ffc83d"/>'
        '<path d="M-24-64a24 8 0 0 0 48 0v3a24 8 0 0 1-48 0z" fill="#c98a00"/>'
        '<path d="M-22-72c-26-10-32-66 22-66s48 56 22 66a22 7 0 0 1-44 0z" fill="url(#wood)"/>'
        '<path d="M-22-104c2-14 10-22 20-24" fill="none" stroke="#ffe3bd" stroke-width="7" stroke-linecap="round"/>'
        '<path d="M-74-2v12M-64 2v12" stroke="#ffe3bd" stroke-width="4" stroke-linecap="round" opacity=".6"/>'
    )
 
 
def draw_certifications(certifications, holder):
    certifications = certifications[:9]
    count = len(certifications)
    left = count // 2
    page = ROW * max(left + 1, 2) + 38
    top, bottom = PAGE_TOP, PAGE_TOP + page
    height = bottom + 92
    dice = random.Random(7)
 
    # The title takes the first row of the left page, stamps zigzag through the rest.
    places = []
    for index in range(count):
        if index < left:
            row, rows, x0, first = index, left, SPINE - PAGE_WIDTH, top + ROW + 4
        else:
            row, rows, x0, first = index - left, count - left, SPINE, top + 12
        room = (bottom - 8 - first) / rows
        x = x0 + (PAGE_WIDTH / 2 if rows == 1 else 131 if (row + (index < left)) % 2 == 0 else PAGE_WIDTH - 131)
        places.append((x, first + room * (row + .5)))
 
    def leaf(side, drop, fill, extra=""):
        out, near = SPINE + side * PAGE_WIDTH, SPINE + side * 60
        far = SPINE + side * (PAGE_WIDTH - 90)
        return (
            f'<path d="M{SPINE} {top + 16}C{near} {top - 10} {far} {top - 4} {out - side * 14} {top}'
            f'Q{out} {top} {out} {top + 14}V{bottom - 14 + drop}Q{out} {bottom + drop} {out - side * 14} '
            f'{bottom + drop}C{far} {bottom - 4 + drop} {near} {bottom - 10 + drop} '
            f'{SPINE} {bottom + 16 + drop}Z" fill="{fill}" {extra}/>'
        )
 
    book = [
        rect(22, top - 14, 796, page + 40, COVER_DARK, 24, 'transform="translate(0 8)"'),
        rect(22, top - 14, 796, page + 38, COVER, 24),
        rect(27, top - 9, 786, page + 28, "none", 20, 'stroke="#ffc83d" stroke-width="2" stroke-dasharray="7 6"'),
        rect(SPINE - 13, top - 14, 26, page + 38, COVER_DARK),
    ]
    for drop, fill in ((13, "#d9b48f"), (9, PAPER_SHADE), (5, "#dfbf9b"), (2, "#f6e2c4")):
        book += [leaf(-1, drop, fill), leaf(1, drop, fill)]
    book += [leaf(-1, 0, PAPER), leaf(1, 0, PAPER)]
 
    # Fine security-print waves, and a big line chart as the watermark.
    waves = []
    for line in range(int(page / 13) - 1):
        y = top + 24 + line * 13
        d = f"M40 {y:.0f}" + "".join(
            f"L{x} {y + 5 * math.sin(x / 31 + line * .42) + 4 * math.sin(x / 13 - line * .3):.1f}"
            for x in range(52, 801, 12)
        )
        waves.append(d)
    book.append(path("".join(waves), "#e59a86", 1, 'opacity=".34"'))
    for x0 in (SPINE - PAGE_WIDTH, SPINE):
        base = bottom - 26
        for bar in range(9):
            tall = (.2 + .07 * bar + dice.uniform(-.07, .07)) * page * .8
            book.append(rect(x0 + 30 + bar * 37, base - tall, 24, tall, "#f3c9a4", 4, 'opacity=".3"'))
 
    # Title page.
    x0 = SPINE - PAGE_WIDTH + 26
    book += [
        text(x0, top + 78, "DATA & AI", 68, PRINT, "display"),
        text(x0, top + 138, "PASSPORT", 68, PRINT, "display"),
        text(x0 + 2, top + 167, holder, 22, "#8c2f4a"),
    ]
    # Its own emblem: a sun rising behind a bar chart.
    ex, ey = SPINE - 66, top + 98
    rays = "".join(
        f"M{ex + 38 * math.cos(a):.1f} {ey - 38 * math.sin(a):.1f}L{ex + 50 * math.cos(a):.1f} "
        f"{ey - 50 * math.sin(a):.1f}"
        for a in (math.pi * k / 8 for k in range(9))
    )
    book += [
        path(rays, "#e0552f", 5),
        f'<path d="M{ex - 30} {ey}a30 30 0 0 1 60 0z" fill="{SUN}"/>',
        *(rect(ex - 30 + 16 * k, ey - h, 12, h + 26, PRINT, 2) for k, h in enumerate((-6, 6, 0, 18))),
        path(f"M{ex - 44} {ey + 32}H{ex + 44}", PRINT, 5),
    ]
    # The fold.
    book.append(rect(SPINE - 60, top - 2, 60, page + 14, "url(#foldl)"))
    book.append(rect(SPINE, top - 2, 60, page + 14, "url(#foldr)"))
    for y in range(top + 40, bottom - 20, 58):
        book.append(path(f"M{SPINE} {y}v22", "#c74a4f", 3))
 
    # The ink pad waits beside the last stamp, or off the page when there is no space.
    px, py = (places[-1][0] - SPINE, places[-1][1]) if places else (0, bottom)
    pad = (SPINE + PAGE_WIDTH - 62 if px <= PAGE_WIDTH / 2 else SPINE + 62, bottom - 26)
    turn = f"rotate(-1.4 {SPINE} {top + page / 2:.0f})"
    angle = math.radians(-1.4)
 
    def on_canvas(x, y):
        dx, dy = x - SPINE, y - top - page / 2
        return (SPINE + dx * math.cos(angle) - dy * math.sin(angle),
                top + page / 2 + dx * math.sin(angle) + dy * math.cos(angle))
 
    marks = "".join(
        f'<g transform="translate({x:.1f} {y:.1f}) rotate({STAMP_TILTS[index % 9]}) scale({.9 if count > 7 else 1})">'
        f"{draw_stamp(certification, index)}</g>"
        for index, (certification, (x, y)) in enumerate(zip(certifications, places))
    )
    tin = (
        f'<g transform="translate({pad[0]:.1f} {pad[1]:.1f})">'
        '<ellipse cx="4" cy="16" rx="84" ry="34" fill="#4a1f5c" opacity=".3"/>'
        '<path d="M-78-2v12a78 30 0 0 0 156 0V-2z" fill="#c98a00"/>'
        f'<ellipse cy="-2" rx="78" ry="30" fill="{SUN}"/><ellipse cy="-2" rx="66" ry="23" fill="#2b1a4d"/></g>'
    )
    ribbon = (
        f'<g class="ribbon" style="transform-origin:{SPINE}px {bottom}px">'
        f'<path d="M{SPINE - 11} {bottom + 6}h22v64l-11-12-11 12z" fill="{SUN}"/>'
        f'<path d="M{SPINE - 11} {bottom + 6}h22v22h-22z" fill="#c98a00" opacity=".5"/></g>'
    )
    sky = (
        cloud(120, top + 4, 1.15, "#b765ad", .55) + cloud(720, top + 6, 1.0, "#c06fae", .5)
        + cloud(668, bottom + 22, 1.0, "#d98bb4", .55) + cloud(170, bottom + 18, 1.1, "#cf7fb2", .55)
    )
 
    # One round: every stamp gets a beat, then the stamper rests on the pad.
    seconds = count * STAMP_BEAT + STAMP_REST
    at = lambda moment: f"{100 * moment / seconds:.2f}%"
    home = on_canvas(*pad)
    spot = lambda point, scale=1: f"transform:translate({point[0]:.1f}px,{point[1]:.1f}px) scale({scale})"
    move, lift, shade, jolt = [], [], [], []
    for index, place in enumerate(places):
        start = STAMP_REST / 2 + index * STAMP_BEAT
        hit = start + PRESS_AT
        target = on_canvas(*place)
        high = min(74, max(24, target[1] - 146))  # The knob stays in the picture.
        move.append(f"{at(start)}{{{spot(home, .74) if not index else spot(on_canvas(*places[index - 1]))};"
                    "animation-timing-function:cubic-bezier(.5,0,.2,1)}"
                    f"{at(hit - .3)},{at(hit + .3)}{{{spot(target)}}}")
        lift.append(f"{at(start)}{{transform:translateY({0 if not index else -20}px)}}"
                    f"{at(hit - .3)}{{transform:translateY({-.9 * high:.0f}px)}}"
                    f"{at(hit - .16)}{{transform:translateY({-high:.0f}px);"
                    "animation-timing-function:cubic-bezier(.7,0,1,.6)}"
                    f"{at(hit)}{{transform:translateY(0) scale(1.05,.93)}}"
                    f"{at(hit + .1)}{{transform:none}}"
                    f"{at(hit + .22)}{{transform:none;animation-timing-function:ease-out}}"
                    f"{at(hit + .55)}{{transform:translateY({-.8 * high:.0f}px)}}")
        shade.append(f"{at(hit - .16)}{{opacity:.2;transform:translate(26px,34px) scale(.86)}}"
                     f"{at(hit)},{at(hit + .22)}{{opacity:.5;transform:none}}"
                     f"{at(hit + .55)}{{opacity:.2;transform:translate(26px,34px) scale(.86)}}")
        side = -1 if place[0] < SPINE else 1
        jolt.append(f"{at(hit - .02)}{{transform:none}}"
                    f"{at(hit + .05)}{{transform:translateY(5px) rotate({side * .35}deg)}}"
                    f"{at(hit + .16)}{{transform:translateY(-2px) rotate({side * -.12}deg)}}"
                    f"{at(hit + .28)}{{transform:none}}")
    ends = f"0%,100%{{{spot(home, .74)}}}"
    down = STAMP_REST / 2 + PRESS_AT
    css = (
        f"@keyframes move{{{ends}{''.join(move)}{at(seconds - .35)}{{{spot(home, .74)}}}}}"
        f"@keyframes lift{{0%,100%{{transform:none}}{''.join(lift)}{at(seconds - .35)}{{transform:translateY(-40px)}}}}"
        f"@keyframes shade{{0%,100%{{opacity:.5;transform:none}}{''.join(shade)}}}"
        f"@keyframes jolt{{0%,100%{{transform:none}}{''.join(jolt)}}}"
        # Old ink pales while the stamper comes down, then the fresh mark is there.
        f"@keyframes mark{{0%,{at(down - .5)}{{opacity:1;transform:none}}"
        f"{at(down - .05)}{{opacity:.45;transform:none}}{at(down)}{{opacity:1;transform:scale(1.045)}}"
        f"{at(down + .5)},100%{{opacity:1;transform:none}}}}"
        f"@keyframes wet{{0%,{at(down)}{{opacity:0;transform:scale(.98)}}"
        f"{at(down + .06)}{{opacity:.85;transform:scale(1.02)}}"
        f"{at(down + 1.1)},100%{{opacity:0;transform:scale(1.16)}}}}"
        "@keyframes ribbon{50%{transform:rotate(5deg)}}"
        f".move{{{spot(home, .74)};animation:move {seconds}s infinite}}"
        f".lift{{animation:lift {seconds}s ease-in-out infinite}}"
        f".shade{{opacity:.5;animation:shade {seconds}s ease-in-out infinite}}"
        f".jolt{{transform-origin:{SPINE}px {top + page / 2:.0f}px;animation:jolt {seconds}s infinite}}"
        f".mark{{animation:mark {seconds}s infinite}}.wet{{opacity:0;animation:wet {seconds}s ease-out infinite}}"
        ".ribbon{animation:ribbon 5s ease-in-out infinite}"
    ) if places else ""
    defs = (
        '<defs><linearGradient id="wood"><stop stop-color="#f7a869"/><stop offset=".35" stop-color="#e88a4f"/>'
        '<stop offset="1" stop-color="#9c4430"/></linearGradient>'
        '<linearGradient id="foldl"><stop stop-color="#8a4a5c" stop-opacity="0"/>'
        '<stop offset="1" stop-color="#8a4a5c" stop-opacity=".42"/></linearGradient>'
        '<linearGradient id="foldr"><stop stop-color="#8a4a5c" stop-opacity=".34"/>'
        '<stop offset="1" stop-color="#8a4a5c" stop-opacity="0"/></linearGradient>'
        '<filter id="soft" x="-10%" y="-10%" width="120%" height="125%"><feGaussianBlur stdDeviation="14"/></filter>'
        '</defs>'
    )
    shadow = rect(34, top + 16, 780, page + 26, "#2a0f4a", 26, f'opacity=".5" filter="url(#soft)" transform="{turn}"')
    stamper = (
        '<g class="move"><ellipse class="shade" cx="8" cy="14" rx="96" ry="36" fill="#2a0f4a"/>'
        f'<g class="lift">{draw_stamper()}</g></g>'
    ) if places else ""
    save(
        "certifications", 840, height,
        f"Data & AI passport of {holder}, a playful booklet with one ink stamp per certification: "
        + "; ".join(f"{c['issuer']} {c['name']}" for c in certifications),
        f'{defs}{sky}{shadow}<g transform="{turn}">'
        f'<g class="jolt">{ribbon}{"".join(book)}{marks}{tin if places else ""}</g></g>{stamper}',
        css,
    )
 
 
# ----------------------------------------------- boarding passes: recognition
 
PASS_COLOURS = ((SUN, "#5a2a00"), (MINT, "#06402f"), (CORAL, "#4f0f14"))
PLANE = "M-17-3h11l-7-14h6l12 14h9c6 0 6 6 0 6h-9L-7 17h-6l7-14h-11l-5 6h-4l3-9-3-9h4z"
 
 
def pass_picture(title, issuer):
    """A 24 x 24 picture: a cap for teaching, a book for reviewing, else the issuer's logo."""
    if re.search("faculty|teach|lectur|mentor", title, re.I):
        return "M12 3 0 9l12 6 9-4.5V18h2V9.5zM5 13.2V17c0 2 4 4 7 4s7-2 7-4v-3.8L12 17z"
    if re.search("book|review|author", title, re.I):
        return ("M11 5.5C8.5 3.5 5 3 1 3v15c4 0 7.5.5 10 2.5zM13 5.5C15.5 3.5 19 3 23 3v15"
                "c-4 0-7.5.5-10 2.5z")
    for word, logo in COMMUNITY_LOGOS.items():
        if word in issuer.lower():
            return icon_path(logo)
    return "M12 1l3.2 7.3 7.8.8-5.9 5.2 1.7 7.7L12 18l-6.8 4 1.7-7.7L1 9.1l7.8-.8z"
 
 
def draw_recognition(achievements):
    wide, tall, stub, step = 752, 142, 214, 166
    height = 34 + step * len(achievements) + 14
    body, trips = [], ""
    for index, item in enumerate(achievements):
        colour, dark = PASS_COLOURS[index % 3]
        x, y = (30, 58)[index % 2], 30 + index * step
        tear = wide - stub
        main = (
            f"M18 0H{tear - 11}a11 11 0 0 0 11 11V{tall - 11}a11 11 0 0 0-11 11H18"
            f"a18 18 0 0 1-18-18V18A18 18 0 0 1 18 0z"
        )
        end = (
            f"M{tear + 11} 0H{wide - 18}a18 18 0 0 1 18 18V{tall - 18}a18 18 0 0 1-18 18H{tear + 11}"
            f"a11 11 0 0 0-11-11V11a11 11 0 0 0 11-11z"
        )
        room = tear - 128 - 26
        title = item["title"].upper()
        size = min(58, 58 * room / display_width(title, 58))
        dates = [part.strip() for part in re.split("[–—]", item["period"])]
        if len(dates) == 2:
            fields = (("From", dates[0]), ("To", dates[1]))
        else:
            years = item["period"].split("&")
            fields = [("Years" if len(years) > 1 else "When", years[0].strip())]
            fields += [("and", year.strip()) for year in years[1:2]]
        issuer_width = len(item["issuer"]) * 14.2
        issuer_size = min(25, round(25 * room / issuer_width, 1))
        issuer_end = 128 + issuer_width + 26
        sign = -1 if index % 2 == 0 else 1
        slab = (
            f'<path d="{main}" fill="{PAPER}"/>'
            f'<path d="M18 0H104V{tall}H18A18 18 0 0 1 0 {tall - 18}V18A18 18 0 0 1 18 0z" fill="{colour}"/>'
            f'<path d="{pass_picture(item["title"], item["issuer"])}" fill="{dark}" '
            f'transform="translate(22 {tall / 2 - 30}) scale(2.5)"/>'
            + text(128, 72, title, round(size, 1), PRINT, "display")
            + text(128, 114, item["issuer"], issuer_size, "#8c2f4a")
        )
        if tear - 24 - issuer_end > 60:  # The route, flown again and again.
            slab += (
                path(f"M{issuer_end:.0f} 105H{tear - 26}", "#c58b8f", 3, 'stroke-dasharray="1 9"')
                + f'<circle cx="{tear - 26}" cy="105" r="6" fill="{PRINT}"/>'
                + f'<g transform="translate({issuer_end + 14:.0f} 105)">'
                  f'<path class="fly f{index}" d="{PLANE}" fill="{PRINT}"/></g>'
            )
            trips += (
                f"@keyframes f{index}{{0%{{transform:none;opacity:0}}8%{{opacity:1}}80%{{opacity:1}}"
                f"92%,100%{{transform:translateX({tear - 76 - issuer_end:.0f}px);opacity:0}}}}"
                f".f{index}{{animation:f{index} {5 + index * .7}s ease-in-out {-1.3 - index * .5:.1f}s infinite}}"
            )
        ticket_end = f'<path d="{end}" fill="{colour}"/>'
        for row, (label, value) in enumerate(fields):
            base = 58 + row * 56
            ticket_end += text(tear + 23, base - 4, label, 20, dark) + text(
                wide - 20, base, value.upper(), 42 if len(value) < 6 else 33, dark, "display", "end")
        ticket_end += path(f"M{tear + 24} 71H{wide - 20}", dark, 1.5, 'opacity=".4"')
        perforation = path(f"M{tear} 18V{tall - 16}", "#b88a86", 2.5, 'stroke-dasharray="1 8"')
        shadow = f'<path d="{main}{end}" fill="#2a0f4a" opacity=".38" transform="translate(7 11)"/>'
        body.append(
            f'<g transform="translate({x} {y}) rotate({sign * 1.3} {wide / 2} {tall / 2})">'
            f'<g class="sway" style="animation-delay:{-1.7 * index}s">{shadow}'
            f'<g class="stub" style="transform-origin:{tear}px '
            f'{tall}px;animation-delay:{index * 1.2 + 1}s">{ticket_end}</g>'
            f"{slab}{perforation}</g></g>"
        )
    save(
        "recognition", 840, height,
        "Recognition, drawn as boarding passes: "
        + "; ".join(f"{a['title']}, {a['issuer']}, {a['period']}" for a in achievements),
        cloud(716, 92, 1.0, "#c06fae", .4) + cloud(128, height - 78, 1.1, "#d98bb4", .4) + "".join(body),
        trips
        + "@keyframes sway{50%{transform:translateY(-4px)}}.sway{animation:sway 6s ease-in-out infinite}"
        # The stub starts to tear off, then settles back.
        "@keyframes stub{0%,60%,100%{transform:none}70%{transform:translateX(5px) rotate(3.5deg)}"
        "82%{transform:translateX(5px) rotate(2.5deg)}}.stub{animation:stub 6s ease-in-out infinite}",
    )
 
 
# ---------------------------------------------------------------- the year, as a sunrise
 
PLUM = "#2b0c33"          # the nearest land, and ink on the sun
CREAM = "#fff3d6"
ROSE = "#f6c9d8"          # quiet words on the land
SKY_FOOT = "#ff9a5a"      # the sky at the horizon, and at the top of the next panel
SUN_X, SUN_Y, SUN_R = 420, 452, 186
RAY_FROM, RAY_ROOM = 197, 122
RIM = (344, 382)          # the dial that carries the month names
FAN = (176.5, 3.5)        # degrees, from the first day to the last
LOOP, SWEEP = 26, 86      # seconds, and the share of them the beam is moving
 
 
def last_months(calendar, count=6):
    """The latest calendar months, each with its days."""
    months = defaultdict(list)
    for week in calendar["weeks"]:
        for day in week["contributionDays"]:
            months[day["date"][:7]].append(day)
    return [(date.fromisoformat(f"{key}-01"), months[key]) for key in sorted(months)[-count:]]
 
 
def plural(count, word):
    if count != 1:
        word = f"{word[:-1]}ies" if word.endswith("y") and word[-2] not in "aeiou" else f"{word}s"
    return f"{count:,} {word}"
 
 
def around(radius, angle):
    """A point on a circle around the sun. 180 degrees is left, 90 is up."""
    return (
        SUN_X + radius * math.cos(math.radians(angle)),
        SUN_Y - radius * math.sin(math.radians(angle)),
    )
 
 
def sector(inner, outer, start, end):
    """A slice of a ring, clockwise from one angle to a smaller one."""
    (a, b), (c, d), (e, f), (g, h) = (
        around(outer, start), around(outer, end), around(inner, end), around(inner, start)
    )
    return (
        f"M{a:.1f} {b:.1f}A{outer} {outer} 0 0 1 {c:.1f} {d:.1f}"
        f"L{e:.1f} {f:.1f}A{inner} {inner} 0 0 0 {g:.1f} {h:.1f}z"
    )
 
 
def ridge(points):
    """A smooth line through the points, without the opening move."""
    line = ""
    for index in range(len(points) - 1):
        before, a, b, after = (
            points[max(index - 1, 0)], points[index], points[index + 1], points[min(index + 2, len(points) - 1)]
        )
        line += (
            f"C{a[0] + (b[0] - before[0]) / 6:.1f} {a[1] + (b[1] - before[1]) / 6:.1f} "
            f"{b[0] - (after[0] - a[0]) / 6:.1f} {b[1] - (after[1] - a[1]) / 6:.1f} {b[0]:.1f} {b[1]:.1f}"
        )
    return line
 
 
def hill(points, foot, fill, crest="", extra=""):
    line = f"M{points[0][0]} {points[0][1]}{ridge(points)}"
    edge = path(line, crest, 2, 'opacity=".55"') if crest else ""
    return f'<path d="{line}V{foot}H{points[0][0]}z" fill="{fill}" {extra}/>{edge}'
 
 
def round_step(most):
    """The largest round number that is not above the busiest day."""
    steps = [step * 10 ** power for power in range(6) for step in (1, 2, 5)]
    return max(step for step in steps if step <= most)
 
 
def draw_languages(languages):
    """The language bar as strips of field that follow the hill."""
    left, right = 40, 800
    whole = sum(share for _, share in languages) or 1
 
    def top(x):
        return 590 - 9 * math.sin((x - left) / (right - left) * math.pi)
 
    body = [text(420, 566, "Languages in my public repos, without notebooks", 23, ROSE, anchor="middle")]
    x, fields = float(left), []
    for (name, share), colour in zip(languages, LANGUAGE_COLOURS):
        end = x + (right - left) * share / whole
        steps = [x + (end - 7 - x) * step / 12 for step in range(13)]
        shape = "M" + "L".join(f"{at:.1f} {top(at):.1f}" for at in steps)
        shape += "L" + "L".join(f"{at:.1f} {top(at) + 34:.1f}" for at in reversed(steps)) + "z"
        fits = end - x > 62
        body.append(f'<path d="{shape}" fill="{colour}" stroke="{colour}" stroke-width="3" stroke-linejoin="round"/>')
        if fits:
            body.append(text(x + 12, top(x + 30) + 27, f"{share}%", 28, "#1d0724", "display"))
        label = name if fits else f"{name} {share}%"
        fields.append([x + 2, label, len(label) * 12.4 + (0 if fits else 20), None if fits else colour])
        x = end
    # Names start under their own strip, unless that would push them into each other or off the edge.
    for index in range(1, len(fields)):
        fields[index][0] = max(fields[index][0], fields[index - 1][0] + fields[index - 1][2] + 14)
    limit = right + 14
    for field in reversed(fields):
        field[0] = min(field[0], limit - field[2])
        limit = field[0] - 14
    for at, label, _, dot in fields:
        if dot:  # A thin strip needs its colour next to its name.
            body.append(f'<circle cx="{at + 7:.1f}" cy="642" r="7" fill="{dot}"/>')
            at += 20
        body.append(text(at, 650, label, 23, "#fff"))
    return "".join(body)
 
 
def draw_year(calendar, languages):
    """The sun comes up over six months. Every ray is a day, and its length is that day's work."""
    months = last_months(calendar)
    days = [day for _, month in months for day in month]
    counts = [day["contributionCount"] for day in days]
    most, busy = max(counts), sum(1 for count in counts if count)
    # The newest month gets its full width on the dial, and the beam stops at today.
    newest_month = months[-1][0]
    ahead = ((newest_month + timedelta(days=32)).replace(day=1) - date.fromisoformat(days[-1]["date"])).days - 1
    turn = (FAN[0] - FAN[1]) / (len(days) + ahead)
    today = FAN[0] - len(days) * turn
    hold = LOOP * SWEEP / 100  # The picture opens on the newest month.
 
    def angle(index):
        return FAN[0] - index * turn
 
    def reach(count):
        return 16 + (RAY_ROOM - 16) * count / most
 
    body = [
        f'<radialGradient id="halo" gradientUnits="userSpaceOnUse" cx="{SUN_X}" cy="{SUN_Y}" r="400">'
        '<stop offset=".42" stop-color="#ffe08a" stop-opacity=".85"/>'
        '<stop offset=".62" stop-color="#ffb35c" stop-opacity=".38"/>'
        '<stop offset="1" stop-color="#ff9a5a" stop-opacity="0"/></radialGradient>'
        f'<radialGradient id="disc" gradientUnits="userSpaceOnUse" cx="{SUN_X}" cy="{SUN_Y - 50}" r="236">'
        '<stop offset=".3" stop-color="#ffe9a3"/><stop offset="1" stop-color="#ffc23a"/></radialGradient>'
        f'<radialGradient id="beam" gradientUnits="userSpaceOnUse" cx="{SUN_X}" cy="{SUN_Y}" r="{RIM[0]}">'
        '<stop offset=".5" stop-color="#fff"/><stop offset="1" stop-color="#fff0b8" stop-opacity=".35"/>'
        '</radialGradient>'
        '<radialGradient id="spark"><stop stop-color="#fff"/>'
        '<stop offset=".3" stop-color="#fff3c4" stop-opacity=".75"/>'
        '<stop offset="1" stop-color="#ffd873" stop-opacity="0"/></radialGradient>'
        f'<radialGradient id="far" gradientUnits="userSpaceOnUse" cx="{SUN_X}" cy="{SUN_Y}" r="430">'
        '<stop offset=".12" stop-color="#f0785f"/><stop offset=".5" stop-color="#b8436a"/>'
        '<stop offset="1" stop-color="#7c2660"/></radialGradient>'
        '<linearGradient id="near" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#6b1f58"/>'
        '<stop offset="1" stop-color="#4a1448"/></linearGradient>',
        f'<circle class="glow" cx="{SUN_X}" cy="{SUN_Y}" r="400" fill="url(#halo)"/>',
    ]
 
    # Clouds, behind everything the chart says.
    for x, y, scale, seconds in ((-30, 250, 1, 34), (640, 205, .8, 28), (690, 408, .7, 40), (6, 392, .75, 31)):
        body.append(
            f'<g transform="translate({x} {y}) scale({scale})">'
            f'<path class="cloud" style="animation-duration:{seconds}s" '
            'd="M8 24H210a9 9 0 0 0 0-18H168a22 22 0 0 0-40-12a30 30 0 0 0-56 6H50a9 9 0 0 0-4 6H8a9 9 0 0 0 0 18z" '
            'fill="#ffd9b0" opacity=".2"/></g>'
        )
 
    # Two far-off birds, crossing behind the dial.
    for x, y, scale, wait in ((0, 214, 1, 0), (-42, 238, .72, .3)):
        body.append(
            f'<g class="bird"><g transform="translate({x} {y}) scale({scale})">'
            f'<path class="wing" style="animation-delay:-{wait}s" d="M-19 -8Q-9 -12 0 0Q9 -12 19 -8Q9 -6 0 5Q-9 -6 '
            f'-19 -8z" fill="{PLUM}"/></g></g>'
        )
 
    # The dial, one plate a month. The month the beam is in lights up.
    lit, readouts, css, first_day = [], [], "", 0
    name_size = min(74, *(int(252 / display_width(f"{first:%B}", 1)) for first, _ in months))
    for index, (first, month) in enumerate(months):
        start, end = angle(first_day), angle(first_day + len(month) + (ahead if first == newest_month else 0))
        begin, finish = (SWEEP * at / len(days) for at in (first_day, first_day + len(month)))
        newest = index == len(months) - 1
        finish = 100 if newest else finish
        group = f'<g class="month m{index}{" last" if newest else ""}">'
        middle = (start + end) / 2
        x, y = around((RIM[0] + RIM[1]) / 2 - 11, middle)
        plate = sector(*RIM, start - .45, end + .45)
        name = f'transform="rotate({90 - middle:.1f} {x:.1f} {y:.1f})"'
        body.append(
            f'<path d="{plate}" fill="#4a1448"/>'
            + text(x, y, f"{first:%b}", 32, CREAM, "display", "middle", name)
        )
        if not newest:
            (a, b), (c, d) = around(RAY_FROM + 4, end), around(RIM[0] - 5, end)
            body.append(path(f"M{a:.1f} {b:.1f}L{c:.1f} {d:.1f}", CREAM, 1.5, 'opacity=".4"'))
        lit.append(
            f'{group}<path d="{sector(RAY_FROM - 6, RIM[0], start, end)}" fill="#fff2c0" opacity=".17"/>'
            f'<path d="{plate}" fill="{SUN}"/>'
            + text(x, y, f"{first:%b}", 32, PLUM, "display", "middle", name) + "</g>"
        )
 
        total = sum(day["contributionCount"] for day in month)
        best = max(month, key=lambda day: day["contributionCount"])
        note = (
            f"Busiest: {short_date(date.fromisoformat(best['date']))}, with {best['contributionCount']:,}"
            if total else "A quiet month"
        )
        number, word = f"{total:,}", "contribution" + ("" if total == 1 else "s")
        left = SUN_X - (display_width(number, 72) + 12 + len(word) * 13.6) / 2
        readouts.append(
            group + text(SUN_X, 368, f"{first:%B}", name_size, PLUM, "display", "middle")
            + text(left, 446, number, 72, "#8a1f4f", "display")
            + text(left + display_width(number, 72) + 12, 446, word, 27, PLUM)
            + text(SUN_X, 486, note, 24, PLUM, anchor="middle") + "</g>"
        )
        css += (
            f"@keyframes m{index}{{0%,{max(begin - .01, 0):.2f}%{{opacity:0}}"
            f"{begin + .3:.2f}%,{finish - .3:.2f}%{{opacity:1}}"
            f"{finish:.2f}%,100%{{opacity:0}}}}.m{index}{{animation:m{index} {LOOP}s linear {-hold:.2f}s infinite}}"
        )
        first_day += len(month)
    body += lit
 
    if most:
        step = round_step(most)
        ring = RAY_FROM + reach(step)
        (a, b), (c, d) = around(ring, FAN[0]), around(ring, FAN[1])
        body.append(path(
            f"M{a:.1f} {b:.1f}A{ring:.1f} {ring:.1f} 0 0 1 "
            f"{c:.1f} {d:.1f}", CREAM, 2.5, 'stroke-dasharray="1 9" opacity=".9"'
        ))
        body.append(path("M744 40H810", CREAM, 4, 'stroke-dasharray="1 9"'))
        body.append(text(812, 74, f"{step:,} in a day", 23, "#fff", anchor="end"))
 
    # The beam: a bright edge with its light trailing behind it.
    trail = "".join(
        f'<path d="{sector(SUN_R - 4, RIM[0], min(today + width, FAN[0]), today)}" fill="url(#beam)" '
        f'opacity="{light}"/>'
        for width, light in ((17, .1), (12, .12), (7.5, .16), (4, .24), (1.4, .6))
    )
    body.append(f'<g class="beam">{trail}</g>')
    css += (
        f"@keyframes beam{{0%{{transform:rotate({today - FAN[0]:.1f}deg);opacity:0}}2%,96%{{opacity:1}}"
        f"{SWEEP}%{{transform:none}}100%{{transform:none;opacity:0}}}}"
        f".beam{{transform-origin:{SUN_X}px {SUN_Y}px;animation:beam {LOOP}s linear {-hold:.2f}s infinite}}"
    )
 
    # Every day. Quiet ones are ticks, the rest are rays that flare as the beam passes.
    ticks, rays = "", []
    slim = min(turn * .84, 1.2)
    tip = 5.2 if busy < 60 else 3.4
    for index, count in enumerate(counts):
        middle = angle(index + .5)
        if not count:
            (a, b), (c, d) = around(RAY_FROM, middle), around(RAY_FROM + 8, middle)
            ticks += f"M{a:.1f} {b:.1f}L{c:.1f} {d:.1f}"
            continue
        length = reach(count)
        colour = "#ffe27a" if count / most < .34 else "#fff0b0" if count / most < .67 else "#ffffff"
        x, y = around(RAY_FROM + length, middle)
        delay = LOOP * (SWEEP * (index + .5) / len(days) / 100 - 1) - hold
        shape = sector(RAY_FROM - 4, round(RAY_FROM + length, 1), middle + slim / 2, middle - slim / 2)
        rays.append(
            f'<g class="ray" style="animation-delay:{delay:.2f}s"><path d="{shape}" fill="{colour}"/>'
            f'<circle class="flare" style="animation-delay:{delay:.2f}s" cx="{x:.1f}" cy="{y:.1f}" '
            f'r="{tip * 3.2:.1f}" fill="url(#spark)" opacity=".5"/>'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{tip}" fill="{colour}"/></g>'
        )
    body.append(path(ticks, CREAM, 1.7, 'opacity=".62"') + "".join(rays))
    css += (
        f".ray{{transform-origin:{SUN_X}px {SUN_Y}px;animation:ray {LOOP}s ease-out infinite}}"
        "@keyframes ray{0%{transform:none}.9%{transform:scale(1.05)}2.6%{transform:scale(.99)}4%,100%{transform:none}}"
        f".flare{{transform-box:fill-box;transform-origin:center;animation:flare {LOOP}s ease-out infinite}}"
        "@keyframes flare{0%{transform:none;opacity:.5}1%{transform:scale(2.6);opacity:1}"
        "7%,100%{transform:none;opacity:.5}}"
    )
 
    body.append(
        f'<circle class="breath" cx="{SUN_X}" cy="{SUN_Y}" r="{SUN_R}" fill="{SUN}" opacity=".45"/>'
        f'<circle cx="{SUN_X}" cy="{SUN_Y}" r="{SUN_R}" fill="url(#disc)"/>'
    )
    body += readouts
 
    names = ", ".join(f"{name} {share}%" for name, share in languages)
    foot = 0 if names else -96  # With no languages the land is shallower.
    # The land. The far hills hide the ends of the fan.
    body.append(hill(
        [(0, 418), (70, 432), (150, 446), (235, 470), (330, 503), (430, 512),
         (520, 503), (610, 474), (690, 449), (765, 438), (840, 414)],
        650 + foot, "url(#far)", "#ffd08a",
    ))
    dice, trees = random.Random(5), ""
    for x, y in (
        (46, 468), (60, 467), (73, 466), (88, 466), (118, 469), (131, 472), (664, 489),
        (712, 482), (726, 481), (739, 480), (754, 480), (768, 481), (798, 484),
    ):
        tall = dice.uniform(24, 46)
        trees += (
            f"M{x} {y + 8 - tall:.0f}q7 {tall * .55:.0f} 5.5 {tall:.0f}"
            f"h-11q-1.5 {-tall * .45:.0f} 5.5 {-tall:.0f}z"
        )
    body.append(f'<path d="{trees}" fill="#571a50"/>')
    body.append(hill(
        [(0, 474), (90, 466), (190, 488), (300, 522), (400, 530), (520, 520), (640, 494), (740, 480), (840, 492)],
        650 + foot, "url(#near)", "#ff9a6a",
    ))
    body.append(hill(
        [(0, 520), (110, 516), (240, 530), (420, 540), (600, 532), (730, 520), (840, 528)], 686 + foot, PLUM, "#b8447a",
    ))
    if names:
        body.append(draw_languages(languages))
 
    # A bank of cloud, so the land sinks into the sky of the next panel.
    banks = (("#a8386c", 677, 694, 19), ("#e8685f", 684, 697, 14), (SKY_FOOT, 692, 704, 10))
    for depth, (fill, top, end, seconds) in enumerate(banks):
        dice, puffs, x = random.Random(depth + 3), "", -80
        while x < 920:
            width = dice.choice((38, 54, 72, 96))
            puffs += f"a{width * .56:.0f} {width * dice.uniform(.3, .44):.0f} 0 0 1 {width} 0"
            x += width
        body.append(
            f'<g class="mist" style="animation-duration:{seconds}s">'
            f'<path d="M-80 {top + foot}{puffs}V{end + foot}H-80z" fill="{fill}"/></g>'
        )
 
    total = calendar["totalContributions"]
    body.append(text(28, 78, f"{total:,}", 76, "#fff", "display"))
    body.append(text(30, 107, "contributions", 23, "#fff"))
    body.append(text(30, 133, "in the past year", 23, "#fff"))
 
    summary = ", ".join(f"{first:%B} {sum(day['contributionCount'] for day in month)}" for first, month in months)
    save(
        "year", 840, 700 + foot,
        f"{plural(total, 'contribution')} in the past year. {summary}." + (f" Languages: {names}" if names else ""),
        "".join(body),
        css + ".month{opacity:0}@media(prefers-reduced-motion:reduce){.last{opacity:1}.bird{display:none}}"
        f"@keyframes breath{{50%{{transform:scale(1.045)}}}}.breath{{transform-origin:{SUN_X}px "
        f"{SUN_Y}px;animation:breath 4s ease-in-out infinite}}"
        "@keyframes glow{50%{opacity:.72}}.glow{animation:glow 6s ease-in-out infinite}"
        "@keyframes cloud{50%{transform:translateX(46px)}}.cloud{animation:cloud 30s ease-in-out infinite}"
        "@keyframes mist{50%{transform:translateX(-56px)}}.mist{animation:mist 12s ease-in-out infinite}"
        "@keyframes bird{0%{transform:translate(-40px,30px)}100%{transform:translate(940px,-70px)}}"
        ".bird{animation:bird 38s linear -5s infinite}"
        "@keyframes wing{50%{transform:scaleY(.35)}}"
        ".wing{transform-box:fill-box;transform-origin:center;animation:wing .8s ease-in-out infinite}",
    )
 
 
def draw_months(calendar):
    """Six cards, dark to dawn. Each is its own image, so each can link to its month."""
    months = last_months(calendar)
    most = max(day["contributionCount"] for _, month in months for day in month)
    skies = (
        ("#241046", "#4a1a63"), ("#30114d", "#5c1d66"), ("#3e1350", "#702164"),
        ("#4b1550", "#83265f"), ("#58174d", "#942d59"), ("#651a49", "#a33552"),
    )[-len(months):]
    for index, ((first, month), (high, low)) in enumerate(zip(months, skies)):
        total = sum(day["contributionCount"] for day in month)
        active = sum(1 for day in month if day["contributionCount"])
        body = [
            f'<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{high}"/>'
            f'<stop offset="1" stop-color="{low}"/></linearGradient>',
            rect(0, 0, 276, 236, "url(#sky)"),
            hill([(0, 214), (70, 206), (150, 217), (220, 206), (276, 212)], 236, PLUM, "", 'opacity=".55"'),
        ]
        name = f"{first:%B}"
        body.append(text(18, 60, name, min(60, int(240 / display_width(name, 1))), CREAM, "display"))
 
        # The calendar, weeks from Sunday. Days still to come are pinpricks.
        offset = month[0]["weekday"] - (date.fromisoformat(month[0]["date"]).day - 1)
        seen = {date.fromisoformat(day["date"]).day: day["contributionCount"] for day in month}
        length = ((first + timedelta(days=32)).replace(day=1) - first).days
        for number in range(1, length + 1):
            place = number - 1 + offset % 7
            x, y = 27 + place % 7 * 19, 91 + place // 7 * 19
            count = seen.get(number)
            if count is None:
                body.append(f'<circle cx="{x}" cy="{y}" r="2" fill="{ROSE}" opacity=".5"/>')
            elif not count:
                body.append(f'<circle cx="{x}" cy="{y}" r="6" fill="{ROSE}" opacity=".24"/>')
            else:
                share = count / most
                colour = "#ff8a5c" if share < .34 else "#ffbe45" if share < .67 else "#fff0b0"
                body.append(
                    f'<circle class="day" style="animation-delay:{number * .09 + index * .5 - 9:.2f}s" cx="{x}" '
                    f'cy="{y}" r="8.6" fill="{colour}"/>'
                )
 
        # The month's own sun, up only if there was work.
        number = f"{total:,}"
        size = max(44, min(66, int(76 / display_width(number, 1))))
        if total:
            body.append(
                f'<circle class="halo" style="animation-delay:{index * .5 - 9:.1f}s" cx="209" cy="128" r="48" '
                f'fill="{SUN}" opacity=".3"/>'
                f'<circle cx="209" cy="128" r="48" fill="{SUN}"/>'
            )
        else:
            body.append(
                f'<circle cx="209" cy="128" r="46" fill="none" stroke="{ROSE}" stroke-width="3" '
                'stroke-dasharray="1 9" stroke-linecap="round"/>'
            )
        body.append(text(209, 128 + size * .36, number, size, PLUM if total else CREAM, "display", "middle"))
        note = f"on {plural(active, 'day')}" if total else "all quiet"
        body.append(text(209, 205, note, 22, "#fff", anchor="middle"))
        save(
            f"month-{index + 1}", 276, 236,
            f"{first:%B %Y}: {plural(total, 'contribution')} on {plural(active, 'active day')}", "".join(body),
            "@keyframes day{0%,12%,100%{transform:none}5%{transform:scale(1.28)}}"
            ".day{transform-box:fill-box;transform-origin:center;animation:day 9s ease-in-out infinite}"
            "@keyframes halo{0%,40%,100%{transform:none}18%{transform:scale(1.17)}}"
            ".halo{transform-box:fill-box;transform-origin:center;animation:halo 9s ease-in-out infinite}",
        )
 
 
def draw_contact(note):
    """Morning. A balloon goes up, and a paper plane carries the message."""
    route = "M-60 300C100 220 250 330 420 284S670 270 900 60"
    plane = (
        f'<path d="M-30 -20L34 0 -30 20 -18 0z" fill="{ICE}" stroke="#2a1038" stroke-width="3" '
        'stroke-linejoin="round"/>'
        '<path d="M-18 0H34" stroke="#2a1038" stroke-width="3"/>'
    )
    lines = balance(note, 470, lambda line: len(line) * 13.2)
    spots = ((60, 356), (82, 352), (100, 350), (700, 338), (722, 342), (770, 344))
    trees = "".join(f'<path d="M{x} {y}l9 -34 9 34z" fill="#3b1a52"/>' for x, y in spots)
    body = (
        '<circle cx="640" cy="300" r="150" fill="#fff0b8" opacity=".7"/>'
        '<circle cx="640" cy="300" r="104" fill="#fff7dc"/>'
        '<path d="M0 330Q150 262 330 318T640 300T840 290V460H0z" fill="#d9506c"/>'
        '<path d="M0 372Q180 316 400 366T840 334V460H0z" fill="#93387f"/>' + trees
        + '<path d="M0 408Q240 356 480 400T840 380V460H0z" fill="#3b1a52"/>'
        + text(36, 96, "Got a data problem?", 86, "#2a1038", "display")
        + text(39, 146, "Email me and tell me about it.", 27, "#2a1038")
        + "".join(text(39, 184 + row * 32, line, 25, "#5a1f3d") for row, line in enumerate(lines))
        + path(route, "#2a1038", 3, 'stroke-dasharray="1 12" opacity=".5"')
        + f'<g class="traveller">{plane}<animateMotion dur="9s" repeatCount="indefinite" rotate="auto" '
        f'path="{route}"/></g>'
        # Without motion, the plane waits on its route.
        + f'<g class="parked" transform="translate(330 299)">{plane}</g>'
        + f'<g transform="translate(20 34)"><g class="balloon">'
        '<path d="M700 214l14 26h32l14 -26z" fill="#2a1038" opacity=".25"/>'
        f'<path d="M730 60c-44 0 -70 32 -70 68 0 38 34 66 56 88h28c22 -22 56 -50 56 -88 0 -36 -26 -68 -70 -68z" '
        f'fill="{CORAL}"/>'
        f'<path d="M730 60c-22 0 -34 32 -34 68 0 38 14 66 24 88h20c10 -22 24 -50 24 -88 0 -36 -12 -68 -34 -68z" '
        f'fill="{ICE}"/>'
        f'<path d="M730 60c-7 0 -12 32 -12 68 0 38 4 66 8 88h8c4 -22 8 -50 8 -88 0 -36 -5 -68 -12 -68z" '
        f'fill="{VIOLET}"/>'
        f'{path("M717 216l3 26M743 216l-3 26", "#2a1038", 2)}{rect(714, 242, 32, 24, "#7a2f1d", 5)}</g></g>'
        + text(36, 440, "This page rebuilds itself every hour.", 24, "#f7d9e6")
    )
    save("contact", 840, 460, f"Got a data problem? Email me. {note}", body,
         "@keyframes balloon{50%{transform:translateY(-14px)}}.balloon{animation:balloon 7s ease-in-out infinite}"
         ".parked{display:none}@media(prefers-reduced-motion:reduce){.parked{display:inline}}")
 
 
# ---------------------------------------------------------------- README
 
def short_date(day, year=False):
    return f"{day.day} {day:%b}" + (f" {day.year}" if year else "")
 
 
def month_link(first, days):
    return f"https://github.com/{USERNAME}?tab=overview&from={first}&to={days[-1]['date']}"
 
 
def poster(rows, links, labels):
    """All panels in one line: a space between two of them would show as a gap."""
    page = []
    for row in rows:
        for image in row:
            picture = (
                f'<img src="assets/{image}.svg" width="{100 / len(row):.6g}%" align="top" '
                f'alt="{escape(labels[image])}"/>'
            )
            page.append(f'<a href="{escape(links[image])}">{picture}</a>' if image in links else picture)
    return '<p align="center">' + "".join(page) + "</p>"
 
 
def pairs(images, size):
    return [tuple(images[start:start + size]) for start in range(0, len(images), size)]
 
 
def article_panels():
    """Draw the latest articles. If Medium is blocked, use the last list it gave, if any."""
    try:
        articles = [
            (short_title(title), link, day.isoformat(), topics)
            for title, link, day, topics in fetch_articles()
        ]
        ARTICLES.write_text(json.dumps(articles, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception as error:
        print(f"::warning::Medium articles not refreshed: {error}")
        if not ARTICLES.exists():
            return {}
        articles = json.loads(ARTICLES.read_text(encoding="utf-8"))
    draw_articles([(title, link, date.fromisoformat(day), topics) for title, link, day, topics in articles])
    return {f"article-{index}": link for index, (_, link, *_) in enumerate(articles, 1)}
 
 
def update_readme(blocks):
    content, missing = README.read_text(encoding="utf-8"), []
    for name, block in blocks.items():
        # Never reads past the start of another block, even if an end marker is lost.
        content, found = re.subn(
            rf"(<!-- live:{name} -->)(?:(?!<!-- live:).)*?(<!-- /live -->)",
            lambda match, block=block: f"{match[1]}\n{block}\n{match[2]}",
            content, flags=re.S,
        )
        if not found:
            missing.append(name)
    if missing:
        print(f"::warning::README.md has no complete live block for: {', '.join(missing)}")
    README.write_text(content, encoding="utf-8")
 
 
def main():
    ASSETS.mkdir(exist_ok=True)
    site, about, projects, beyond, credentials, experience = (
        fetch_content(name)
        for name in ("site", "about", "projects", "beyond", "credentials", "experience")
    )
    github = fetch_github()
 
    job = experience["roles"][0]
    # One more on every 9 February.
    years = TODAY.year - CAREER_START.year - ((TODAY.month, TODAY.day) < (CAREER_START.month, CAREER_START.day))
    communities = beyond["communities"]
    achievements = beyond["achievements"]
    certifications = credentials["certifications"]
    case_studies = [case for case in projects["caseStudies"] if case.get("result")]
    skills = [item["name"] for group in about["skills"]["groups"] for item in group["items"]]
    # Stop here, with the last good page still up, rather than publish empty cards.
    for kind, items in (
        ("communities", communities), ("achievements", achievements),
        ("certifications", certifications), ("case studies with a result", case_studies),
        ("skills", skills),
    ):
        if not items:
            raise ValueError(f"The portfolio lists no {kind}")
    cases = {case.get("scene"): case for case in case_studies}
    results = [
        (case["result"]["value"], case["result"]["label"].split(",")[0])
        for case in case_studies
    ][:6]
    facts = [
        (f"{years}+", "years of experience"),
        (str(len(communities)), "communities led"),
        (str(len(certifications)), "certifications"),
    ]
    name = f"{site['firstName'].removeprefix('Er. ')} {site['lastName']}"
    availability = site["contact"]["note"].split(".")[0]
    calendar = github["contributionsCollection"]["contributionCalendar"]
    tools = [skill for skill in ("Microsoft Fabric", "Power BI", "Tableau", "Databricks", "Python") if skill in skills]
 
    sizes = defaultdict(int)
    for repo in github["repositories"]["nodes"]:
        for edge in (repo["languages"] or {"edges": []})["edges"]:
            if edge["node"]["name"] not in HIDDEN_LANGUAGES:
                sizes[edge["node"]["name"]] += edge["size"]
    whole = sum(sizes.values()) or 1
    languages = [
        (name, round(size / whole * 100))
        for name, size in sorted(sizes.items(), key=lambda item: -item[1])[:4]
        if size / whole >= .01
    ]
 
    draw_hero(
        site["firstName"].removeprefix("Er. "), site["lastName"], job["role"],
        [f"{a['title']}, {a['issuer']}" if a["issuer"] not in a["title"] else f"{a['title']}, {a['period']}"
         for a in achievements[:2]] + [f"{value} {label}" for value, label in results[:2]],
        facts, [TECHNOLOGIES[name][1] for name in list(TECHNOLOGIES)[1:6]], site["location"].split(",")[0],
    )
    draw_links(LINK_LABELS)
    draw_skills(skills)
    draw_title("results", "What did my clients get?", "Measured results from client work")
    draw_results(results)
    draw_title("projects", "Late alerts. Split data. Missed demand.", "Projects I built to fix them")
    draw_projects(cases)
    draw_title(
        "communities", "Learning AI alone is hard.",
        f"Come to a meetup. I lead {plural(len(communities), 'data and AI community')}.",
    )
    draw_communities(communities)
    draw_title(
        "certifications", "I teach it. I sit the exams too.",
        f"{plural(len(certifications), 'certification')}, and a classroom at BITS Pilani",
    )
    draw_certifications(certifications, name)
    draw_recognition(achievements)
    articles = article_panels()
    # Without a list of articles, the title still links to Medium.
    draw_title("articles", "What can that new AI model do?", "I write about it on Medium")
    draw_title(
        "year", "My last six months, as a sunrise.",
        f"Every ray is one day on GitHub. Updated {short_date(TODAY, True)}.",
    )
    draw_year(calendar, languages)
    draw_months(calendar)
    draw_contact(availability)
 
    months = last_months(calendar)
    scenes = [scene for scene in ("datapilot", "merge", "latency", "forecast") if f"project-{scene}" in PANELS]
    rows = [
        ("hero",), tuple(f"btn-{link}" for link in LINK_LABELS), ("skills",),
        ("title-results",), ("results",),
        ("title-projects",), *((f"project-{scene}",) for scene in scenes),
        ("title-communities",), *pairs([f"community-{n}" for n in range(1, len(communities) + 1)], 2),
        ("title-certifications",), ("certifications",), ("recognition",),
        ("title-articles",), *pairs(list(articles)[:1], 1), *pairs(list(articles)[1:], 2),
        ("title-year",), ("year",), *pairs([f"month-{n}" for n in range(1, len(months) + 1)], 3), ("contact",),
    ]
    compose(rows)
 
    email = f"mailto:{site['email']}"
    # Found by address, so a new label in the portfolio changes nothing here.
    linkedin, medium, tableau = (
        next((item["url"] for item in site["socials"] if host in item["url"]), SITE)
        for host in ("linkedin.com", "medium.com", "public.tableau.com")
    )
    links = {
        "hero": SITE, "btn-portfolio": SITE, "btn-linkedin": linkedin, "btn-medium": medium,
        "btn-tableau": tableau, "btn-email": email, "contact": email,
        "title-articles": medium, "certifications": f"{SITE}credentials", "project-datapilot": DATAPILOT,
        **{f"project-{scene}": PROJECTS_PAGE for scene in scenes[1:]},
        **{f"community-{n}": community["url"] for n, community in enumerate(communities, 1)},
        **{f"month-{n}": month_link(*month) for n, month in enumerate(months, 1)},
        **articles,
    }
    labels = {image: panel[2] for image, panel in PANELS.items()}
 
    update_readme({
        "poster": poster(rows, links, labels),
        "about": (
            f"# {name}, {job['role']}\n\n"
            f"I'm a **{job['role']}** at **{job['company'].removesuffix(' Pvt. Ltd.')}**, {site['location']}. "
            f"{site['tagline']}\n\n"
            f"I work with {', '.join(tools)} and AI agents. {availability}: [email me]({email})."
        ),
        "stories": "\n".join([
            "- **[DataPilot]({})**, my own project: an AI data analyst that runs locally on Apple Silicon "
            "Macs. It writes and validates the SQL, runs the analysis and checks its answer against "
            "the evidence.".format(DATAPILOT),
            *(
                "- **{title}** ({company}, {year}): {problem} **After:** {after}. **Result:** {result[value]} "
                "{result[label]}.".format(**case)
                for case in case_studies
            ),
        ]),
        "updated": f"<sub>Last refreshed on {short_date(TODAY, True)}.</sub>",
    })
    print(f"Rebuilt the profile: {len(PANELS)} panels, {len(communities)} communities, {len(languages)} languages.")
 
 
if __name__ == "__main__":
    main()
 
