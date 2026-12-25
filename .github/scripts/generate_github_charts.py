"""Rebuild the animated profile images and the live parts of README.md.
 
Sources, read fresh on every run:
  - the devanshu-portfolio repo: role, results, projects, skills, communities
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
PORTFOLIO = f"https://raw.githubusercontent.com/{USERNAME}/devanshu-portfolio/main/"
PROJECTS_PAGE = "https://www.devanshutayal.com/projects"
MEDIUM_FEED = "https://medium.com/feed/@Er.Devanshu"
FONT_CDN = "https://cdn.jsdelivr.net/npm/@fontsource/"
# Later versions dropped the Microsoft and Power BI logos.
ICON_CDN = "https://cdn.jsdelivr.net/npm/simple-icons@11.0.0/icons/"
 
ASSETS = Path("assets")
README = Path("README.md")
 
# Two 49% cards and the gap between them are as wide as one 98% card.
WIDE, HALF = "98%", "49%"
 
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
    with urllib.request.urlopen(request, timeout=45) as response:
        return response.read()
 
 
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
        DISPLAY_WIDTHS[ord(c) - 32] if 32 <= ord(c) < 127 else 450 for c in content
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
 
 
def save(name, width, height, label, body, css=""):
    characters = "".join(sorted(set(unescape(re.sub(r"<[^>]+>", "", body)))))
    faces = "".join(
        f"@font-face{{font-family:profile-{font};"
        f"src:url(data:font/woff2;base64,{font_data(font, characters)})}}"
        f".{font}{{font-family:profile-{font},{fallback}}}"
        for font, (_, fallback) in FONT_FILES.items()
        if f'class="{font}"' in body
    )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(label)}">'
        f"<style>{faces}{css}"
        "@media(prefers-reduced-motion:reduce){*{animation:none!important}"
        ".traveller{display:none}}</style>"
        f'<clipPath id="card"><rect width="{width}" height="{height}" rx="18"/></clipPath>'
        f'<g clip-path="url(#card)">{body}</g></svg>'
    )
    (ASSETS / name).write_text(svg, encoding="utf-8")
 
 
def stars(width, height, count, seed):
    """A quiet sky. A few of the stars twinkle."""
    dice, body = random.Random(seed), []
    for index in range(count):
        twinkle = f'class="star" style="animation-delay:{-dice.uniform(0, 4):.1f}s"' if index % 4 == 0 else ""
        body.append(
            f'<circle cx="{dice.uniform(0, width):.0f}" cy="{dice.uniform(0, height):.0f}" '
            f'r="{dice.uniform(.7, 2):.1f}" fill="{ICE}" opacity="{dice.uniform(.25, .8):.2f}" {twinkle}/>'
        )
    return "".join(body)
 
 
STAR_CSS = "@keyframes star{50%{opacity:.08}}.star{animation:star 4s ease-in-out infinite}"
 
 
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
 
 
def draw_hero(first, last, role, lines, facts, logos, place):
    """A question breaks up into loose data points, and they become the name."""
    first, last = first.upper(), last.upper()
    planet, planet_css = globe(634, 226, 164, logos, place)
    body = [
        rect(0, 0, 840, 530, NIGHT), stars(840, 450, 90, 3), planet,
        '<pattern id="points" width="5" height="5" patternUnits="userSpaceOnUse">'
        f'<circle cx="2.5" cy="2.5" r="1.7" fill="{ICE}"/></pattern>',
    ]
 
    # The page opens with a question, and the answer is the name.
    for kind in ("question", "crumble"):
        body.append(f'<g class="{kind}">' + "".join(
            text(42, 126 + row * 84, line, 74, "url(#points)" if kind == "crumble" else SUN if row == 2 else ICE, "display")
            for row, line in enumerate(("Who turns", "messy data", "into answers?"))
        ) + "</g>")
 
    body.append(f'<g class="hello">{text(46, 66, "Hi, I\'m", 38, ICE, "display")}</g>')
 
    # A fixed seed keeps the file identical between runs.
    dice = random.Random(8)
    name_width = max(display_width(first, 118), display_width(last, 118))
    for index in range(190):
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
            + text(46, 379, line, 20, MUTED) + "</g>"
        )
    body.append(f'<g class="hello">{text(46, 347, role, 26, ICE)}</g>')
 
    # Live facts along the bottom.
    body.append(rect(0, 450, 840, 80, PANEL))
    x = 42
    widths = [display_width(value, 50) + 11 + len(label) * 9.7 for value, label in facts]
    gap = (756 - sum(widths)) / (len(facts) - 1)
    for index, (value, label) in enumerate(facts):
        width = display_width(value, 50)
        body.append(
            f'<g class="fact" style="animation-delay:{.4 + index * .15:.2f}s">'
            + text(x, 507, value, 50, SUN, "display")
            + text(x + width + 11, 504, label, 18, ICE) + "</g>"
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
        + planet_css + STAR_CSS
    )
    label = f"Hi, I'm {first} {last}, {role}. " + ". ".join(lines)
    save("hero.svg", 840, 530, label, "".join(body), css)
 
 
def draw_button(name, label, width, fill, ink):
    save(
        f"btn-{name}.svg", width, 42, label,
        rect(0, 0, width, 42, fill, 21) + text(width / 2, 27, label, 16, ink, anchor="middle"),
    )
 
 
def draw_skills(names):
    """A row of logo tiles and a row of other skills, moving in opposite directions."""
    technologies = [TECHNOLOGIES[name] for name in TECHNOLOGIES if name in names]
    others = [name for name in names if name not in TECHNOLOGIES]
    schemes = ((SUN, NIGHT), (VIOLET, ICE), (MINT, NIGHT), (CORAL, NIGHT))
    body, css = [rect(0, 0, 840, 312, NIGHT), stars(840, 312, 40, 5)], ""
 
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
    # Both ends fade out, so a tile is never cut by the edge of the card.
    body.append(
        f'<linearGradient id="fade"><stop stop-color="{NIGHT}"/>'
        f'<stop offset="1" stop-color="{NIGHT}" stop-opacity="0"/></linearGradient>'
        + rect(0, 0, 90, 312, "url(#fade)") + rect(-840, 0, 90, 312, "url(#fade)", extra='transform="scale(-1 1)"')
    )
 
    save(
        "skills.svg", 840, 312, "Skills: " + ", ".join([label for label, _ in technologies] + others), "".join(body),
        css + STAR_CSS + "@keyframes logo{50%{transform:translateY(-7px)}}.logo{animation:logo 3s ease-in-out infinite}",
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
            body.append(path(f"M36 {top:.0f}H804", "#d79f17", 2))
        for index, (value, _) in enumerate(row):
            left = x = index * column + 36
            if index:
                body.append(path(f"M{index * column:.0f} {top + 36:.0f}V{top + height - 34:.0f}", "#d79f17", 2))
            for character in value:
                width = display_width(character, size)
                if character.isdigit():
                    gap = size * 1.25
                    strip = "".join(
                        text(x + width / 2, base + step * gap, str((int(character) + turn) % 10), size,
                             NIGHT, "display", "middle")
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
                    body.append(text(x, top + base, character, size, NIGHT, "display"))
                x += width
            for number, line in enumerate(labels[index]):
                body.append(text(left + 3, top + base + size * .1 + 30 + number * 28, line, 23, NIGHT))
        top += height
    save(
        "results.svg", 840, round(top), ". ".join(f"{v} {l}" for v, l in results),
        rect(0, 0, 840, top, SUN) + "".join(body), css,
    )
 
 
def project_card(name, title, note, fill, ink, art, css):
    """A wide card: the moving picture on the left, the point of it on the right."""
    body = [rect(0, 0, 840, 300, fill), f'<g transform="translate(14 20)">{art}</g>']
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
    save(f"project-{name}.svg", 840, 300, f"{title}: {note}", "".join(body), css)
 
 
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
        rect(22, 22, 316, 50, NIGHT, 25)
        + text(44, 54, question, 20, ICE)
        + rect(40, 28, 288, 38, NIGHT, extra='class="cover"')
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
        VIOLET, ICE, body,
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
        + f'<path d="M214 144L256 106 294 118 334 78 378 58V122L334 134 294 166 256 142Z" fill="{NIGHT}" opacity=".34"/>'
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
            (ICE, NIGHT, VIOLET), (PANEL, ICE, SUN), (CORAL, NIGHT, NIGHT),
        )[index % 3]
        size, room = (56, 520) if wide else (37, 362)
 
        title = short_title(title)
        limit = 3 if wide else 4
        lines = balance(title, room, lambda line: display_width(line, size))
        if len(lines) > limit:
            lines = lines[:limit]
            lines[-1] += "\u2026"
 
        words = (categories or ["article"])[0].split("-")
        topic = " ".join(word.upper() if word in ACRONYMS else word for word in words)
        topic = topic[0].upper() + topic[1:]
        body = [rect(0, 0, width, height, fill), text(28, 52, topic, 24, accent)]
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
        save(f"article-{index + 1}.svg", width, height, f"{title}, {date_label}", "".join(body), css)
 
 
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
            path("M206 -30V60", fill, 30), path("M206 -30V60", ink, 2, 'stroke-dasharray="5 9" opacity=".6"'),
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
        chip = display_width(scope, 34) + 36
        body.append(rect(362 - chip, 142, chip, 48, NIGHT, 24))
        body.append(text(362 - chip / 2, 178, scope, 34, ICE, "display", "middle"))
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
            f"community-{index + 1}.svg", 412, 436, f"{community['name']}, {community['role']}, {scope}",
            rect(0, 0, 412, 436, NIGHT) + stars(412, 436, 26, index + 20)
            + f'<g class="swing" style="animation-delay:{-index * 1.3:.1f}s">{"".join(body)}</g>',
            "@keyframes swing{0%,100%{transform:rotate(-2deg)}50%{transform:rotate(2deg)}}"
            ".swing{transform-origin:206px -60px;animation:swing 5s ease-in-out infinite}"
            "@keyframes wave{50%{transform:scaleY(.3)}}.wave{animation:wave 1.1s ease-in-out infinite}"
            "@keyframes shine{0%,60%{transform:none}85%,100%{transform:translateX(640px)}}"
            f".shine{{animation:shine 7s {index * .9:.1f}s ease-in-out infinite}}" + STAR_CSS,
        )
 
 
def draw_recognition(achievements):
    height = 32 + 112 * len(achievements)
    body = [rect(0, 0, 840, height, VIOLET)]
    for index, item in enumerate(achievements):
        y = 80 + index * 112
        if index:
            body.append(path(f"M36 {y - 64}H804", "#7c6cf0", 2))
        body.append(text(35, y + 11, item["title"], 56, ICE, "display"))
        body.append(text(804, y - 13, item["issuer"], 25, "#ffdc85", anchor="end"))
        body.append(text(804, y + 19, item["period"], 23, ICE, anchor="end"))
    body.append('<path class="shine" d="M-180 0h110l-90 400h-110z" fill="#fff" opacity=".13"/>')
    save(
        "recognition.svg", 840, height,
        ". ".join(f"{a['title']}, {a['issuer']}, {a['period']}" for a in achievements), "".join(body),
        "@keyframes shine{0%,20%{transform:none}55%,100%{transform:translateX(1140px)}}"
        ".shine{animation:shine 8s ease-in-out infinite}",
    )
 
 
def draw_certifications(certifications):
    """A turning seal for each certification, with the issuer's logo in it."""
    column, per_row = 280, 3
    body, css, y, bottom = [], "", 98, 0
    colours = ((SUN, NIGHT), (MINT, NIGHT), (CORAL, NIGHT))
    for index, item in enumerate(certifications):
        level = index // per_row
        in_row = min(per_row, len(certifications) - level * per_row)
        x = (index % per_row + .5) * 840 / in_row
        if index and index % per_row == 0:
            y += 280
        fill, ink = colours[index % 3]
        teeth = "".join(
            f'<rect x="{x - 52:.1f}" y="{y - 52}" width="104" height="104" rx="10" '
            f'transform="rotate({turn} {x:.1f} {y})"/>' for turn in range(0, 90, 15)
        )
        css += f".seal{index}{{transform-origin:{x:.1f}px {y}px;animation:turn {24 + index * 3}s linear infinite}}"
        body.append(f'<g class="seal{index}" fill="{fill}">{teeth}</g>')
        logo = ISSUER_LOGOS.get(item["issuer"])
        if logo:
            body.append(
                f'<path transform="translate({x - 28.8:.1f} {y - 28.8:.1f}) scale(2.4)" fill="{ink}" d="{icon_path(logo)}"/>'
            )
        short = item["short"]
        for prefix in ("Microsoft ", "Salesforce ", "AWS "):
            short = short.removeprefix(prefix)
        name = item["name"].split(" (")[0].removeprefix("AWS Certified ")
        # An exam code needs its name below. A name needs its issuer.
        coded = any(character.isdigit() for character in short)
        title, detail = (short, name) if coded else (name, item["issuer"])
        size = min(46, 46 * (840 / in_row - 24) / display_width(title, 46))
        body.append(text(x, y + 118, title, round(size, 1), ICE, "display", "middle"))
        details = wrap(detail, lambda line: len(line) * 11.4 <= column - 26)[:2]
        for row, line in enumerate(details):
            body.append(text(x, y + 150 + row * 27, line, 21, MUTED, anchor="middle"))
        bottom = max(bottom, y + 150 + (len(details) - 1) * 27 + 36)
    save(
        "certifications.svg", 840, bottom,
        ". ".join(f"{c['name']}, {c['issuer']}" for c in certifications), rect(0, 0, 840, bottom, PANEL) + "".join(body),
        "@keyframes turn{to{transform:rotate(360deg)}}" + css,
    )
 
 
