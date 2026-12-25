import base64
import json
import os
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path
 
USERNAME = "Er-Devanshu"
TOKEN = os.environ["GITHUB_TOKEN"]
OUTPUT = Path("assets/contribution-history.svg")
FONTS = Path("assets/fonts")
 
# Same palette as devanshutayal.com.
BACKGROUND = "#101415"
IVORY = "#f1ebe2"
SOFT = "#c5c1b9"
MUTED = "#a09f98"
ORANGE = "#ef9148"
LINE = "#2c3435"
 
# Notebook file sizes include saved outputs, which would swamp the real code.
HIDDEN_LANGUAGES = {"Jupyter Notebook"}
 
TODAY = datetime.now(timezone.utc).date()
START = TODAY - timedelta(days=30)
 
QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
 
    repositories(
      first: 100
      ownerAffiliations: OWNER
      privacy: PUBLIC
      isFork: false
      orderBy: {field: UPDATED_AT, direction: DESC}
    ) {
      nodes {
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node {
              name
            }
          }
        }
      }
    }
  }
}
"""
 
 
def github_graphql(variables):
    payload = {
        "query": QUERY,
        "variables": variables,
    }
 
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "github-profile-chart-generator",
        },
        method="POST",
    )
 
    with urllib.request.urlopen(request, timeout=45) as response:
        result = json.loads(response.read().decode("utf-8"))
 
    if result.get("errors"):
        raise RuntimeError(f"GitHub GraphQL error: {result['errors']}")
 
    user = result.get("data", {}).get("user")
 
    if not user:
        raise RuntimeError(f"GitHub user not found: {USERNAME}")
 
    return user
 
 
def fetch_profile_data():
    user = github_graphql({
        "login": USERNAME,
        "from": f"{START.isoformat()}T00:00:00Z",
        "to": f"{TODAY.isoformat()}T23:59:59Z",
    })
 
    calendar = user["contributionsCollection"]["contributionCalendar"]
 
    contribution_map = {}
 
    for week in calendar["weeks"]:
        for item in week["contributionDays"]:
            contribution_map[
                date.fromisoformat(item["date"])
            ] = item["contributionCount"]
 
    contributions = [
        (
            START + timedelta(days=i),
            contribution_map.get(START + timedelta(days=i), 0),
        )
        for i in range((TODAY - START).days + 1)
    ]
 
    language_sizes = defaultdict(int)
 
    for repository in user["repositories"]["nodes"]:
        for edge in repository["languages"]["edges"]:
            name = edge["node"]["name"]
 
            if name in HIDDEN_LANGUAGES:
                continue
 
            language_sizes[name] += edge["size"]
 
    languages = sorted(
        language_sizes.items(),
        key=lambda item: item[1],
        reverse=True,
    )[:5]
 
    return contributions, languages
 
 
def font_face(name, filename):
    data = base64.b64encode((FONTS / filename).read_bytes()).decode("ascii")
    return (
        f"@font-face{{font-family:{name};"
        f"src:url(data:font/woff2;base64,{data})}}"
    )
 
 
def text(x, y, content, size, fill, cls="body", anchor="start"):
    return (
        f'<text class="{cls}" x="{x}" y="{y}" font-size="{size}" '
        f'fill="{fill}" text-anchor="{anchor}">{escape(content)}</text>'
    )
 
 
def short_date(day):
    return f"{day:%b} {day.day}"
 
 
def make_chart(contributions, languages):
    total = sum(count for _, count in contributions)
    language_total = sum(size for _, size in languages) or 1
 
    shares = [
        (name, round(size / language_total * 100))
        for name, size in languages
    ]
    # Four rows fit the card, and a 0% row says nothing.
    shares = [(name, share) for name, share in shares if share > 0][:4]
 
    label = (
        "Languages: "
        + ", ".join(f"{name} {share}%" for name, share in shares)
        + f". {total} contributions in the last {len(contributions)} days"
    )
 
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="840" height="250" '
        f'viewBox="0 0 840 250" role="img" aria-label="{escape(label)}">',
        "<style>",
        font_face("Body", "inter.woff2"),
        font_face("Display", "instrument-serif.woff2"),
        ".body{font-family:Body,Arial,sans-serif}",
        ".display{font-family:Display,Georgia,serif}",
        "</style>",
        f'<rect width="840" height="250" rx="16" fill="{BACKGROUND}"/>',
        text(34, 48, "Languages", 26, IVORY, "display"),
        text(330, 48, f"Last {len(contributions)} days", 26, IVORY, "display"),
        text(806, 47, f"{total} contributions", 15, MUTED, anchor="end"),
    ]
 
    for index, (name, share) in enumerate(shares):
        y = 88 + index * 39
        parts += [
            text(34, y, name, 15.5, SOFT),
            text(270, y, f"{share}%", 15.5, MUTED, anchor="end"),
            f'<rect x="34" y="{y + 8}" width="236" height="5" rx="2.5" '
            f'fill="{LINE}"/>',
            f'<rect x="34" y="{y + 8}" width="{236 * share / 100:.0f}" '
            f'height="5" rx="2.5" fill="{ORANGE}"/>',
        ]
 
    if not shares:
        parts.append(text(34, 88, "No language data", 15.5, MUTED))
 
    # One bar per day. Days without contributions keep a thin baseline mark.
    highest = max((count for _, count in contributions), default=0) or 1
    step = 476 / len(contributions)
 
    for index, (_, count) in enumerate(contributions):
        bar_height = max(3, count / highest * 126)
        parts.append(
            f'<rect x="{330 + index * step:.1f}" y="{202 - bar_height:.1f}" '
            f'width="11" height="{bar_height:.1f}" rx="2" '
            f'fill="{ORANGE if count else LINE}"/>'
        )
 
    parts += [
        text(330, 226, short_date(contributions[0][0]), 13.5, MUTED),
        text(806, 226, short_date(contributions[-1][0]), 13.5, MUTED,
             anchor="end"),
        "</svg>",
    ]
 
    return "\n".join(parts)
 
 
def main():
    contributions, languages = fetch_profile_data()
 
    svg = make_chart(
        contributions,
        languages,
    )
 
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(svg, encoding="utf-8")
 
    print(
        f"Generated {OUTPUT} with "
        f"{len(contributions)} contribution days and "
        f"{len(languages)} languages."
    )
 
 
if __name__ == "__main__":
    main()
 
