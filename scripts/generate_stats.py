#!/usr/bin/env python3
"""Generate theme-matched GitHub analytics SVGs in assets/stats/ using stdlib only."""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import subprocess
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GH_USER", "parsa84-pb")
OUT_DIR = Path(__file__).resolve().parent.parent / "assets" / "stats"

EXCLUDE_LANGS = {
    "Jupyter Notebook",
    "HTML",
    "CSS",
    "XSLT",
    "Jinja",
    "GAP",
    "PowerShell",
    "Batchfile",
    "Makefile",
    "Dockerfile",
    "Tcl",
    "Shell",
}
LANG_CAP_BYTES = 100_000

PALETTE = {
    "bg": "#0d1117",
    "bg2": "#111827",
    "border": "#1f2937",
    "title": "#f8fafc",
    "text": "#cbd5e1",
    "muted": "#64748b",
    "teal": "#22d3ee",
    "teal_dim": "#06b6d4",
    "amber": "#fbbf24",
    "amber_dim": "#f59e0b",
    "track": "#1e293b",
    "levels": {
        "NONE": "#161b22",
        "FIRST_QUARTILE": "#164e63",
        "SECOND_QUARTILE": "#0891b2",
        "THIRD_QUARTILE": "#06b6d4",
        "FOURTH_QUARTILE": "#22d3ee",
    },
}

FALLBACK_LANG_COLORS = {
    "Python": "#3572A5",
    "JavaScript": "#f1e05a",
    "TypeScript": "#3178c6",
    "C": "#94a3b8",
    "C++": "#f472b6",
    "VHDL": "#fbbf24",
    "Assembly": "#22d3ee",
}


def get_token() -> str:
    for key in ("GH_STATS_TOKEN", "GH_TOKEN", "GITHUB_TOKEN"):
        val = os.environ.get(key, "").strip()
        if val:
            return val
    proc = subprocess.run(
        ["git", "credential", "fill"],
        input="protocol=https\nhost=github.com\n\n",
        text=True,
        capture_output=True,
    )
    for line in proc.stdout.splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1].strip()
    raise RuntimeError("No GitHub token found in environment or git credentials.")


