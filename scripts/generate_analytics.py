#!/usr/bin/env python3
"""
Generate private-aware GitHub Stats (dist/stats.svg) and Most Used Languages
(dist/langs.svg) using GitHub's GraphQL API with GH_PAT.
"""

import os
import json
import requests
from datetime import datetime, timezone

GITHUB_USERNAME = os.environ.get("GITHUB_USERNAME", "vipuldarji")
GITHUB_TOKEN    = os.environ.get("GITHUB_TOKEN", "")
HEADERS = {
    "Authorization": f"Bearer {GITHUB_TOKEN}",
    "Content-Type": "application/json",
} if GITHUB_TOKEN else {}

os.makedirs("dist", exist_ok=True)


def graphql(query: str, variables: dict = None) -> dict:
    """Execute a GitHub GraphQL query."""
    resp = requests.post(
        "https://api.github.com/graphql",
        headers=HEADERS,
        json={"query": query, "variables": variables or {}},
        timeout=15,
    )
    if not resp.ok:
        print(f"⚠️ GraphQL error {resp.status_code}: {resp.text[:200]}")
        return {}
    data = resp.json()
    if "errors" in data:
        print(f"⚠️ GraphQL errors: {data['errors']}")
    return data.get("data", {})


def fetch_all_stats() -> dict:
    """Fetch repos, languages, and all-time contributions via GraphQL."""
    base_query = """
    query {
      viewer {
        name
        login
        createdAt
        followers { totalCount }
        repositories(first: 100, ownerAffiliations: OWNER) {
          totalCount
          nodes {
            isPrivate
            stargazerCount
            forkCount
            languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node { name color }
              }
            }
          }
        }
        contributionsCollection {
          totalCommitContributions
          restrictedContributionsCount
          totalPullRequestContributions
          totalIssueContributions
        }
      }
    }
    """
    data = graphql(base_query)
    viewer = data.get("viewer")
    if not viewer:
        return {}

    created_year = int(viewer["createdAt"][:4])
    current_year = datetime.now(timezone.utc).year

    # Sum all-time contributions (public + private) year by year
    total_commits = 0
    total_prs = 0
    total_issues = 0
    for year in range(created_year, current_year + 1):
        yr_query = """
        query($from: DateTime!, $to: DateTime!) {
          viewer {
            contributionsCollection(from: $from, to: $to) {
              totalCommitContributions
              restrictedContributionsCount
              totalPullRequestContributions
              totalIssueContributions
            }
          }
        }
        """
        yr_data = graphql(yr_query, {
            "from": f"{year}-01-01T00:00:00Z",
            "to": f"{year}-12-31T23:59:59Z",
        })
        cc = yr_data.get("viewer", {}).get("contributionsCollection", {})
        total_commits += cc.get("totalCommitContributions", 0) + cc.get("restrictedContributionsCount", 0)
        total_prs += cc.get("totalPullRequestContributions", 0)
        total_issues += cc.get("totalIssueContributions", 0)

    repos = viewer.get("repositories", {}).get("nodes", [])
    total_repos = viewer.get("repositories", {}).get("totalCount", len(repos))
    private_repos = sum(1 for r in repos if r.get("isPrivate"))
    total_stars = sum(r.get("stargazerCount", 0) for r in repos)
    total_forks = sum(r.get("forkCount", 0) for r in repos)

    langs = {}
    for r in repos:
        for edge in r.get("languages", {}).get("edges", []):
            name = edge["node"]["name"]
            color = edge["node"]["color"] or "#8b949e"
            if name not in langs:
                langs[name] = {"size": 0, "color": color}
            langs[name]["size"] += edge["size"]

    top_langs = sorted(langs.items(), key=lambda x: x[1]["size"], reverse=True)[:8]

    return {
        "name": viewer.get("name") or GITHUB_USERNAME,
        "total_repos": total_repos,
        "private_repos": private_repos,
        "total_stars": total_stars,
        "total_forks": total_forks,
        "total_commits": total_commits,
        "total_prs": total_prs,
        "total_issues": total_issues,
        "followers": viewer.get("followers", {}).get("totalCount", 0),
        "top_langs": top_langs,
    }


def compute_grade(stats: dict) -> tuple:
    """Compute developer grade and ring progress (0..1)."""
    score = (
        stats["total_commits"] * 1.0
        + stats["total_repos"] * 15
        + stats["total_stars"] * 25
        + stats["total_prs"] * 20
        + stats["followers"] * 10
    )
    if score >= 2000:
        return "S+", 0.95
    if score >= 1200:
        return "A+", 0.88
    if score >= 700:
        return "A", 0.80
    if score >= 400:
        return "B+", 0.70
    if score >= 200:
        return "B", 0.58
    return "C+", 0.45