def draw_contact(note):
    body = [rect(0, 0, 840, 240, SUN)]
    for index in range(5):
        y = 216 + index * 10
        d = f"M-20 {y}C140 {y - 60} 260 {y + 34} 430 {y - 10}S700 {y - 80} 860 {y - 30}"
        body.append(path(d, CORAL, 1.6, 'opacity=".75"'))
        body.append(traveller(d, NIGHT if index % 2 else VIOLET, 8 + index, index * 1.9, 5))
    body.append(text(38, 104, "Got a data problem?", 88, NIGHT, "display"))
    for row, line in enumerate(wrap(f"Email me. {note}", lambda line: len(line) * 12.4 <= 640)[:2]):
        body.append(text(42, 146 + row * 29, line, 22, NIGHT))
    body.append(
        f'<circle cx="752" cy="84" r="46" fill="{NIGHT}"/>'
        f'<g class="arrow">{path("M732 84h38m-13 -13l13 13 -13 13", ICE, 5)}</g>'
    )
    save("contact.svg", 840, 240, f"Email me. {note}", "".join(body),
         "@keyframes arrow{50%{transform:translateX(7px)}}.arrow{animation:arrow 1.6s ease-in-out infinite}")
 
 
def last_months(calendar, count=6):
    """The latest calendar months, each with its days."""
    months = defaultdict(list)
    for week in calendar["weeks"]:
        for day in week["contributionDays"]:
            months[day["date"][:7]].append(day)
    return [(date.fromisoformat(f"{key}-01"), months[key]) for key in sorted(months)[-count:]]
 
 
