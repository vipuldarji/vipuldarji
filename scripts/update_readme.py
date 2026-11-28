#!/usr/bin/env python3
"""
Auto-Update README Script
Fetches live GitHub stats and injects them into the README
between <!-- DYNAMIC-SECTION:START --> and <!-- DYNAMIC-SECTION:END --> markers.
"""

import os
import re
import requests
from datetime import datetime, timezone

GITHUB_USERNAME = os.environ.get("GITHUB_USERNAME", "vipuldarji")
GITHUB_TOKEN    = os.environ.get("GITHUB_TOKEN", "")
README_PATH     = "README.md"

HEADERS = {"Authorization": f"token {GITHUB_TOKEN}"} if GITHUB_TOKEN else {}


def fetch_github_stats():
    """Fetch public GitHub stats for the user via REST API."""
    url  = f"https://api.github.com/users/{GITHUB_USERNAME}"
    resp = requests.get(url, headers=HEADERS, timeout=10)
    if resp.status_code != 200:
        print(f"⚠️  GitHub API returned {resp.status_code}")
        return {}
    return resp.json()


def fetch_repo_stats():
    """Fetch all public repos and aggregate star count."""
    repos    = []
    page     = 1
    per_page = 100
    while True:
        url  = f"https://api.github.com/users/{GITHUB_USERNAME}/repos?per_page={per_page}&page={page}"
        resp = requests.get(url, headers=HEADERS, timeout=10)
        if resp.status_code != 200:
            break
        data = resp.json()
        if not data:
            break
        repos.extend(data)
        if len(data) < per_page:
            break
        page += 1

    total_stars = sum(r.get("stargazers_count", 0) for r in repos)
    total_forks = sum(r.get("forks_count", 0) for r in repos)
    return {
        "repo_count":   len(repos),
        "total_stars":  total_stars,
        "total_forks":  total_forks,
    }


def build_dynamic_section(user_data: dict, repo_data: dict) -> str:
    """Build the markdown string for the dynamic section."""
    now        = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    followers  = user_data.get("followers", "—")
    following  = user_data.get("following", "—")
    repos      = repo_data.get("repo_count", "—")
    stars      = repo_data.get("total_stars", "—")
    forks      = repo_data.get("total_forks", "—")

    return f"""## 🤖 Auto-Updated Stats
> 🕐 Last refreshed: **{now}** via GitHub Actions

<div align="center">

[![GitHub followers](https://img.shields.io/badge/👥_Followers-{followers}-00D9FF?style=for-the-badge&labelColor=0d1117)](https://github.com/{GITHUB_USERNAME})
[![GitHub following](https://img.shields.io/badge/➡️_Following-{following}-9945FF?style=for-the-badge&labelColor=0d1117)](https://github.com/{GITHUB_USERNAME})
[![Public Repos](https://img.shields.io/badge/📦_Repos-{repos}-FFD700?style=for-the-badge&labelColor=0d1117)](https://github.com/{GITHUB_USERNAME}?tab=repositories)
[![Total Stars](https://img.shields.io/badge/⭐_Stars-{stars}-FF6B6B?style=for-the-badge&labelColor=0d1117)](https://github.com/{GITHUB_USERNAME})
[![Total Forks](https://img.shields.io/badge/🍴_Forks-{forks}-00ff41?style=for-the-badge&labelColor=0d1117)](https://github.com/{GITHUB_USERNAME})

</div>"""


def update_readme(new_section: str):
    """Replace content between the dynamic markers in README.md."""
    with open(README_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    start_marker = "<!-- DYNAMIC-SECTION:START -->"
    end_marker   = "<!-- DYNAMIC-SECTION:END -->"
    pattern      = re.compile(
        rf"{re.escape(start_marker)}.*?{re.escape(end_marker)}",
        re.DOTALL,
    )

    replacement = (
        f"{start_marker}\n"
        f"<!-- This section is auto-updated by GitHub Actions every day at midnight UTC -->\n\n"
        f"{new_section}\n\n"
        f"{end_marker}"
    )

    if re.search(pattern, content):
        updated = re.sub(pattern, replacement, content)
    else:
        print("⚠️  Markers not found — appending section to end of README.")
        updated = content + f"\n\n{replacement}\n"

    with open(README_PATH, "w", encoding="utf-8") as f:
        f.write(updated)

    print(f"✅ README updated successfully at {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")


if __name__ == "__main__":
    print(f"🔍 Fetching stats for @{GITHUB_USERNAME}...")
    user_info = fetch_github_stats()
    repo_info = fetch_repo_stats()
    section   = build_dynamic_section(user_info, repo_info)
    update_readme(section)
    print("🚀 Done!")