def render_stats_svg(stats: dict) -> str:
    """Render TokyoNight-themed GitHub Stats SVG matching github-readme-stats."""
    grade, progress = compute_grade(stats)
    radius = 40
    circumference = 2 * 3.14159265 * radius
    dashoffset = circumference * (1 - progress)

    rows = [
        ("⭐", "Total Stars Earned:", f"{stats['total_stars']:,}"),
        ("🔄", "Total Commits (All-Time):", f"{stats['total_commits']:,}"),
        ("📦", f"Total Repos ({stats['private_repos']} Private):", f"{stats['total_repos']:,}"),
        ("🔀", "Total PRs:", f"{stats['total_prs']:,}"),
        ("🐛", "Total Issues:", f"{stats['total_issues']:,}"),
    ]

    rows_svg = ""
    y = 66
    for icon, label, val in rows:
        rows_svg += f"""
  <text x="25" y="{y}" font-size="13" fill="#00D9FF" font-family="Segoe UI, Ubuntu, sans-serif">{icon}</text>
  <text x="48" y="{y}" font-size="13" font-weight="600" fill="#a9b1d6" font-family="Segoe UI, Ubuntu, sans-serif">{label}</text>
  <text x="275" y="{y}" font-size="13" font-weight="700" text-anchor="end" fill="#ffffff" font-family="Segoe UI, Ubuntu, sans-serif">{val}</text>"""
        y += 26

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="467" height="205" viewBox="0 0 467 205">
  <rect x="0.5" y="0.5" rx="6" width="466" height="204" fill="#0D1117" stroke="#1f2937"/>
  <text x="25" y="34" font-size="17" font-weight="700" fill="#00D9FF" font-family="Segoe UI, Ubuntu, sans-serif">{stats['name']}'s GitHub Stats</text>
  {rows_svg}
  <g transform="translate(382, 112)">
    <circle cx="0" cy="0" r="{radius}" fill="none" stroke="#1f2937" stroke-width="6"/>
    <circle cx="0" cy="0" r="{radius}" fill="none" stroke="#00D9FF" stroke-width="6"
            stroke-dasharray="{circumference:.2f}" stroke-dashoffset="{dashoffset:.2f}"
            stroke-linecap="round" transform="rotate(-90)"/>
    <text x="0" y="7" font-size="24" font-weight="800" text-anchor="middle" fill="#00D9FF" font-family="Segoe UI, Ubuntu, sans-serif">{grade}</text>
  </g>
</svg>"""


def render_langs_svg(stats: dict) -> str:
    """Render TokyoNight-themed Most Used Languages SVG across all repos."""
    top_langs = stats["top_langs"]
    total_size = sum(info["size"] for _, info in top_langs) or 1

    bar_width = 310
    bar_x = 25
    bar_y = 54
    cur_x = bar_x
    bar_svg = ""
    for i, (name, info) in enumerate(top_langs):
        w = (info["size"] / total_size) * bar_width
        bar_svg += f'<rect x="{cur_x:.2f}" y="{bar_y}" width="{w:.2f}" height="8" fill="{info["color"]}"/>'
        cur_x += w

    legend_svg = ""
    for i, (name, info) in enumerate(top_langs):
        pct = (info["size"] / total_size) * 100
        col = i % 2
        row = i // 2
        lx = 25 + col * 165
        ly = 88 + row * 25
        legend_svg += f"""
  <circle cx="{lx + 5}" cy="{ly - 4}" r="5" fill="{info['color']}"/>
  <text x="{lx + 16}" y="{ly}" font-size="12" fill="#a9b1d6" font-family="Segoe UI, Ubuntu, sans-serif">{name} <tspan fill="#ffffff" font-weight="600">{pct:.2f}%</tspan></text>"""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="360" height="205" viewBox="0 0 360 205">
  <defs>
    <clipPath id="bar-clip">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_width}" height="8" rx="4"/>
    </clipPath>
  </defs>
  <rect x="0.5" y="0.5" rx="6" width="359" height="204" fill="#0D1117" stroke="#1f2937"/>
  <text x="25" y="34" font-size="17" font-weight="700" fill="#00D9FF" font-family="Segoe UI, Ubuntu, sans-serif">Most Used Languages</text>
  <g clip-path="url(#bar-clip)">
    {bar_svg}
  </g>
  {legend_svg}
</svg>"""


if __name__ == "__main__":
    if not GITHUB_TOKEN:
        print("⚠️ GITHUB_TOKEN not set; cannot query GraphQL.")
        raise SystemExit(1)

    print(f"🔍 Fetching private-aware GraphQL analytics for @{GITHUB_USERNAME}...")
    stats = fetch_all_stats()
    if not stats:
        raise SystemExit(1)

    print(f"  → {stats['total_repos']} repos ({stats['private_repos']} private) | {stats['total_commits']} commits")
    with open("dist/stats.svg", "w", encoding="utf-8") as f:
        f.write(render_stats_svg(stats))
    with open("dist/langs.svg", "w", encoding="utf-8") as f:
        f.write(render_langs_svg(stats))
    print("✅ dist/stats.svg and dist/langs.svg generated!")
