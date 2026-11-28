#!/usr/bin/env python3
"""Generate Light/Dark GitHub stats and 52-week contribution SVGs using stdlib only."""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import subprocess
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GH_USER", "parsa84-pb")
OUT_DIR = Path(__file__).resolve().parent.parent / "assets"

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

THEMES = {
    "light": {
        "bg": "#ffffff",
        "border": "#d0d7de",
        "title": "#1f2328",
        "text": "#1f2328",
        "muted": "#656d76",
        "accent": "#0969da",
        "track": "#eaeef2",
        "levels": {
            "NONE": "#ebedf0",
            "FIRST_QUARTILE": "#9be9a8",
            "SECOND_QUARTILE": "#40c463",
            "THIRD_QUARTILE": "#30a14e",
            "FOURTH_QUARTILE": "#216e39",
        },
    },
    "dark": {
        "bg": "#0d1117",
        "border": "#30363d",
        "title": "#e6edf3",
        "text": "#e6edf3",
        "muted": "#8b949e",
        "accent": "#58a6ff",
        "track": "#21262d",
        "levels": {
            "NONE": "#161b22",
            "FIRST_QUARTILE": "#0e4429",
            "SECOND_QUARTILE": "#006d32",
            "THIRD_QUARTILE": "#26a641",
            "FOURTH_QUARTILE": "#39d353",
        },
    },
}

FALLBACK_LANG_COLORS = {
    "Python": "#3572A5",
    "JavaScript": "#f1e05a",
    "TypeScript": "#3178c6",
    "C": "#555555",
    "C++": "#f34b7d",
    "VHDL": "#adb2cb",
    "Assembly": "#6E4C13",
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
                    "color": lang_colors.get(name, FALLBACK_LANG_COLORS.get(name, "#8b949e")),
                }
            )
        else:
            other_bytes += val
    if other_bytes > 0:
        top_langs.append(
            {
                "name": "Other",
                "pct": other_bytes * 100.0 / total_lang_bytes,
                "color": "#8b949e",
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
        "top_langs": top_langs,
        "weeks": weeks,
        "rolling_52w_contribs": cal["totalContributions"],
        "active_days_52w": active_days,
        "updated_date": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
    }


def render_stats_svg(m: dict, theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 840, 218

    scope_note = "public + private" if m["has_private_access"] else "public scope"
    rows = [
        (f"Contributions ({m['created_year']}–{m['current_year']})", f"{m['all_time_contribs']:,}"),
        (f"Contributions ({m['current_year']})", f"{m['ytd_contribs']:,}"),
        ("Repositories (non-fork)", f"{m['repo_count']:,}"),
        ("Stars Earned", f"{m['total_stars']:,}"),
        ("Active Days (52w)", f"{m['active_days_52w']:,}"),
    ]

    stat_lines = []
    for i, (label, val) in enumerate(rows):
        y = 74 + i * 26
        stat_lines.append(
            f'<text x="24" y="{y}" class="label">{html.escape(label)}</text>'
            f'<text x="360" y="{y}" text-anchor="end" class="value">{html.escape(val)}</text>'
        )

    # Stacked bar on right column (x=410..816, width=406)
    bar_x, bar_y, bar_w, bar_h = 410, 62, 406, 10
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

    # 2-column legend under bar
    legend_items = []
    for idx, lang in enumerate(m["top_langs"]):
        col = idx % 2
        row = idx // 2
        lx = 410 + col * 206
        ly = 96 + row * 24
        legend_items.append(
            f'<circle cx="{lx + 5}" cy="{ly - 4}" r="4.5" fill="{lang["color"]}" />'
            f'<text x="{lx + 16}" y="{ly}" class="label">{html.escape(lang["name"])}</text>'
            f'<text x="{lx + 190}" y="{ly}" text-anchor="end" class="muted-mono">{lang["pct"]:.1f}%</text>'
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{html.escape(m['username'])} GitHub overview and language breakdown">
  <style>
    .title {{ font: 600 14px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["title"]}; }}
    .label {{ font: 400 12.5px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["text"]}; }}
    .value {{ font: 600 12.5px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; fill: {t["title"]}; }}
    .muted-mono {{ font: 400 12px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; fill: {t["muted"]}; }}
    .footer {{ font: 400 11px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["muted"]}; }}
  </style>
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="6" fill="{t["bg"]}" stroke="{t["border"]}" />
  <text x="24" y="34" class="title">GitHub Activity</text>
  <text x="360" y="34" text-anchor="end" class="footer">{html.escape(scope_note)}</text>
  <line x1="24" y1="46" x2="360" y2="46" stroke="{t["border"]}" stroke-width="1" />
  {''.join(stat_lines)}

  <line x1="385" y1="22" x2="385" y2="{h - 22}" stroke="{t["border"]}" stroke-width="1" />

  <text x="410" y="34" class="title">Code Languages</text>
  <text x="816" y="34" text-anchor="end" class="footer">capped 100 KB/repo · excl. notebooks/markup</text>
  <clipPath id="bar-clip">
    <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5" />
  </clipPath>
  <g clip-path="url(#bar-clip)">
    <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" fill="{t["track"]}" />
    {''.join(bar_segments)}
  </g>
  {''.join(legend_items)}
  <text x="816" y="{h - 16}" text-anchor="end" class="footer">Updated {m["updated_date"]} UTC</text>
</svg>
'''


def render_activity_svg(m: dict, theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 840, 168

    weeks = m["weeks"]
    cell = 11
    gap = 4
    step = cell + gap  # 15px * 52 = 780px
    origin_x = 30
    origin_y = 48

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
            fill = t["levels"].get(day["contributionLevel"], t["levels"]["NONE"])
            cnt = day["contributionCount"]
            cells.append(
                f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{fill}">'
                f'<title>{day["date"]}: {cnt} contribution{"s" if cnt != 1 else ""}</title></rect>'
            )

    legend_levels = [
        t["levels"]["NONE"],
        t["levels"]["FIRST_QUARTILE"],
        t["levels"]["SECOND_QUARTILE"],
        t["levels"]["THIRD_QUARTILE"],
        t["levels"]["FOURTH_QUARTILE"],
    ]
    legend_rects = []
    lx_start = 724
    ly = 156 - 10
    for i, col in enumerate(legend_levels):
        legend_rects.append(
            f'<rect x="{lx_start + i * 14}" y="{ly}" width="10" height="10" rx="2" fill="{col}" />'
        )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="52-week contribution heatmap">
  <style>
    .title {{ font: 600 13.5px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["title"]}; }}
    .footer {{ font: 400 10.5px -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; fill: {t["muted"]}; }}
  </style>
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="6" fill="{t["bg"]}" stroke="{t["border"]}" />
  <text x="30" y="25" class="title">{m["rolling_52w_contribs"]:,} contributions in the last 52 weeks</text>
  <text x="806" y="25" text-anchor="end" class="footer">{m["active_days_52w"]} active days</text>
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
    for theme in ("light", "dark"):
        (OUT_DIR / f"stats-{theme}.svg").write_text(
            render_stats_svg(metrics, theme), encoding="utf-8"
        )
        (OUT_DIR / f"activity-{theme}.svg").write_text(
            render_activity_svg(metrics, theme), encoding="utf-8"
        )
    print(
        f"Generated SVGs in {OUT_DIR}: "
        f"all_time={metrics['all_time_contribs']}, "
        f"ytd={metrics['ytd_contribs']}, "
        f"stars={metrics['total_stars']}, "
        f"repos={metrics['repo_count']}, "
        f"52w={metrics['rolling_52w_contribs']}"
    )


if __name__ == "__main__":
    main()
