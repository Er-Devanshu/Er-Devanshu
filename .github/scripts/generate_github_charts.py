"""Rebuild the animated profile images and the live parts of README.md.
 
Sources, read fresh on every run:
  - the devanshu-portfolio repo: role, results, projects, skills, communities
  - GitHub: contributions, languages, recently updated repositories
  - Medium: latest articles
 
README.md is hand-edited, except between <!-- live:NAME --> and <!-- /live -->.
"""
 
import base64
import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html import escape
from pathlib import Path
 
USERNAME = "Er-Devanshu"
TOKEN = os.environ["GITHUB_TOKEN"]
PORTFOLIO = f"https://raw.githubusercontent.com/{USERNAME}/devanshu-portfolio/main/"
PROJECTS_PAGE = "https://www.devanshutayal.com/projects"
MEDIUM_FEED = "https://medium.com/feed/@Er.Devanshu"
FONT_CDN = "https://cdn.jsdelivr.net/npm/@fontsource/"
 
ASSETS = Path("assets")
README = Path("README.md")
 
# Notebook file sizes include saved outputs, which would swamp the real code.
HIDDEN_LANGUAGES = {"Jupyter Notebook"}
HIDDEN_REPOS = {USERNAME, "awsug-india-aiml-web"}
 
IST = timezone(timedelta(hours=5, minutes=30))
TODAY = datetime.now(IST).date()
 
# The orange matches the backdrop in the portrait, so the two merge.
ORANGE = "#fa9342"
RUST = "#d96a1c"
INK = "#14201f"
TEAL = "#0f4a48"
TEAL_LIGHT = "#1c625f"
CREAM = "#fbf1e2"
SAND = "#e6d5bd"
 
FONT_FILES = {
    "serif": ("instrument-serif@5.3.1/files/instrument-serif-latin-400-normal.woff2", "Georgia,serif"),
    "italic": ("instrument-serif@5.3.1/files/instrument-serif-latin-400-italic.woff2", "Georgia,serif"),
    "sans": ("inter@5.3.2/files/inter-latin-600-normal.woff2", "Arial,sans-serif"),
}
 