def plural(count, word):
    return f"{count:,} {word}" + ("" if count == 1 else "s")
 
 
def draw_year(calendar, languages):
    """Six months as a city at night. A drone flies over it and reads out each month."""
    months = last_months(calendar)
    days = [day for _, month in months for day in month]
    offset = days[0]["weekday"]
    place = {day["date"]: ((index + offset) // 7, day["weekday"]) for index, day in enumerate(days)}
    weeks = (len(days) + offset - 1) // 7 + 1
    seconds, most = 26, max([day["contributionCount"] for day in days] + [1])
 
    # The drone lands on the newest month and holds there for the last tenth of the loop.
    flight = 90 / weeks
 
    half_w = 752 / (weeks * 1.55 + 6)
    half_h = half_w * .47
    left, top = 44 + 6.6 * half_w, 196
 
    def spot(week, row):
        return left + (week * 1.55 - row) * half_w, top + (week * .8 + row) * half_h
 
    def tile(x, y, share=.86):
        w, h = half_w * share, half_h * share
        return f"M{x:.1f} {y - h:.1f}l{w:.1f} {h:.1f} {-w:.1f} {h:.1f} {-w:.1f} {-h:.1f}z"
 
    body = [rect(0, 0, 840, 670, NIGHT), stars(840, 300, 80, 11)]
    quiet, towers, css = [], [], ""
    for day in days:
        week, row = place[day["date"]]
        x, y = spot(week, row)
        quiet.append(tile(x, y))
        if day["contributionCount"]:
            towers.append((x, y, week, day["contributionCount"]))
    body.append(f'<path d="{"".join(quiet)}" fill="{PANEL}" stroke="{LINE}" stroke-width="1"/>')
 
    # Each month lights up while the drone is over it.
    labels, readouts = [], []
    for index, (first, month) in enumerate(months):
        begin = place[month[0]["date"]][0] * flight
        end = 100 if index == len(months) - 1 else place[months[index + 1][1][0]["date"]][0] * flight
        tiles = "".join(tile(*spot(*place[day["date"]])) for day in month)
        last = " last" if index == len(months) - 1 else ""
        body.append(f'<path class="month m{index}{last}" d="{tiles}" fill="{VIOLET}"/>')
        middle = place[month[len(month) // 2]["date"]][0]
        x, y = spot(middle, 7.9)
        labels.append(text(x, y + 9, f"{first:%b}", 19, MUTED, anchor="middle"))
        labels.append(f'<g class="month m{index}{last}">{text(x, y + 9, f"{first:%b}", 19, SUN, anchor="middle")}</g>')
 
        total = sum(day["contributionCount"] for day in month)
        busiest = max(month, key=lambda day: day["contributionCount"])
        active = sum(1 for day in month if day["contributionCount"])
        note = (
            f"{plural(active, 'active day')}, {'busiest ' if active > 1 else ''}on "
            f"{short_date(date.fromisoformat(busiest['date']))}"
            if total else "A quiet month"
        )
        readouts.append(
            f'<g class="month m{index}{last}">' + text(44, 440, f"{first:%B}", 78, SUN, "display")
            + text(46, 478, plural(total, "contribution"), 25, ICE) + text(46, 509, note, 19, MUTED) + "</g>"
        )
        css += (
            f"@keyframes m{index}{{0%,{max(begin - .01, 0):.2f}%{{opacity:0}}{begin + .8:.2f}%,{end - .8:.2f}%{{opacity:1}}"
            f"{end:.2f}%,100%{{opacity:0}}}}.m{index}{{animation:m{index} {seconds}s linear infinite}}"
        )
 
    shades = ((MINT, "#1f9c80", "#137060"), (SUN, "#d9971c", "#a96a10"), (CORAL, "#d94f45", "#a5343a"))
    for x, y, week, count in sorted(towers, key=lambda tower: (tower[1], tower[0])):
        height = 16 + count / most * 108
        roof, right, side = shades[0 if count / most < .34 else 1 if count / most < .67 else 2]
        w, h = half_w * .8, half_h * .8
        windows = "".join(
            f'<path d="M{x + w * .25:.1f} {y + h * .75 - level:.1f}l{w * .5:.1f} {-h * .5:.1f}v-5l{-w * .5:.1f} {h * .5:.1f}z"/>'
            for level in range(9, int(height) - 4, 13)
        )
        body.append(
            f'<g class="tower" style="transform-origin:{x:.1f}px {y:.1f}px;'
            f'animation-delay:{(week * flight / 100 - 1) * seconds:.2f}s">'
            f'<path d="M{x - w:.1f} {y:.1f}l{w:.1f} {h:.1f}v{-height:.1f}l{-w:.1f} {-h:.1f}z" fill="{side}"/>'
            f'<path d="M{x + w:.1f} {y:.1f}l{-w:.1f} {h:.1f}v{-height:.1f}l{w:.1f} {-h:.1f}z" fill="{right}"/>'
            f'<path d="M{x:.1f} {y - height - h:.1f}l{w:.1f} {h:.1f} {-w:.1f} {h:.1f} {-w:.1f} {-h:.1f}z" fill="{roof}"/>'
            f'<g class="windows" fill="{ICE}" opacity=".75" '
            f'style="animation-delay:{-count * 1.1 - week * .3:.1f}s">{windows}</g></g>'
        )
    body += labels
 
    # The drone follows the middle of the week, with its light on the ground.
    (x0, y0), (x1, y1) = spot(-.5, 3), spot(weeks - .5, 3)
    css += (
        f"@keyframes route{{0%{{transform:translate({x0:.1f}px,{y0:.1f}px);opacity:0}}1.5%,98.5%{{opacity:1}}"
        f"90%{{transform:translate({x1:.1f}px,{y1:.1f}px)}}100%{{transform:translate({x1:.1f}px,{y1:.1f}px);opacity:0}}}}"
        f".route{{transform:translate({x1:.1f}px,{y1:.1f}px);animation:route {seconds}s linear infinite}}"
    )
    reach = 3.4 * half_w
    body.append(
        '<linearGradient id="beam" x1="0" y1="0" x2="0" y2="1">'
        f'<stop stop-color="{SUN}" stop-opacity=".75"/><stop offset="1" stop-color="{SUN}" stop-opacity=".12"/></linearGradient>'
        f'<g class="route"><path d="M-7 -150L{-reach:.0f} {3 * half_h:.0f}L{reach:.0f} {-3 * half_h:.0f}L7 -150z" fill="url(#beam)"/>'
        f'<g class="hover">{path("M-34 -166H34M-34 -166V-176M34 -166V-176", ICE, 5)}'
        f'{rect(-18, -178, 36, 26, ICE, 11)}<circle cy="-162" r="7" fill="{NIGHT}"/><circle cy="-162" r="3" fill="{SUN}"/>'
        f'<g class="rotor">{path("M-52 -178H-16", MUTED, 4)}</g><g class="rotor">{path("M16 -178H52", MUTED, 4)}</g></g></g>'
    )
    body += readouts
 
    total = calendar["totalContributions"]
    body.append(text(796, 74, f"{total:,}", 60, ICE, "display", "end"))
    body.append(text(
        796, 104, "contributions in the past year", 19, MUTED, anchor="end",
        extra=f'stroke="{NIGHT}" stroke-width="8" paint-order="stroke"',
    ))
 
    # Languages, drawn as one bar with a legend underneath.
    names = ", ".join(f"{name} {share}%" for name, share in languages)
    body.append(rect(0, 540, 840, 130, PANEL))
    body.append(text(44, 577, "Languages in my public repos, without notebooks", 19, MUTED))
    x, legend = 44.0, 44.0
    whole = sum(share for _, share in languages) or 1
    for index, ((name, share), colour) in enumerate(zip(languages, LANGUAGE_COLOURS)):
        width = 752 * share / whole
        body.append(rect(x, 593, width - 4, 16, colour, 4))
        body.append(f'<circle cx="{legend + 7:.0f}" cy="638" r="7" fill="{colour}"/>')
        label = f"{name} {share}%"
        body.append(text(legend + 22, 645, label, 20, ICE))
        legend += 48 + len(label) * 11
        x += width
    body.append(
        f'<clipPath id="bar"><rect x="44" y="593" width="748" height="16" rx="4"/></clipPath>'
        f'<g clip-path="url(#bar)"><rect class="glint" x="-60" y="593" width="60" height="16" fill="#fff" opacity=".45"/></g>'
    )
 
    summary = ", ".join(f"{first:%B} {sum(day['contributionCount'] for day in month)}" for first, month in months)
    label = f"{total} contributions in the past year. {summary}." + (f" Languages: {names}" if names else "")
    # With no languages to show, the picture ends above their panel.
    save(
        "year.svg", 840, 670 if names else 540, label, "".join(body),
        css + STAR_CSS + ".month{opacity:0}@media(prefers-reduced-motion:reduce){.last{opacity:1}}"
        "@keyframes hop{0%{transform:none}1.5%{transform:scaleY(1.45)}3.5%{transform:scaleY(.86)}"
        "5.5%{transform:scaleY(1.08)}7%,100%{transform:none}}"
        f".tower{{animation:hop {seconds}s ease-out infinite}}"
        "@keyframes windows{0%,45%,100%{opacity:.75}50%,90%{opacity:.2}}.windows{animation:windows 5s infinite}"
        "@keyframes hover{50%{transform:translateY(-7px)}}.hover{animation:hover 1.8s ease-in-out infinite}"
        "@keyframes rotor{50%{transform:scaleX(.2)}}"
        ".rotor{transform-box:fill-box;transform-origin:center;animation:rotor .16s linear infinite}"
        "@keyframes glint{60%,100%{transform:translateX(860px)}}.glint{animation:glint 5s ease-in-out infinite}",
    )
 
 
def month_table(calendar):
    """The numbers behind the city, one row a month, each linked to that month on GitHub."""
    rows = []
    for first, month in reversed(last_months(calendar)):
        total = sum(day["contributionCount"] for day in month)
        busiest = max(month, key=lambda day: day["contributionCount"])
        peak = f"{short_date(date.fromisoformat(busiest['date']))} ({busiest['contributionCount']})" if total else "None"
        active = sum(1 for day in month if day["contributionCount"])
        url = f"https://github.com/{USERNAME}?tab=overview&from={first}&to={month[-1]['date']}"
        rows.append(f"| [{first:%B %Y}]({url}) | {total} | {active} | {peak} |")
    return (
        "<details>\n<summary><b>Open the numbers month by month</b></summary>\n\n"
        "| Month | Contributions | Active days | Busiest day |\n| :-- | --: | --: | :-- |\n"
        + "\n".join(rows) + "\n\n</details>"
    )
 
 
# ---------------------------------------------------------------- README
 
def short_date(day, year=False):
    return f"{day.day} {day:%b}" + (f" {day.year}" if year else "")
 
 
def project_blocks(cases):
    rows = [(
        "datapilot", f"https://github.com/{USERNAME}/datapilot-ai-analyst", "DataPilot, an AI data analyst: see the code",
        "**DataPilot, my own project.** An AI data analyst that runs locally on Apple Silicon Macs. It writes and validates the SQL, "
        "runs the analysis and checks its answer against the evidence. "
        f"[Read the code](https://github.com/{USERNAME}/datapilot-ai-analyst).",
        ["Python", "LangGraph", "DuckDB", "Apple MLX"],
    )]
    for scene in ("latency", "merge", "forecast"):
        if scene in cases:
            case = cases[scene]
            rows.append((
                scene, PROJECTS_PAGE, "{title}: {result[value]} {result[label]}".format(**case),
                f"**{case['company']}, {case['year']}.** {case['problem']} **After:** {case['after']}.",
                case["tags"],
            ))
    return "\n\n".join(
        '<p align="center">\n' + card(url, f"project-{name}.svg", label, WIDE) + "\n</p>\n\n"
        + f"{description}<br>\n" + " ".join(f"`{tag}`" for tag in tags)
        for name, url, label, description, tags in rows
    )
 
 
def picture(image, label):
    return f'<p align="center"><img src="assets/{image}" width="{WIDE}" alt="{escape(label)}"/></p>'
 
 
def card(url, image, label, width):
    return (
        f'<a href="{escape(url)}"><img src="assets/{image}" width="{width}" '
        f'alt="{escape(label)}"/></a>'
    )
 
 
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
    start = date.fromisoformat(site["careerStart"])
    years = TODAY.year - start.year - ((TODAY.month, TODAY.day) < (start.month, start.day))
    communities = beyond["communities"]
    achievements = beyond["achievements"]
    certifications = credentials["certifications"]
    case_studies = [case for case in projects["caseStudies"] if case.get("result")]
    # Stop here, with the last good page still up, rather than publish empty cards.
    for kind, items in (
        ("communities", communities), ("achievements", achievements),
        ("certifications", certifications), ("case studies with a result", case_studies),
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
    skills = [item["name"] for group in about["skills"]["groups"] for item in group["items"]]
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
    for button in (
        ("portfolio", "Portfolio", 124, SUN, NIGHT), ("linkedin", "LinkedIn", 116, VIOLET, ICE),
        ("medium", "Medium", 110, VIOLET, ICE), ("tableau", "Tableau Public", 158, VIOLET, ICE),
        ("email", "Email", 92, MINT, NIGHT),
    ):
        draw_button(*button)
    draw_skills(skills)
    draw_results(results)
    draw_projects(cases)
    draw_recognition(achievements)
    draw_certifications(certifications)
    draw_contact(availability)
    draw_communities(communities)
    draw_year(calendar, languages)
 
    blocks = {
        "hero": '<p align="center">\n' + card(
            "https://www.devanshutayal.com/", "hero.svg",
            f"{name}, {job['role']}, {site['location']}. " + ", ".join(f"{value} {label}" for value, label in facts), WIDE,
        ) + "\n</p>",
        "intro": (
            f"I'm a **{job['role']}** at **{job['company'].removesuffix(' Pvt. Ltd.')}**, "
            f"{site['location']}. {site['tagline']}\n\n"
            f"I work with {', '.join(tools)} and AI agents. "
            f"{availability}: [email me](mailto:{site['email']})."
        ),
        "results": picture("results.svg", ", ".join(f"{value} {label}" for value, label in results))
        + "\n\n<details>\n<summary><b>See which project each number comes from</b></summary>\n\n"
        + "\n".join(
            "- **{result[value]}** {result[label]}: {title} ({company}, {year})".format(**case)
            for case in case_studies[:6]
        ) + "\n\n</details>",
        "projects": project_blocks(cases),
        "communities": (
            f"I lead {len(communities)} data and AI communities in India, for Tableau, Databricks, AWS, IBM and "
            "Microsoft Fabric users. Pick a pass and join one.\n\n"
        ) + '<p align="center">\n' + "\n".join(
            card(c["url"], f"community-{index}.svg", f"Join the {c['name']}", HALF)
            for index, c in enumerate(communities, 1)
        ) + "\n</p>",
        "recognition": picture(
            "recognition.svg", ". ".join(f"{a['title']}, {a['issuer']}, {a['period']}" for a in achievements)
        ),
        "certifications": (
            f"I'm certified in {', '.join(c['short'] for c in certifications[:-1])} "
            f"and {certifications[-1]['short']}.\n\n"
        ) + picture(
            "certifications.svg", ". ".join(f"{c['name']}, {c['issuer']}" for c in certifications)
        ),
        "year": picture(
            "year.svg", "City at night drawn from my GitHub contributions, "
            + ", ".join(
                f"{first:%B} {sum(day['contributionCount'] for day in month)}"
                for first, month in last_months(calendar)
            ) + ". Public code languages: " + ", ".join(f"{name} {share}%" for name, share in languages),
        ),
        "months": month_table(calendar),
        "contact": '<p align="center">\n' + card(
            f"mailto:{site['email']}", "contact.svg", f"Got a data problem? Email {name}", WIDE
        ) + f"\n</p>\n\n{site['contact']['text']} "
        f"Write to [{site['email']}](mailto:{site['email']}).",
        "updated": f"<sub>This page rebuilds itself. Last refreshed on {short_date(TODAY, True)}.</sub>",
    }
 
    # Medium sometimes blocks automated readers. Keep the last list if it does.
    try:
        articles = fetch_articles()
        draw_articles(articles)
        blocks["articles"] = '<p align="center">\n' + "\n".join(
            card(link, f"article-{index}.svg", short_title(title), WIDE if index == 1 else HALF)
            for index, (title, link, *_) in enumerate(articles, 1)
        ) + "\n</p>"
    except Exception as error:
        print(f"::warning::Medium articles not refreshed: {error}")
        if not (ASSETS / "article-1.svg").exists():
            blocks["articles"] = "New articles will appear here soon."
 
    update_readme(blocks)
    print(f"Rebuilt the profile: {len(results)} results, {len(communities)} communities, {len(languages)} languages.")
 
 
if __name__ == "__main__":
    main()
 
