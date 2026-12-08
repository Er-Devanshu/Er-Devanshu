
import json
import os
import urllib.request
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
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""


def fetch_contributions():
    payload = {
        "query": QUERY,
        "variables": {
            "login": USERNAME,
            "from": f"{START.isoformat()}T00:00:00Z",
            "to": f"{TODAY.isoformat()}T23:59:59Z",
        },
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

    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.loads(response.read().decode("utf-8"))

    if "errors" in result:
        raise RuntimeError(f"GitHub GraphQL error: {result['errors']}")

    user = result.get("data", {}).get("user")

    if not user:
        raise RuntimeError(f"GitHub user not found: {USERNAME}")

    calendar = user["contributionsCollection"]["contributionCalendar"]

    days = {}

    for week in calendar["weeks"]:
        for item in week["contributionDays"]:
            days[date.fromisoformat(item["date"])] = item["contributionCount"]

    return [
        (START + timedelta(days=i), days.get(START + timedelta(days=i), 0))
        for i in range((TODAY - START).days + 1)
    ]


def make_chart(data):
    # Intrinsic SVG dimensions are important for GitHub README rendering.
    width, height = 1100, 320

    left = 65
    right = 35
    top = 60
    bottom = 75

    plot_width = width - left - right
    plot_height = height - top - bottom

    max_value = max((count for _, count in data), default=0)
    y_max = max(4, ((max_value + 3) // 4) * 4)

    def x_pos(index):
        return left + index * plot_width / max(1, len(data) - 1)

    def y_pos(value):
        return top + plot_height - (value / y_max) * plot_height

    points = [
        (x_pos(i), y_pos(count))
        for i, (_, count) in enumerate(data)
    ]

    line_points = " ".join(
        f"{x:.1f},{y:.1f}" for x, y in points
    )

    area_points = (
        f"{left},{top + plot_height} "
        + line_points
        + f" {left + plot_width},{top + plot_height}"
    )

    total = sum(count for _, count in data)

    parts = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" '
            f'preserveAspectRatio="xMidYMid meet" '
            f'role="img" '
            f'aria-label="GitHub contribution history for the last 31 days">'
        ),
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#0D1117"/>',
        '<style>',
        '.heading{font:bold 23px Arial,sans-serif;fill:#58A6FF}',
        '.axis{font:bold 14px Arial,sans-serif;fill:#58A6FF}',
        '.grid{stroke:#23364B;stroke-width:1;stroke-dasharray:3 4}',
        '.line{fill:none;stroke:#38BDF8;stroke-width:4;stroke-linecap:round;stroke-linejoin:round}',
        '.point{fill:#FFFFFF;stroke:#FFFFFF;stroke-width:1}',
        '.axisline{stroke:#263445;stroke-width:1}',
        '</style>',
        (
            f'<text x="{width / 2}" y="32" '
            f'text-anchor="middle" class="heading">'
            f'Contribution History</text>'
        ),
    ]

    # Y-axis grid and labels.
    tick_step = max(1, y_max // 4)

    for tick in range(0, y_max + 1, tick_step):
        y = y_pos(tick)

        parts.append(
            f'<line x1="{left}" y1="{y:.1f}" '
            f'x2="{width - right}" y2="{y:.1f}" class="grid"/>'
        )

        parts.append(
            f'<text x="{left - 15}" y="{y + 5:.1f}" '
            f'text-anchor="end" class="axis">{tick}</text>'
        )

    # X-axis baseline.
    parts.append(
        f'<line x1="{left}" y1="{top + plot_height}" '
        f'x2="{width - right}" y2="{top + plot_height}" '
        f'class="axisline"/>'
    )

    # Area and line.
    parts.append(
        f'<polygon points="{area_points}" '
        f'fill="#38BDF8" opacity="0.12"/>'
    )

    parts.append(
        f'<polyline points="{line_points}" class="line"/>'
    )

    # Contribution points.
    for x, y in points:
        parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" '
            f'r="4.5" class="point"/>'
        )

    # Date labels: show month and day, not day number alone.
    # Four-day intervals keep the labels readable.
    label_indices = set(range(0, len(data), 4))
    label_indices.add(len(data) - 1)

    for i in sorted(label_indices):
        day, _ = data[i]
        x = x_pos(i)

        # Portable month/day formatting across operating systems.
        label = escape(day.strftime("%b %d").replace(" 0", " "))

        parts.append(
            f'<text x="{x:.1f}" y="{top + plot_height + 25}" '
            f'text-anchor="middle" class="axis">{label}</text>'
        )

    # Axis titles.
    parts.append(
        f'<text x="{width / 2}" y="{height - 12}" '
        f'text-anchor="middle" class="axis">Date</text>'
    )

    parts.append(
        f'<text x="18" y="{height / 2}" '
        f'text-anchor="middle" class="axis" '
        f'transform="rotate(-90 18 {height / 2})">'
        f'Contributions</text>'
    )

    # Contribution summary.
    parts.append(
        f'<text x="{width - right}" y="32" '
        f'text-anchor="end" '
        f'font-family="Arial" font-size="12" fill="#8B949E">'
        f'Last 31 days · {total} contributions</text>'
    )

    parts.append("</svg>")

    return "\n".join(parts)


def main():
    data = fetch_contributions()

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    OUTPUT.write_text(
        make_chart(data),
        encoding="utf-8",
    )

    print(f"Generated {OUTPUT}")


if __name__ == "__main__":
    main()