# Advance widths of Instrument Serif, as a share of the font size.
SERIF_WIDTHS = {
    "0": .46, "1": .249, "2": .404, "3": .371, "4": .393, "5": .382,
    "6": .404, "7": .364, "8": .433, "9": .402, "$": .417, "%": .59,
    "+": .531, "K": .496,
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
      orderBy: {field: PUSHED_AT, direction: DESC}
    ) {
      nodes {
        name
        url
        pushedAt
        primaryLanguage { name }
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
 
 
def fetch_articles(limit=4):
    articles = []
    for item in ET.fromstring(fetch(MEDIUM_FEED)).iter("item"):
        articles.append((
            item.findtext("title").strip(),
            item.findtext("link").split("?")[0],
            parsedate_to_datetime(item.findtext("pubDate")).date(),
        ))
    return sorted(articles, key=lambda article: article[2], reverse=True)[:limit]
 
 
def font_data(name):
    path = ASSETS / "fonts" / f"{name}.woff2"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(fetch(FONT_CDN + FONT_FILES[name][0]))
    return base64.b64encode(path.read_bytes()).decode()
 
 
# ---------------------------------------------------------------- drawing
 
def text(x, y, content, size, fill, font="sans", anchor="start", extra=""):
    return (
        f'<text class="{font}" x="{x:.1f}" y="{y:.1f}" font-size="{size}" '
        f'fill="{fill}" text-anchor="{anchor}" {extra}>{escape(content)}</text>'
    )
 
 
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
    faces = "".join(
        f"@font-face{{font-family:profile-{font};src:url(data:font/woff2;base64,{font_data(font)})}}"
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
 
 
def draw_hero(first, last, lines):
    portrait = base64.b64encode(
        fetch(f"{PORTFOLIO}public/images/portrait-home-640.webp")
    ).decode()
 
    # The streams fade out before they reach the portrait.
    body = [
        rect(0, 0, 840, 420, ORANGE),
        '<linearGradient id="fade"><stop offset=".42" stop-color="#fff"/>'
        '<stop offset=".6" stop-color="#000"/></linearGradient>'
        '<mask id="left"><rect width="840" height="420" fill="url(#fade)"/></mask>'
        '<g mask="url(#left)">',
    ]
    for index in range(6):
        y = 338 + index * 15
        lift = 60 + index * 9
        d = (
            f"M-20 {y}C120 {y - lift} 210 {y + lift * .5:.0f} 360 {y}"
            f"S640 {y - lift} 860 {y - 40}"
        )
        body.append(path(d, RUST, 1.6, 'opacity=".75"'))
        for dot in range(2):
            body.append(traveller(
                d, CREAM if (index + dot) % 2 else TEAL,
                9 + index, index * 1.7 + dot * 4.8, 4.5,
            ))
 
    body.append("</g>")
 
    # The name fades in letter by letter.
    order = 0
    for word, y, font, fill in ((first, 134, "serif", INK), (last, 238, "italic", CREAM)):
        spans = []
        for letter in word:
            spans.append(f'<tspan class="letter" style="animation-delay:{order * .07:.2f}s">{escape(letter)}</tspan>')
            order += 1
        body.append(
            f'<text class="{font}" x="42" y="{y}" font-size="122" fill="{fill}">{"".join(spans)}</text>'
        )
 
    share = 100 / len(lines)
    for index, line in enumerate(lines):
        body.append(
            f'<g class="line" style="animation-delay:{index * 3}s">'
            + text(46, 288, line, 23, INK) + "</g>"
        )
    body.append(
        f'<image href="data:image/webp;base64,{portrait}" '
        'x="448" y="8" width="378" height="413"/>'
        # Cover the faint outline of the photo's own backdrop.
        + path("M496 420V131Q496 121 506 121H570M698 121H768Q778 121 778 131V280", ORANGE, 5)
    )
 
    css = (
        "@keyframes appear{from{fill-opacity:0}to{fill-opacity:1}}"
        ".letter{animation:appear .5s both}"
        f"@keyframes swap{{0%{{opacity:0;transform:translateY(16px)}}"
        f"{share * .12:.1f}%,{share * .88:.1f}%{{opacity:1;transform:none}}"
        f"{share:.1f}%,100%{{opacity:0;transform:translateY(-16px)}}}}"
        f".line{{opacity:0;animation:swap {len(lines) * 3}s infinite both}}"
        "@media(prefers-reduced-motion:reduce){.line:first-of-type{opacity:1}}"
    )
    save("hero.svg", 840, 420, f"{first} {last}. " + ". ".join(lines), "".join(body), css)
 
 
def draw_button(name, label, width, fill, ink):
    save(
        f"btn-{name}.svg", width, 42, label,
        rect(0, 0, width, 42, fill, 21) + text(width / 2, 27, label, 16, ink, anchor="middle"),
    )
 
 
def draw_skills(names):
    """Two rows of skills that scroll in opposite directions without a seam."""
    body = [rect(0, 0, 840, 148, TEAL)]
    css = ""
    middle = (len(names) + 1) // 2
    for row, (chunk, fill) in enumerate(((names[:middle], CREAM), (names[middle:], ORANGE))):
        line = "   •   ".join(chunk) + "   •   "
        width = round(len(line) * 16)
        copies = "".join(
            text(x, 60 + row * 58, line, 44, fill, "serif",
                 extra=f'textLength="{width}" xml:space="preserve"')
            for x in (0, width)
        )
        start, end = (0, -width) if row == 0 else (-width, 0)
        css += (
            f"@keyframes row{row}{{from{{transform:translateX({start}px)}}"
            f"to{{transform:translateX({end}px)}}}}"
            f".row{row}{{animation:row{row} {width / 42:.0f}s linear infinite}}"
        )
        body.append(f'<g class="row{row}">{copies}</g>')
    save("skills.svg", 840, 148, "Skills: " + ", ".join(names), "".join(body), css)
 
 
def wrap(content, limit):
    lines = [""]
    for word in content.split():
        if len(lines[-1]) + len(word) + 1 > limit and lines[-1]:
            lines.append("")
        lines[-1] = f"{lines[-1]} {word}".strip()
    return lines
 
 
def draw_results(results):
    """Each digit rolls up to its value like an odometer, then repeats."""
    size, column = 58, 840 / len(results)
    body, css = [rect(0, 0, 840, 210, CREAM)], ""
    digit = 0
    for index, (value, label) in enumerate(results):
        x = index * column + 22
        if index:
            body.append(path(f"M{index * column:.0f} 38V172", SAND, 2))
        for character in value:
            width = SERIF_WIDTHS.get(character, .45) * size
            if character.isdigit():
                target = int(character)
                strip = "".join(
                    text(x + width / 2, 98 + step * 80, str(step), size, RUST, "serif", "middle")
                    for step in range(target + 1)
                )
                css += (
                    f"@keyframes d{digit}{{0%{{transform:none}}"
                    f"14%,100%{{transform:translateY({-80 * target}px)}}}}"
                    f".d{digit}{{transform:translateY({-80 * target}px);"
                    f"animation:d{digit} 12s {digit * .1:.1f}s cubic-bezier(.2,.7,.2,1) infinite both}}"
                )
                body.append(
                    f'<svg x="0" y="0" width="840" height="116"><svg y="36" width="840" height="78" '
                    f'viewBox="0 36 840 78"><g class="d{digit}">{strip}</g></svg></svg>'
                )
                digit += 1
            else:
                body.append(text(x, 98, character, size, RUST, "serif"))
            x += width
        for row, line in enumerate(wrap(label, 17)[:3]):
            body.append(text(index * column + 23, 136 + row * 20, line, 15, INK))
    save("results.svg", 840, 210, ". ".join(f"{v} {l}" for v, l in results), "".join(body), css)
 
 
def draw_projects():
    show = (
        "@keyframes show{0%,{a}%{opacity:0}{b}%,94%{opacity:1}100%{opacity:0}}"
    )
 
    def reveal(name, start):
        frames = show.replace("{a}", str(start)).replace("{b}", str(start + 4))
        return frames.replace("show", name, 1) + f".{name}{{animation:{name} 9s infinite both}}"
 
    def pill(x, y, w, content, fill, ink):
        return rect(x, y, w, 40, fill, 20) + text(x + w / 2, y + 26, content, 16, ink, anchor="middle")
 
    # DataPilot: the question is typed, then each step appears.
    question = "Why did sales drop in March?"
    body = (
        rect(0, 0, 400, 225, ORANGE) + rect(22, 22, 268, 42, INK, 21)
        + '<svg x="42" y="22" width="0" height="42" class="typed">'
        + '<animate attributeName="width" dur="9s" repeatCount="indefinite" '
        + 'values="0;234;234" keyTimes="0;.22;1"/>'
        + text(0, 27, question, 16, CREAM) + "</svg>"
        + path("M46 64V160", INK)
        + "".join(
            f'<g class="s{n}"><circle cx="46" cy="{y}" r="6" fill="{CREAM}" stroke="{INK}" '
            f'stroke-width="2"/>' + text(66, y + 6, line, 16.5, INK) + "</g>"
            for n, (y, line) in enumerate(((94, "Writes and checks the SQL"), (128, "Runs the analysis")))
        )
        + f'<g class="s2">{rect(22, 158, 356, 46, CREAM, 23)}'
        + text(44, 187, "Answer, with evidence for each claim", 16.5, INK) + "</g>"
    ).replace('width="0" height="42"', 'width="234" height="42"')
    save("project-datapilot.svg", 400, 225, "DataPilot turns a question into checked SQL and an answer with evidence",
         body, reveal("s0", 26) + reveal("s1", 38) + reveal("s2", 50))
 
    # Monitoring: the line climbs to the limit and sets off the alert.
    line = "M22 176L58 166 92 178 126 162 160 172 194 158 228 165 262 132 296 98"
    body = (
        rect(0, 0, 400, 225, TEAL) + text(22, 44, "App latency", 18, CREAM)
        + path("M22 98H378", ORANGE, 2, 'stroke-dasharray="4 7"')
        + text(22, 88, "Alert limit", 14, SAND)
        + path(line, CREAM, 4, 'class="draw" pathLength="100"')
        + f'<g class="alert"><circle cx="296" cy="98" r="8" fill="{ORANGE}"/>'
        + f'<circle class="ping" cx="296" cy="98" r="8" fill="none" stroke="{ORANGE}" stroke-width="3"/>'
        + path("M296 90V64", ORANGE) + pill(236, 24, 142, "Alert sent", ORANGE, INK) + "</g>"
        + text(22, 208, "Raised before users notice", 15, SAND)
    )
    save("project-latency.svg", 400, 225, "App latency reaches its limit and an alert is sent before users notice", body,
         "@keyframes draw{0%{stroke-dashoffset:100}40%,100%{stroke-dashoffset:0}}"
         ".draw{stroke-dasharray:100;animation:draw 9s linear infinite both}"
         "@keyframes ping{from{r:8px;opacity:1}to{r:34px;opacity:0}}"
         ".ping{animation:ping 1.4s ease-out infinite}" + reveal("alert", 40))
 
    # Platform: data keeps flowing from both environments into one.
    left, right = "M107 62V80Q107 90 120 90H200V112", "M293 62V80Q293 90 280 90H200V112"
    down = "M200 146V172"
    body = (
        rect(0, 0, 400, 225, CREAM)
        + "".join(path(d, RUST, 3) for d in (left, right, down))
        + "".join(traveller(d, TEAL, 2.4, delay, 6) for d in (left, right) for delay in (0, .8, 1.6))
        + "".join(traveller(down, TEAL, 1.2, delay, 6) for delay in (0, .6))
        + pill(22, 22, 170, "Environment one", TEAL, CREAM)
        + pill(208, 22, 170, "Environment two", TEAL, CREAM)
        + pill(22, 108, 356, "One Microsoft Fabric platform", ORANGE, INK)
        + pill(22, 168, 356, "Ask questions in plain language", INK, CREAM)
    )
    save("project-merge.svg", 400, 225, "Two environments feed one Microsoft Fabric platform", body)
 
    # Forecast: the known line is drawn first, then the forecast unrolls.
    body = (
        rect(0, 0, 400, 225, RUST) + text(22, 44, "Workforce demand", 18, CREAM)
        + path("M22 164L60 146 98 158 138 126 178 142 214 130", CREAM, 4, 'class="known" pathLength="100"')
        + '<svg class="future" x="214" y="40" width="186" height="140" viewBox="214 40 186 140">'
        + '<animate attributeName="width" dur="9s" repeatCount="indefinite" values="0;0;186;186" keyTimes="0;.26;.55;1"/>'
        + '<animate attributeName="viewBox" dur="9s" repeatCount="indefinite" '
        + 'values="214 40 .1 140;214 40 .1 140;214 40 186 140;214 40 186 140" keyTimes="0;.26;.55;1"/>'
        + f'<path d="M214 130L256 98 294 110 334 74 378 56V108L334 118 294 146 256 124Z" fill="{INK}" opacity=".28"/>'
        + path("M214 130L256 111 294 128 334 96 378 82", INK, 4, 'stroke-dasharray="7 8"') + "</svg>"
        + path("M24 202H48", CREAM, 4) + text(58, 207, "Actual", 15, CREAM)
        + path("M130 202H156", INK, 4, 'stroke-dasharray="7 8"') + text(166, 207, "Forecast", 15, CREAM)
    )
    save("project-forecast.svg", 400, 225, "Workforce demand continuing into a forecast", body,
         "@keyframes known{0%{stroke-dashoffset:100}25%,100%{stroke-dashoffset:0}}"
         ".known{stroke-dasharray:100;animation:known 9s linear infinite both}")
 
 
def draw_year(calendar, languages):
    """The last year as a small city: one tile a day, one tower per active day."""
    half_w, half_h, left, top = 8.5, 4.2, 94, 84
    body, towers = [rect(0, 0, 840, 440, TEAL)], []
    ground, busiest = [], (0, None)
 
    for week, column in enumerate(calendar["weeks"]):
        for day in column["contributionDays"]:
            row, count = day["weekday"], day["contributionCount"]
            x = left + (week * 1.55 - row) * half_w
            y = top + (week * .95 + row) * half_h
            if count > busiest[0]:
                busiest = (count, date.fromisoformat(day["date"]))
            if not count:
                ground.append(f"M{x:.1f} {y - 3.6:.1f}l7.2 3.6 -7.2 3.6 -7.2 -3.6z")
                continue
            towers.append((week, row, x, y, count))
 
    body.append(f'<path d="{"".join(ground)}" fill="{TEAL_LIGHT}"/>')
    for index, (_, _, x, y, count) in enumerate(sorted(towers, key=lambda t: (t[3], t[2]))):
        h = 12 + count / busiest[0] * 84
        body.append(
            f'<g class="tower" style="transform-origin:{x:.1f}px {y:.1f}px;animation-delay:{index * .09:.2f}s">'
            f'<path d="M{x - 7.2:.1f} {y:.1f}l7.2 3.6v{-h:.1f}l-7.2 -3.6z" fill="{RUST}"/>'
            f'<path d="M{x + 7.2:.1f} {y:.1f}l-7.2 3.6v{-h:.1f}l7.2 -3.6z" fill="{ORANGE}"/>'
            f'<path d="M{x:.1f} {y - h - 3.6:.1f}l7.2 3.6 -7.2 3.6 -7.2 -3.6z" fill="{CREAM}"/></g>'
        )
 
    total = calendar["totalContributions"]
    body.append(text(806, 82, f"{total:,}", 76, CREAM, "serif", "end"))
    body.append(text(806, 110, "contributions in the last year", 16, SAND, anchor="end"))
    if busiest[1]:
        body.append(text(806, 134, f"Busiest day: {short_date(busiest[1])}, with {busiest[0]}", 16, ORANGE, anchor="end"))
 
    # Languages, drawn as one bar with a legend underneath.
    names = ", ".join(f"{name} {share}%" for name, share in languages)
    body.append(text(34, 352, "Languages in my public repos", 16, SAND))
    x, colours = 34.0, (ORANGE, CREAM, RUST, SAND)
    whole = sum(share for _, share in languages) or 1
    legend = 34.0
    for (name, share), colour in zip(languages, colours):
        width = 440 * share / whole
        body.append(rect(x, 368, width - 3, 14, colour, 3))
        body.append(f'<circle cx="{legend + 6:.0f}" cy="405" r="6" fill="{colour}"/>')
        label = f"{name} {share}%"
        body.append(text(legend + 18, 410.5, label, 15, CREAM))
        legend += 42 + len(label) * 8.6
        x += width
 
    save("year.svg", 840, 440, f"{total} contributions in the last year. Languages: {names}", "".join(body),
         "@keyframes grow{0%{transform:scaleY(0)}9%{transform:scaleY(1.12)}12%,96%{transform:scaleY(1)}"
         "100%{transform:scaleY(0)}}.tower{animation:grow 14s ease-out infinite both}")
 
 
# ---------------------------------------------------------------- README
 
def short_date(day, year=False):
    return f"{day.day} {day:%b}" + (f" {day.year}" if year else "")
 
 
def cell(content):
    return content.replace("|", "\\|").replace("[", "\\[").replace("]", "\\]")
 
 
def table(headings, rows):
    lines = [headings, ["---"] * len(headings), *rows]
    return "\n".join("| " + " | ".join(line) + " |" for line in lines)
 
 
def projects_table(cases):
    rows = [(
        "project-datapilot.svg", f"https://github.com/{USERNAME}/datapilot-ai-analyst", "DataPilot",
        "An AI data analyst that runs on your own machine. Ask in plain language, and it writes "
        "validated SQL, runs the analysis and backs each claim with evidence. The code is public.",
        ["Python", "LangGraph", "DuckDB", "Apple MLX"],
    )]
    for scene in ("latency", "merge", "forecast"):
        case = next((case for case in cases if case["scene"] == scene), None)
        if case:
            result = case["result"]
            rows.append((
                f"project-{scene}.svg", PROJECTS_PAGE, case["title"],
                f"{case['problem']}<br><b>Now:</b> {result['value']} {result['label']}.",
                case["tags"],
            ))
    html = ["<table>"]
    for image, url, title, description, tags in rows:
        html.append(
            f'<tr>\n<td width="46%"><a href="{url}"><img src="assets/{image}" width="100%" '
            f'alt="{escape(title)}"/></a></td>\n<td width="54%">\n\n### [{cell(title)}]({url})\n\n'
            f'{description}\n\n{" ".join(f"`{tag}`" for tag in tags)}\n\n</td>\n</tr>'
        )
    return "\n".join([*html, "</table>"])
 
 
def update_readme(blocks):
    content = README.read_text(encoding="utf-8")
    for name, block in blocks.items():
        content = re.sub(
            rf"(<!-- live:{name} -->\n).*?(\n<!-- /live -->)",
            lambda match, block=block: match[1] + block + match[2],
            content, flags=re.S,
        )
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
    award = beyond["achievements"][0]
 
    sizes = defaultdict(int)
    for repo in github["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            if edge["node"]["name"] not in HIDDEN_LANGUAGES:
                sizes[edge["node"]["name"]] += edge["size"]
    whole = sum(sizes.values()) or 1
    languages = [
        (name, round(size / whole * 100))
        for name, size in sorted(sizes.items(), key=lambda item: -item[1])[:4]
        if size / whole >= .01
    ]
 
    draw_hero(site["firstName"].removeprefix("Er. "), site["lastName"], [
        job["role"],
        f"{years}+ years in data and AI",
        f"{award['title']}, {award['period']}",
        f"Leading {len(communities)} data and AI groups",
    ])
    for button in (
        ("portfolio", "Portfolio", 124, ORANGE, INK), ("linkedin", "LinkedIn", 116, TEAL, CREAM),
        ("medium", "Medium", 110, TEAL, CREAM), ("tableau", "Tableau Public", 158, TEAL, CREAM),
        ("email", "Email", 92, CREAM, INK),
    ):
        draw_button(*button)
    draw_skills([item["name"] for group in about["skills"]["groups"] for item in group["items"]])
    draw_results([
        (case["result"]["value"], case["result"]["label"].split(",")[0])
        for case in projects["caseStudies"]
    ][:5])
    draw_projects()
    draw_year(github["contributionsCollection"]["contributionCalendar"], languages)
 
    recent = [
        repo for repo in github["repositories"]["nodes"]
        if repo["name"] not in HIDDEN_REPOS
        and date.fromisoformat(repo["pushedAt"][:10]) > TODAY - timedelta(days=365)
    ][:4]
    blocks = {
        "intro": (
            f"**{job['role']}** at **{job['company'].removesuffix(' Pvt. Ltd.')}**, "
            f"{site['location'].split(',')[0]}. {site['tagline']}"
        ),
        "projects": projects_table(projects["caseStudies"]),
        "communities": table(["Community", "What we do"], [
            [f"[{cell(c['name'])}]({c['url']})", cell(c["text"])] for c in communities
        ]),
        "certifications": table(["Certification", "Issuer"], [
            [cell(c["name"]), cell(c["issuer"])] for c in credentials["certifications"]
        ]),
        "recognition": "<br>\n".join(
            f"**{a['title']}**, {a['issuer']}, {a['period']}" for a in beyond["achievements"]
        ),
        "repos": table(["Repository", "Language", "Last updated"], [
            [f"[{repo['name']}]({repo['url']})", (repo["primaryLanguage"] or {}).get("name", ""),
             short_date(date.fromisoformat(repo["pushedAt"][:10]), True)]
            for repo in recent
        ]),
        "updated": f"<sub>This page rebuilds itself. Last refreshed on {short_date(TODAY, True)}.</sub>",
    }
 
    # Medium sometimes blocks automated readers. Keep the last list if it does.
    try:
        blocks["articles"] = table(["Article", "Published"], [
            [f"[{cell(title)}]({link})", short_date(day, True).replace(" ", "&nbsp;")] for title, link, day in fetch_articles()
        ])
    except (OSError, ET.ParseError) as error:
        print(f"::warning::Medium articles not refreshed: {error}")
 
    update_readme(blocks)
    print(f"Rebuilt the profile with {len(languages)} languages and {len(recent)} recent repositories.")
 
 
if __name__ == "__main__":
    main()
 