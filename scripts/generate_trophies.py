#!/usr/bin/env python3
"""
Generate a GitHub Trophies SVG and save it to dist/trophies.svg.
Uses the GitHub API to calculate trophy values, then renders a clean
dark-theme SVG that is served from the repo's `output` branch.
"""

import os
import requests
import json

GITHUB_USERNAME = os.environ.get("GITHUB_USERNAME", "vipuldarji")
GITHUB_TOKEN    = os.environ.get("GITHUB_TOKEN", "")
HEADERS = {
    "Authorization": f"token {GITHUB_TOKEN}",
    "Accept": "application/vnd.github.v3+json",
} if GITHUB_TOKEN else {}

os.makedirs("dist", exist_ok=True)


def fetch_user():
    """Fetch authenticated user data — includes private counts when PAT is set."""
    # /user returns private repo count etc. when using PAT; /users/:name is public only
    url = "https://api.github.com/user" if GITHUB_TOKEN else f"https://api.github.com/users/{GITHUB_USERNAME}"
    r   = requests.get(url, headers=HEADERS, timeout=10)
    return r.json() if r.ok else {}


def fetch_repos():
    """Fetch ALL repos (public + private) using PAT with repo scope, or public only."""
    repos, page = [], 1
    per_page    = 100
    # /user/repos with affiliation=owner returns private repos when PAT has repo scope
    endpoint = "https://api.github.com/user/repos" if GITHUB_TOKEN else f"https://api.github.com/users/{GITHUB_USERNAME}/repos"
    while True:
        r = requests.get(
            f"{endpoint}?per_page={per_page}&page={page}&affiliation=owner",
            headers=HEADERS, timeout=10
        )
        if not r.ok:
            # fallback to public repos endpoint
            r = requests.get(
                f"https://api.github.com/users/{GITHUB_USERNAME}/repos?per_page={per_page}&page={page}",
                headers=HEADERS, timeout=10
            )
            if not r.ok: break
        data = r.json()
        if not data: break
        repos.extend(data)
        if len(data) < per_page: break
        page += 1
    return repos


def medal(value, thresholds):
    """Return (rank_label, rank_color) based on value vs descending thresholds."""
    labels = ["SSS", "SS", "S", "AAA", "AA", "A", "B", "C"]
    colors = {
        "SSS": "#FFD700", "SS": "#C0C0C0", "S": "#CD7F32",
        "AAA": "#00D9FF", "AA": "#9945FF", "A": "#00ff41",
        "B": "#6DB33F",   "C": "#888888",
    }
    for label, threshold in zip(labels, thresholds):
        if value >= threshold:
            return label, colors[label]
    return "C", colors["C"]


def compute_trophies(user, repos):
    total_stars   = sum(r.get("stargazers_count", 0) for r in repos)
    total_forks   = sum(r.get("forks_count", 0) for r in repos)
    followers     = user.get("followers", 0)
    public_repos  = user.get("public_repos", 0)
    total_commits = user.get("total_private_repos", 0)  # approximation

    trophies = [
        {
            "title": "Stars",
            "icon": "⭐",
            "value": total_stars,
            # SSS, SS, S, AAA, AA, A, B, C
            "thresholds": [500, 200, 100, 50, 20, 5, 1, 0],
        },
        {
            "title": "Followers",
            "icon": "👥",
            "value": followers,
            "thresholds": [500, 200, 100, 50, 20, 10, 2, 0],
        },
        {
            "title": "Forks",
            "icon": "🍴",
            "value": total_forks,
            "thresholds": [300, 100, 50, 20, 10, 5, 1, 0],
        },
        {
            "title": "Repos",
            "icon": "📦",
            "value": public_repos,
            "thresholds": [80, 50, 30, 20, 15, 10, 5, 0],
        },
        {
            "title": "Experience",
            "icon": "💼",
            "value": public_repos + followers,  # composite growth metric
            "thresholds": [200, 100, 50, 25, 15, 10, 5, 0],
        },
        {
            "title": "Profile",
            "icon": "🌟",
            "value": followers + total_stars + public_repos,
            "thresholds": [300, 150, 75, 30, 15, 10, 5, 0],
        },
    ]

    result = []
    for t in trophies:
        rank_label, rank_color = medal(t["value"], t["thresholds"])
        result.append({**t, "rank": rank_label, "color": rank_color})
    return result


def render_svg(trophies):
    cols     = 3
    card_w   = 180
    card_h   = 130
    padding  = 16
    total_w  = cols * card_w + (cols + 1) * padding
    rows     = (len(trophies) + cols - 1) // cols
    total_h  = rows * card_h + (rows + 1) * padding + 50  # +50 for title

    cards_svg = ""
    for i, t in enumerate(trophies):
        col = i % cols
        row = i // cols
        x   = padding + col * (card_w + padding)
        y   = 50 + padding + row * (card_h + padding)

        cards_svg += f"""
  <!-- {t['title']} Trophy -->
  <rect x="{x}" y="{y}" width="{card_w}" height="{card_h}" rx="12" ry="12"
        fill="#161B22" stroke="{t['color']}" stroke-width="1.5" opacity="0.9"/>
  <text x="{x + card_w//2}" y="{y + 32}" font-size="28" text-anchor="middle">{t['icon']}</text>
  <text x="{x + card_w//2}" y="{y + 58}" font-size="11" text-anchor="middle"
        fill="#8B949E" font-family="Segoe UI,sans-serif">{t['title']}</text>
  <text x="{x + card_w//2}" y="{y + 82}" font-size="22" font-weight="bold"
        text-anchor="middle" fill="{t['color']}" font-family="Segoe UI,sans-serif">{t['rank']}</text>
  <text x="{x + card_w//2}" y="{y + 102}" font-size="11" text-anchor="middle"
        fill="#8B949E" font-family="Segoe UI,sans-serif">{t['value']:,}</text>
"""

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="{total_h}"
     viewBox="0 0 {total_w} {total_h}">
  <rect width="{total_w}" height="{total_h}" rx="16" ry="16" fill="#0D1117"/>
  <text x="{total_w//2}" y="34" font-size="16" font-weight="bold" text-anchor="middle"
        fill="#00D9FF" font-family="Segoe UI,sans-serif">🏆 GitHub Trophies — @{GITHUB_USERNAME}</text>
{cards_svg}
</svg>"""
    return svg


if __name__ == "__main__":
    print(f"🔍 Fetching data for @{GITHUB_USERNAME}...")
    user  = fetch_user()
    repos = fetch_repos()

    print(f"  → {user.get('public_repos', 0)} repos | {user.get('followers', 0)} followers")
    trophies = compute_trophies(user, repos)
    svg      = render_svg(trophies)

    with open("dist/trophies.svg", "w", encoding="utf-8") as f:
        f.write(svg)

    print("✅ dist/trophies.svg generated successfully!")