def graphql(token: str, query: str, variables: dict | None = None) -> dict:
    payload = json.dumps({"query": query, "variables": variables or {}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": f"{USERNAME}-profile-stats",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GraphQL error: {data['errors']}")
    return data["data"]


def compute_streaks(all_days: list[dict]) -> tuple[int, int]:
    """Compute (current_streak, longest_streak) from chronological contributionDays."""
    if not all_days:
        return 0, 0
    longest = 0
    cur = 0
    for d in all_days:
        if d["contributionCount"] > 0:
            cur += 1
            if cur > longest:
                longest = cur
        else:
            cur = 0

    # Current streak: allow today to be 0 if yesterday had contributions
    today_str = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    filtered = [d for d in all_days if d["date"] <= today_str]
    current_streak = 0
    for idx in range(len(filtered) - 1, -1, -1):
        cnt = filtered[idx]["contributionCount"]
        if cnt > 0:
            current_streak += 1
        elif idx == len(filtered) - 1 and filtered[idx]["date"] == today_str:
            continue
        else:
            break
    return current_streak, longest


def fetch_metrics(token: str) -> dict:
    q_profile = """
    query($login: String!) {
      user(login: $login) {
        createdAt
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
          totalCount
          nodes {
            name
            isPrivate
            stargazerCount
            languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node { name color }
              }
            }
          }
        }
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
                contributionLevel
              }
            }
          }
        }
      }
    }
    """
    user = graphql(token, q_profile, {"login": USERNAME})["user"]
    created_year = int(user["createdAt"][:4])
    current_year = dt.datetime.now(dt.timezone.utc).year

    q_year = """
    query($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        contributionsCollection(from: $from, to: $to) {
          totalCommitContributions
          totalPullRequestContributions
          totalIssueContributions
          restrictedContributionsCount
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

    all_time_contribs = 0
    all_time_commits = 0
    all_time_restricted = 0
    all_time_prs = 0
    all_time_issues = 0
    ytd_contribs = 0
    day_map: dict[str, int] = {}

    for y in range(created_year, current_year + 1):
        c = graphql(
            token,
            q_year,
            {
                "login": USERNAME,
                "from": f"{y}-01-01T00:00:00Z",
                "to": f"{y}-12-31T23:59:59Z",
            },
        )["user"]["contributionsCollection"]
        cal_total = c["contributionCalendar"]["totalContributions"]
        all_time_contribs += cal_total
        all_time_commits += c["totalCommitContributions"]
        all_time_restricted += c["restrictedContributionsCount"]
        all_time_prs += c["totalPullRequestContributions"]
        all_time_issues += c["totalIssueContributions"]
        if y == current_year:
            ytd_contribs = cal_total
        for w in c["contributionCalendar"]["weeks"]:
            for d in w["contributionDays"]:
                day_map[d["date"]] = max(day_map.get(d["date"], 0), d["contributionCount"])

    all_days = [{"date": k, "contributionCount": day_map[k]} for k in sorted(day_map)]
    current_streak, longest_streak = compute_streaks(all_days)

    repos = user["repositories"]["nodes"]
    total_stars = sum(r["stargazerCount"] for r in repos)
    repo_count = user["repositories"]["totalCount"]
    has_private_access = any(r["isPrivate"] for r in repos) or all_time_restricted > 0

    lang_bytes: dict[str, int] = {}
    lang_colors: dict[str, str] = {}
    for r in repos:
        for edge in r["languages"]["edges"]:
            name = edge["node"]["name"]
            if name in EXCLUDE_LANGS:
                continue
            lang_bytes[name] = lang_bytes.get(name, 0) + min(edge["size"], LANG_CAP_BYTES)
            if edge["node"].get("color"):
                lang_colors[name] = edge["node"]["color"]

    sorted_langs = sorted(lang_bytes.items(), key=lambda x: -x[1])
    total_lang_bytes = sum(v for _, v in sorted_langs) or 1
    top_langs = []
    other_bytes = 0
    for idx, (name, val) in enumerate(sorted_langs):
        if idx < 6:
            top_langs.append(
                {
                    "name": name,
                    "pct": val * 100.0 / total_lang_bytes,
                    "color": FALLBACK_LANG_COLORS.get(
                        name, lang_colors.get(name, "#94a3b8")
                    ),
                }
            )
        else:
            other_bytes += val
    if other_bytes > 0:
        top_langs.append(
            {
                "name": "Other",
                "pct": other_bytes * 100.0 / total_lang_bytes,
                "color": "#64748b",
            }
        )

    cal = user["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"][-52:]
    active_days = sum(
        1 for w in weeks for d in w["contributionDays"] if d["contributionCount"] > 0
    )

    return {
        "username": USERNAME,
        "created_year": created_year,
        "current_year": current_year,
        "all_time_contribs": all_time_contribs,
        "ytd_contribs": ytd_contribs,
        "all_time_commits": all_time_commits,
        "all_time_restricted": all_time_restricted,
        "all_time_prs": all_time_prs,
        "all_time_issues": all_time_issues,
        "total_stars": total_stars,
        "repo_count": repo_count,
        "has_private_access": has_private_access,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "top_langs": top_langs,
        "weeks": weeks,
        "rolling_52w_contribs": cal["totalContributions"],
        "active_days_52w": active_days,
        "updated_date": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
    }


def render_overview_svg(m: dict) -> str:
    p = PALETTE
    w, h = 412, 224
    scope_note = "public + private" if m["has_private_access"] else "public scope"

    rows = [
        (f"Contributions ({m['created_year']}–{m['current_year']})", f"{m['all_time_contribs']:,}", p["teal"]),
        (f"Contributions ({m['current_year']})", f"{m['ytd_contribs']:,}", p["amber"]),
        ("Current / Longest Streak", f"{m['current_streak']}d / {m['longest_streak']}d", p["teal"]),
        ("Repositories (non-fork)", f"{m['repo_count']:,}", p["title"]),
        ("Stars Earned / PRs", f"{m['total_stars']:,} / {m['all_time_prs']:,}", p["title"]),
    ]

    row_svg = []
    for i, (label, val, val_color) in enumerate(rows):
        y = 78 + i * 26
        row_svg.append(
            f'<circle cx="26" cy="{y - 4}" r="2.5" fill="{val_color}" opacity="0.85" />'
            f'<text x="38" y="{y}" class="label">{html.escape(label)}</text>'
            f'<text x="{w - 24}" y="{y}" text-anchor="end" class="value" fill="{val_color}">{html.escape(val)}</text>'
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="GitHub Stats Overview">
  <defs>
    <linearGradient id="ov-bar" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{p["teal_dim"]}" />
      <stop offset="100%" stop-color="{p["amber_dim"]}" />
    </linearGradient>
  </defs>
  <style>
    .title {{ font: 600 13.5px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {p["title"]}; }}
    .label {{ font: 400 12.5px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {p["text"]}; }}
    .value {{ font: 600 12.5px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }}
    .footer {{ font: 400 10.5px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; fill: {p["muted"]}; }}
  </style>
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" fill="{p["bg"]}" stroke="{p["border"]}" />
  <rect x="0.5" y="0.5" width="{w - 1}" height="3" rx="1.5" fill="url(#ov-bar)" />
  <text x="24" y="34" class="title">GitHub Overview</text>
  <text x="{w - 24}" y="34" text-anchor="end" class="footer">{html.escape(scope_note)}</text>
  <line x1="24" y1="48" x2="{w - 24}" y2="48" stroke="{p["border"]}" stroke-width="1" />
  {''.join(row_svg)}
  <text x="{w - 24}" y="{h - 14}" text-anchor="end" class="footer">updated {m["updated_date"]} UTC</text>
</svg>
'''


def render_languages_svg(m: dict) -> str:
    p = PALETTE
    w, h = 412, 224
    bar_x, bar_y, bar_w, bar_h = 24, 64, w - 48, 10

    bar_segments = []
    cur_x = float(bar_x)
    for idx, lang in enumerate(m["top_langs"]):
        seg_w = (lang["pct"] / 100.0) * bar_w
        if idx == len(m["top_langs"]) - 1:
            seg_w = (bar_x + bar_w) - cur_x
        bar_segments.append(
            f'<rect x="{cur_x:.2f}" y="{bar_y}" width="{max(seg_w, 0.5):.2f}" height="{bar_h}" fill="{lang["color"]}" />'
        )
        cur_x += seg_w

    legend_items = []
    for idx, lang in enumerate(m["top_langs"]):
        col = idx % 2
        row = idx // 2
        lx = 24 + col * 190
        ly = 104 + row * 28
        legend_items.append(
            f'<circle cx="{lx + 5}" cy="{ly - 4}" r="4.5" fill="{lang["color"]}" />'
            f'<text x="{lx + 16}" y="{ly}" class="label">{html.escape(lang["name"])}</text>'
            f'<text x="{lx + 172}" y="{ly}" text-anchor="end" class="value">{lang["pct"]:.1f}%</text>'
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Filtered Code Languages">
  <defs>
    <linearGradient id="lang-bar" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{p["amber_dim"]}" />
      <stop offset="100%" stop-color="{p["teal_dim"]}" />
    </linearGradient>
  </defs>
  <style>
    .title {{ font: 600 13.5px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {p["title"]}; }}
    .label {{ font: 400 12.5px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {p["text"]}; }}
    .value {{ font: 500 12px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; fill: {p["muted"]}; }}
    .footer {{ font: 400 10.5px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; fill: {p["muted"]}; }}
  </style>
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" fill="{p["bg"]}" stroke="{p["border"]}" />
  <rect x="0.5" y="0.5" width="{w - 1}" height="3" rx="1.5" fill="url(#lang-bar)" />
  <text x="24" y="34" class="title">Engineering Languages</text>
  <text x="{w - 24}" y="34" text-anchor="end" class="footer">capped 100 KB/repo</text>
  <clipPath id="bar-clip">
    <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5" />
  </clipPath>
  <g clip-path="url(#bar-clip)">
    <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" fill="{p["track"]}" />
    {''.join(bar_segments)}
  </g>
  {''.join(legend_items)}
  <text x="{w - 24}" y="{h - 14}" text-anchor="end" class="footer">excl. .ipynb outputs, HTML/CSS &amp; build artifacts</text>
</svg>
'''


def render_activity_svg(m: dict) -> str:
    p = PALETTE
    w, h = 840, 174
    weeks = m["weeks"]
    cell = 11
    gap = 4
    step = cell + gap
    origin_x = 30
    origin_y = 54

    cells = []
    month_labels = []
    last_month = None

    for wi, week in enumerate(weeks):
        days = week["contributionDays"]
        if days:
            first_date = dt.date.fromisoformat(days[0]["date"])
            if first_date.month != last_month and wi < 50:
                month_labels.append(
                    f'<text x="{origin_x + wi * step}" y="{origin_y - 8}" class="footer">{first_date.strftime("%b")}</text>'
                )
                last_month = first_date.month
        for di, day in enumerate(days):
            x = origin_x + wi * step
            y = origin_y + di * step
            fill = p["levels"].get(day["contributionLevel"], p["levels"]["NONE"])
            cnt = day["contributionCount"]
            cells.append(
                f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{fill}">'
                f'<title>{day["date"]}: {cnt} contribution{"s" if cnt != 1 else ""}</title></rect>'
            )

    legend_levels = [
        p["levels"]["NONE"],
        p["levels"]["FIRST_QUARTILE"],
        p["levels"]["SECOND_QUARTILE"],
        p["levels"]["THIRD_QUARTILE"],
        p["levels"]["FOURTH_QUARTILE"],
    ]
    legend_rects = []
    lx_start = 724
    ly = 156
    for i, col in enumerate(legend_levels):
        legend_rects.append(
            f'<rect x="{lx_start + i * 14}" y="{ly}" width="10" height="10" rx="2" fill="{col}" />'
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="52-week contribution heatmap">
  <defs>
    <linearGradient id="act-bar" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{p["teal_dim"]}" />
      <stop offset="100%" stop-color="{p["amber_dim"]}" />
    </linearGradient>
  </defs>
  <style>
    .title {{ font: 600 13.5px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {p["title"]}; }}
    .footer {{ font: 400 10.5px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; fill: {p["muted"]}; }}
  </style>
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" fill="{p["bg"]}" stroke="{p["border"]}" />
  <rect x="0.5" y="0.5" width="{w - 1}" height="3" rx="1.5" fill="url(#act-bar)" />
  <text x="30" y="30" class="title">{m["rolling_52w_contribs"]:,} contributions in the last 52 weeks</text>
  <text x="806" y="30" text-anchor="end" class="footer">{m["active_days_52w"]} active days</text>
  {''.join(month_labels)}
  {''.join(cells)}
  <text x="{lx_start - 8}" y="{ly + 9}" text-anchor="end" class="footer">Less</text>
  {''.join(legend_rects)}
  <text x="{lx_start + 5 * 14 + 4}" y="{ly + 9}" class="footer">More</text>
</svg>
'''


def main() -> None:
    token = get_token()
    metrics = fetch_metrics(token)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "stats-overview.svg").write_text(render_overview_svg(metrics), encoding="utf-8")
    (OUT_DIR / "top-languages.svg").write_text(render_languages_svg(metrics), encoding="utf-8")
    (OUT_DIR / "activity-graph.svg").write_text(render_activity_svg(metrics), encoding="utf-8")
    print(
        f"Generated SVGs in {OUT_DIR}: "
        f"all_time={metrics['all_time_contribs']}, "
        f"ytd={metrics['ytd_contribs']}, "
        f"streak={metrics['current_streak']}/{metrics['longest_streak']}, "
        f"stars={metrics['total_stars']}, "
        f"repos={metrics['repo_count']}, "
        f"52w={metrics['rolling_52w_contribs']}"
    )


if __name__ == "__main__":
    main()
