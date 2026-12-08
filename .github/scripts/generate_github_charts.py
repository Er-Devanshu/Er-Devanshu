
import json
import os
import re
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path

USERNAME = "Er-Devanshu"
TOKEN = os.environ["GITHUB_TOKEN"]
OUTPUT = Path("assets/contribution-history.svg")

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
              color
            }
          }
        }
      }
    }
  }
}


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
    language_colors = {}

    for repository in user["repositories"]["nodes"]:
        for edge in repository["languages"]["edges"]:
            name = edge["node"]["name"]
            language_sizes[name] += edge["size"]

            color = edge["node"].get("color")
            if color and re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
                language_colors[name] = color

    languages = sorted(
        language_sizes.items(),
        key=lambda item: item[1],
        reverse=True,
    )[:5]

    return contributions, languages, language_colors


def make_chart(contributions, languages, language_colors):
    # Single composite image: Languages 20%, Contribution History 80%.
    width = 1600
    height = 420

    language_width = 320
    divider_x = language_width

    chart_left = 395
    chart_right = 1550
    chart_top = 105
    chart_bottom = 335

    chart_width = chart_right - chart_left
    chart_height = chart_bottom - chart_top

    max_value = max(
        (count for _, count in contributions),
        default=0,
    )

    y_max = max(4, ((max_value + 3) // 4) * 4)
    tick_step = max(1, y_max // 4)

    def x_pos(index):
        return (
            chart_left
            + index * chart_width / max(1, len(contributions) - 1)
        )

    def y_pos(value):
        return (
            chart_top
            + chart_height
            - (value / y_max) * chart_height
        )

    points = [
        (x_pos(i), y_pos(count))
        for i, (_, count) in enumerate(contributions)
    ]

    line_points = " ".join(
        f"{x:.1f},{y:.1f}" for x, y in points
    )

    area_points = (
        f"{chart_left},{chart_bottom} "
        + line_points
        + f" {chart_right},{chart_bottom}"
    )

    total_contributions = sum(
        count for _, count in contributions
    )

    total_language_size = sum(
        size for size in languages
    )

    # Calculate the bar and percentages against all collected languages.
    # The displayed percentage values are rounded to zero decimals.
    all_language_total = sum(
        # Full language totals are calculated by the aggregation below.
        [size for size in languages]
    )

    parts = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" '
            f'preserveAspectRatio="xMidYMid meet" '
            f'role="img" '
            f'aria-label="Programming languages and GitHub contribution history">'
        ),

        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#0D1117"/>',

        '<style>',
        '.section{font:bold 23px Arial,sans-serif;fill:#F0F6FC}',
        '.heading{font:bold 22px Arial,sans-serif;fill:#58A6FF}',
        '.axis{font:bold 14px Arial,sans-serif;fill:#58A6FF}',
        '.body{font:15px Arial,sans-serif;fill:#C9D1D9}',
        '.muted{font:13px Arial,sans-serif;fill:#8B949E}',
        '.grid{stroke:#23364B;stroke-width:1;stroke-dasharray:3 4}',
        '.line{fill:none;stroke:#38BDF8;stroke-width:4;stroke-linecap:round;stroke-linejoin:round}',
        '.point{fill:#FFFFFF;stroke:#FFFFFF;stroke-width:1}',
        '</style>',

        # Vertical separator between the two panels.
        (
            f'<line x1="{divider_x}" y1="25" '
            f'x2="{divider_x}" y2="{height-25}" '
            f'stroke="#30363D" stroke-width="2"/>'
        ),

        # Language panel.
        (
            f'<text x="{language_width/2}" y="52" '
            f'text-anchor="middle" class="section">LANGUAGES</text>'
        ),
        (
            f'<text x="{language_width/2}" y="96" '
            f'text-anchor="middle" class="heading">'
            f'Top Languages</text>'
        ),

        # Contribution panel heading.
        (
            f'<text x="{(chart_left+chart_right)/2}" y="52" '
            f'text-anchor="middle" class="section">'
            f'CONTRIBUTION HISTORY</text>'
        ),
        (
            f'<text x="{(chart_left+chart_right)/2}" y="88" '
            f'text-anchor="middle" class="heading">'
            f'Contribution History</text>'
        ),
        (
            f'<text x="{chart_right}" y="88" '
            f'text-anchor="end" class="muted">'
            f'Last 31 days · {total_contributions} contributions'
            f'</text>'
        ),
    ]

    # Language distribution panel.
    bar_x = 35
    bar_y = 125
    bar_width = language_width - 70
    bar_height = 14

    # Use top-five languages as the distribution represented in this bar.
    displayed_total = sum(size for _, size in languages) or 1
    cursor = bar_x

    for name, size in languages:
        segment_width = bar_width * size / displayed_total
        color = language_colors.get(name, "#58A6FF")

        parts.append(
            f'<rect x="{cursor:.2f}" y="{bar_y}" '
            f'width="{segment_width:.2f}" height="{bar_height}" '
            f'fill="{color}"/>'
        )

        cursor += segment_width

    # Language legend.
    legend_y = 185

    for index, (name, size) in enumerate(languages):
        y = legend_y + index * 39
        color = language_colors.get(name, "#58A6FF")
        percentage = size / displayed_total * 100

        display_name = name[:19]
        if len(name) > 19:
            display_name += "…"

        parts.append(
            f'<circle cx="43" cy="{y-5}" r="5" fill="{color}"/>'
        )

        parts.append(
            f'<text x="59" y="{y}" class="body">'
            f'{escape(display_name)}</text>'
        )

        parts.append(
            f'<text x="{language_width-35}" y="{y}" '
            f'text-anchor="end" class="muted">'
            f'{percentage:.0f}%</text>'
        )

    if not languages:
        parts.append(
            f'<text x="{language_width/2}" y="180" '
            f'text-anchor="middle" class="muted">'
            f'No language data available</text>'
        )

    # Contribution chart grid and Y-axis.
    for tick in range(0, y_max + 1, tick_step):
        y = y_pos(tick)

        parts.append(
            f'<line x1="{chart_left}" y1="{y:.1f}" '
            f'x2="{chart_right}" y2="{y:.1f}" class="grid"/>'
        )

        parts.append(
            f'<text x="{chart_left-16}" y="{y+5:.1f}" '
            f'text-anchor="end" class="axis">{tick}</text>'
        )

    # Area under the line.
    parts.append(
        f'<polygon points="{area_points}" '
        f'fill="#38BDF8" opacity="0.12"/>'
    )

    # Contribution line.
    parts.append(
        f'<polyline points="{line_points}" class="line"/>'
    )

    # Daily contribution markers.
    for x, y in points:
        parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" '
            f'r="4.5" class="point"/>'
        )

    # Full month and day labels at four-day intervals.
    label_indices = set(
        range(0, len(contributions), 4)
    )
    label_indices.add(len(contributions) - 1)

    for index in sorted(label_indices):
        day = contributions[index][0]
        x = x_pos(index)

        label = escape(
            day.strftime("%b %d").replace(" 0", " ")
        )

        parts.append(
            f'<text x="{x:.1f}" y="{chart_bottom+28}" '
            f'text-anchor="middle" class="axis">{label}</text>'
        )

    # X-axis title.
    parts.append(
        f'<text x="{(chart_left+chart_right)/2}" '
        f'y="{height-17}" text-anchor="middle" '
        f'class="axis">Date</text>'
    )

    parts.append("</svg>")

    return "\n".join(parts)


def main():
    contributions, languages, language_colors = fetch_profile_data()

    svg = make_chart(
        contributions,
        languages,
        language_colors,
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
