#!/usr/bin/env python3
"""Generate a dark purple + electric blue GitHub contribution matrix SVG."""

from __future__ import annotations

import datetime as dt
import json
import os
import sys
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GH_USERNAME", "punithaabhagyalakshmi")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUTPUT_PATH = Path("assets/contrib-grid.svg")

# Techy Dark Purple + Electric Blue palette
BG = "#0D0B1F"
CARD_INNER = "#110E28"
BORDER = "#7C3AED"
TEXT_PRIMARY = "#F8FAFC"
TEXT_MUTED = "#A5B4FC"
ACCENT_BLUE = "#00D4FF"
ACCENT_PURPLE = "#9D4EDD"

LEVEL_COLORS = [
    "#1C163B",  # 0 contributions (empty cell)
    "#4C1D95",  # Level 1
    "#7C3AED",  # Level 2
    "#A855F7",  # Level 3
    "#00D4FF",  # Level 4 (peak)
]

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            weekday
          }
        }
      }
    }
  }
}
"""


def fetch_calendar() -> dict:
    if len(sys.argv) >= 3 and sys.argv[1] == "--input":
        raw = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8-sig"))
        return raw["data"]["user"]["contributionsCollection"]["contributionCalendar"]

    if not TOKEN:
        raise RuntimeError("GITHUB_TOKEN is required when --input is not provided.")

    payload = json.dumps({"query": QUERY, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "contrib-grid-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    if "errors" in raw:
        raise RuntimeError(f"GraphQL errors: {raw['errors']}")
    return raw["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def level_for(count: int, max_count: int) -> int:
    if count <= 0:
        return 0
    if max_count <= 4:
        return min(count, 4)
    ratio = count / max_count
    if ratio <= 0.25:
        return 1
    if ratio <= 0.5:
        return 2
    if ratio <= 0.78:
        return 3
    return 4


def compute_stats(days: list[dict]) -> tuple[int, int, int]:
    sorted_days = sorted(days, key=lambda d: d["date"])
    active_days = sum(1 for d in sorted_days if d["contributionCount"] > 0)

    longest = 0
    run = 0
    for d in sorted_days:
        if d["contributionCount"] > 0:
            run += 1
            if run > longest:
                longest = run
        else:
            run = 0

    current = 0
    for idx in range(len(sorted_days) - 1, -1, -1):
        c = sorted_days[idx]["contributionCount"]
        if c > 0:
            current += 1
        elif idx == len(sorted_days) - 1:
            # Allow today to be 0 without breaking yesterday's active streak
            continue
        else:
            break

    return active_days, current, longest


def render_svg(calendar: dict) -> str:
    weeks = calendar["weeks"]
    total = calendar["totalContributions"]
    all_days = [d for w in weeks for d in w["contributionDays"]]
    max_count = max((d["contributionCount"] for d in all_days), default=0)
    active_days, current_streak, longest_streak = compute_stats(all_days)

    cell = 13
    gap = 4
    step = cell + gap
    pad_x = 50
    top_grid = 104

    width = pad_x + len(weeks) * step + 26
    height = top_grid + 7 * step + 48

    # Build month labels (skip overlapping ones)
    month_labels = []
    last_month = None
    last_x = -40
    for wi, week in enumerate(weeks):
        days = week["contributionDays"]
        if not days:
            continue
        first_date = dt.date.fromisoformat(days[0]["date"])
        if first_date.month != last_month:
            x = pad_x + wi * step
            if x - last_x >= 32:
                month_labels.append(
                    f'<text x="{x}" y="{top_grid - 10}" class="label">{MONTHS[first_date.month - 1]}</text>'
                )
                last_x = x
            last_month = first_date.month

    # Build weekday labels
    day_labels = [
        f'<text x="{pad_x - 10}" y="{top_grid + 1 * step + 10}" text-anchor="end" class="label">Mon</text>',
        f'<text x="{pad_x - 10}" y="{top_grid + 3 * step + 10}" text-anchor="end" class="label">Wed</text>',
        f'<text x="{pad_x - 10}" y="{top_grid + 5 * step + 10}" text-anchor="end" class="label">Fri</text>',
    ]

    # Build cells
    rects = []
    for wi, week in enumerate(weeks):
        for day in week["contributionDays"]:
            di = day["weekday"]
            c = day["contributionCount"]
            lvl = level_for(c, max_count)
            x = pad_x + wi * step
            y = top_grid + di * step
            color = LEVEL_COLORS[lvl]
            date_str = day["date"]
            title_txt = f"{c} contribution{'s' if c != 1 else ''} on {date_str}"
            if lvl == 4:
                rects.append(
                    f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3" fill="{color}" '
                    f'filter="url(#cyanGlow)" class="peak"><title>{title_txt}</title></rect>'
                )
            elif lvl == 3:
                rects.append(
                    f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3" fill="{color}" '
                    f'stroke="#C4B5FD" stroke-opacity="0.35" stroke-width="0.6"><title>{title_txt}</title></rect>'
                )
            else:
                stroke = "#2E2559" if lvl == 0 else "#0D0B1F"
                rects.append(
                    f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3" fill="{color}" '
                    f'stroke="{stroke}" stroke-opacity="0.6" stroke-width="0.5"><title>{title_txt}</title></rect>'
                )

    # Legend
    legend_y = top_grid + 7 * step + 18
    legend_x = width - 178
    legend_items = [
        f'<text x="{legend_x - 8}" y="{legend_y + 10}" text-anchor="end" class="label">Less</text>'
    ]
    for i, color in enumerate(LEVEL_COLORS):
        lx = legend_x + i * (cell + 4)
        extra = ' filter="url(#cyanGlow)"' if i == 4 else ""
        legend_items.append(
            f'<rect x="{lx}" y="{legend_y}" width="{cell}" height="{cell}" rx="3" fill="{color}"{extra}/>'
        )
    legend_items.append(
        f'<text x="{legend_x + 5 * (cell + 4) + 4}" y="{legend_y + 10}" class="label">More</text>'
    )

    updated = dt.datetime.now(dt.timezone.utc).strftime("%b %d, %Y")

    # Stat pills positions
    stat_x1 = width - 455
    stat_x2 = width - 305
    stat_x3 = width - 155

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">
  <defs>
    <linearGradient id="borderGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#7C3AED"/>
      <stop offset="50%" stop-color="#00D4FF"/>
      <stop offset="100%" stop-color="#9D4EDD"/>
    </linearGradient>
    <radialGradient id="ambientPurple" cx="15%" cy="20%" r="45%">
      <stop offset="0%" stop-color="#7C3AED" stop-opacity="0.18"/>
      <stop offset="100%" stop-color="#7C3AED" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="ambientBlue" cx="88%" cy="80%" r="40%">
      <stop offset="0%" stop-color="#00D4FF" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="#00D4FF" stop-opacity="0"/>
    </radialGradient>
    <filter id="cyanGlow" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="2.2" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <style>
      .title {{
        font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif;
        font-size: 18px;
        font-weight: 700;
        fill: {TEXT_PRIMARY};
      }}
      .sub {{
        font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif;
        font-size: 12px;
        fill: {TEXT_MUTED};
      }}
      .label {{
        font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif;
        font-size: 10.5px;
        fill: #8B93C9;
      }}
      .stat-val {{
        font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif;
        font-size: 15px;
        font-weight: 700;
        fill: {ACCENT_BLUE};
      }}
      .stat-lbl {{
        font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif;
        font-size: 10px;
        font-weight: 600;
        fill: {TEXT_MUTED};
        letter-spacing: 0.6px;
      }}
      .peak {{
        animation: pulsePeak 2.8s ease-in-out infinite;
      }}
      @keyframes pulsePeak {{
        0%, 100% {{ opacity: 0.85; }}
        50% {{ opacity: 1; }}
      }}
    </style>
  </defs>

  <!-- Card Background -->
  <rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="14" fill="{BG}" stroke="url(#borderGrad)" stroke-width="1.6"/>
  <rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="14" fill="url(#ambientPurple)"/>
  <rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="14" fill="url(#ambientBlue)"/>

  <!-- Header -->
  <circle cx="30" cy="34" r="5" fill="{ACCENT_BLUE}" filter="url(#cyanGlow)"/>
  <text x="44" y="39" class="title">Contribution Matrix</text>
  <text x="44" y="57" class="sub">{total} contributions in the last year  •  @{USERNAME}</text>

  <!-- Stat Pills -->
  <rect x="{stat_x1}" y="20" width="136" height="44" rx="10" fill="{CARD_INNER}" stroke="#7C3AED" stroke-opacity="0.55" stroke-width="1"/>
  <text x="{stat_x1 + 68}" y="39" text-anchor="middle" class="stat-val">{active_days} days</text>
  <text x="{stat_x1 + 68}" y="54" text-anchor="middle" class="stat-lbl">ACTIVE DAYS</text>

  <rect x="{stat_x2}" y="20" width="136" height="44" rx="10" fill="{CARD_INNER}" stroke="#00D4FF" stroke-opacity="0.55" stroke-width="1"/>
  <text x="{stat_x2 + 68}" y="39" text-anchor="middle" class="stat-val">{current_streak} days</text>
  <text x="{stat_x2 + 68}" y="54" text-anchor="middle" class="stat-lbl">CURRENT STREAK</text>

  <rect x="{stat_x3}" y="20" width="130" height="44" rx="10" fill="{CARD_INNER}" stroke="#9D4EDD" stroke-opacity="0.55" stroke-width="1"/>
  <text x="{stat_x3 + 65}" y="39" text-anchor="middle" class="stat-val">{longest_streak} days</text>
  <text x="{stat_x3 + 65}" y="54" text-anchor="middle" class="stat-lbl">LONGEST STREAK</text>

  <!-- Inner Grid Frame -->
  <rect x="18" y="76" width="{width - 36}" height="{7 * step + 34}" rx="10" fill="{CARD_INNER}" fill-opacity="0.7" stroke="#2E2559" stroke-width="1"/>

  <!-- Month & Weekday Labels -->
  {''.join(month_labels)}
  {''.join(day_labels)}

  <!-- Heatmap Squares -->
  {''.join(rects)}

  <!-- Footer Metadata & Legend -->
  <text x="26" y="{legend_y + 10}" class="label">⚡ Live synced via GitHub Actions  •  Updated {updated}</text>
  {''.join(legend_items)}
</svg>
"""


def main() -> None:
    calendar = fetch_calendar()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(render_svg(calendar), encoding="utf-8")
    print(f"Wrote {OUTPUT_PATH} ({calendar['totalContributions']} total contributions)")


if __name__ == "__main__":
    main()
