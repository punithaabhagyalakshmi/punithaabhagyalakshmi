#!/usr/bin/env python3
"""Auto-update the Featured Projects section in README.md from GitHub repos."""

from __future__ import annotations

import html
import json
import os
import re
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GH_USERNAME", "punithaabhagyalakshmi")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
README_PATH = Path("README.md")

START_MARKER = "<!-- FEATURED_PROJECTS:START -->"
END_MARKER = "<!-- FEATURED_PROJECTS:END -->"

FEATURED_COUNT = 4
MORE_BUILDS_COUNT = 6

# Optional display overrides for specific repos (title, emoji, live_badge, stack)
REPO_OVERRIDES: dict[str, dict] = {
    "BriefReady": {
        "title": "BriefReady",
        "emoji": "✨",
        "stack": ["TypeScript", "Python", "FastAPI", "PostgreSQL", "Gemini", "Groq"],
    },
    "StudyFlow": {
        "title": "StudyFlow AI",
        "emoji": "🎓",
        "stack": ["TypeScript", "React", "Tailwind", "Supabase", "AI SDK"],
    },
    "FreeFlow": {
        "title": "FreeFlow",
        "emoji": "🎨",
        "stack": ["TypeScript", "React", "MediaPipe", "Gemini", "Vite"],
    },
    "CareSync360-Smart-Hospital-Management-System": {
        "title": "CareSync360",
        "emoji": "🏥",
        "extra_badge": '<img src="./assets/badge-forgex.svg" alt="FORGEX 2026" />',
        "stack": ["Python", "Flask", "Firebase", "JavaScript", "HTML/CSS"],
    },
    "DigitalDistractionBreaker": {
        "label": "DigitalDistractionBreaker",
        "note": "(Snowstorm Hackathon)",
    },
    "punithaa-portfolio": {
        "label": "Portfolio Website",
    },
    "codealpha_python_tasks": {
        "label": "CodeAlpha Python Tasks",
    },
}

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(
      first: 100
      ownerAffiliations: OWNER
      privacy: PUBLIC
      isFork: false
      orderBy: { field: PUSHED_AT, direction: DESC }
    ) {
      nodes {
        name
        url
        description
        homepageUrl
        isArchived
        stargazerCount
        pushedAt
        createdAt
        primaryLanguage {
          name
        }
        languages(first: 5, orderBy: { field: SIZE, direction: DESC }) {
          nodes {
            name
          }
        }
        repositoryTopics(first: 6) {
          nodes {
            topic {
              name
            }
          }
        }
      }
    }
  }
}
"""


def _request_json(url: str, data: bytes | None = None) -> dict | list:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "featured-projects-updater",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    if data is not None:
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_repos() -> list[dict]:
    """Fetch public non-fork owned repositories sorted by most recently pushed."""
    if TOKEN:
        payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": USERNAME}}).encode("utf-8")
        raw = _request_json("https://api.github.com/graphql", data=payload)
        if "errors" in raw:
            raise RuntimeError(f"GraphQL errors: {raw['errors']}")
        nodes = raw["data"]["user"]["repositories"]["nodes"]
        repos = []
        for n in nodes:
            if n["name"].lower() == USERNAME.lower() or n.get("isArchived"):
                continue
            langs = [lang["name"] for lang in n.get("languages", {}).get("nodes", [])]
            topics = [t["topic"]["name"] for t in n.get("repositoryTopics", {}).get("nodes", [])]
            repos.append({
                "name": n["name"],
                "url": n["url"],
                "description": n.get("description") or "",
                "homepage": (n.get("homepageUrl") or "").strip(),
                "pushed_at": n.get("pushedAt") or "",
                "languages": langs,
                "topics": topics,
            })
        return repos

    # Unauthenticated REST fallback for local testing
    url = f"https://api.github.com/users/{USERNAME}/repos?type=owner&sort=pushed&direction=desc&per_page=100"
    raw_list = _request_json(url)
    repos = []
    for r in raw_list:
        if r.get("fork") or r.get("archived") or r["name"].lower() == USERNAME.lower():
            continue
        langs = [r["language"]] if r.get("language") else []
        repos.append({
            "name": r["name"],
            "url": r["html_url"],
            "description": r.get("description") or "",
            "homepage": (r.get("homepage") or "").strip(),
            "pushed_at": r.get("pushed_at") or "",
            "languages": langs,
            "topics": r.get("topics") or [],
        })
    return repos


def _format_card(repo: dict) -> str:
    name = repo["name"]
    override = REPO_OVERRIDES.get(name, {})
    title = html.escape(override.get("title", name))
    emoji = override.get("emoji", "🚀")

    badges = [
        f'<a href="{html.escape(repo["url"])}"><img src="./assets/badge-repo.svg" alt="View Repo" /></a>'
    ]
    if repo["homepage"]:
        badges.append(
            f'<a href="{html.escape(repo["homepage"])}"><img src="./assets/badge-live.svg" alt="Live Demo" /></a>'
        )
    elif override.get("extra_badge"):
        badges.append(override["extra_badge"])

    desc_raw = repo["description"].strip() or f"Built {title} — explore the source code and documentation on GitHub."
    desc = html.escape(desc_raw)

    stack = override.get("stack")
    if not stack:
        combined: list[str] = []
        for item in repo["languages"] + [t.replace("-", " ").title() for t in repo["topics"]]:
            if item and item.lower() not in {c.lower() for c in combined}:
                combined.append(item)
            if len(combined) >= 5:
                break
        stack = combined or ["GitHub"]

    stack_html = " ".join(f"<code>{html.escape(s)}</code>" for s in stack)
    badges_html = "&nbsp;\n        ".join(badges)

    return (
        '    <td width="50%" valign="top">\n'
        f'      <h3 align="center">{emoji} {title}</h3>\n'
        '      <p align="center">\n'
        f'        {badges_html}\n'
        '      </p>\n'
        f'      <p>{desc}</p>\n'
        f'      <p>{stack_html}</p>\n'
        '    </td>'
    )


def render_featured_section(repos: list[dict]) -> str:
    featured = repos[:FEATURED_COUNT]
    more = repos[FEATURED_COUNT : FEATURED_COUNT + MORE_BUILDS_COUNT]

    rows = []
    for i in range(0, len(featured), 2):
        pair = featured[i : i + 2]
        cells = "\n".join(_format_card(r) for r in pair)
        rows.append(f"  <tr>\n{cells}\n  </tr>")

    table_html = "<table>\n" + "\n".join(rows) + "\n</table>"

    more_html = ""
    if more:
        links = []
        for r in more:
            ov = REPO_OVERRIDES.get(r["name"], {})
            label = html.escape(ov.get("label", r["name"]))
            note = f' {html.escape(ov["note"])}' if ov.get("note") else ""
            links.append(f'<a href="{html.escape(r["url"])}">{label}</a>{note}')
        more_html = (
            "\n\n<p>\n"
            "  <sub>\n"
            "    <b>More Builds:</b>\n"
            "    " + " ·\n    ".join(links) + "\n"
            "  </sub>\n"
            "</p>"
        )

    return f'<div align="center">\n\n{table_html}{more_html}\n\n</div>'


def update_readme(section_html: str) -> bool:
    content = README_PATH.read_text(encoding="utf-8")
    pattern = re.compile(
        re.escape(START_MARKER) + r".*?" + re.escape(END_MARKER),
        re.DOTALL,
    )
    if not pattern.search(content):
        raise RuntimeError(f"Could not find {START_MARKER} ... {END_MARKER} in {README_PATH}")

    replacement = f"{START_MARKER}\n{section_html}\n{END_MARKER}"
    updated = pattern.sub(replacement, content, count=1)
    if updated == content:
        return False
    README_PATH.write_text(updated, encoding="utf-8")
    return True


def main() -> None:
    repos = fetch_repos()
    if not repos:
        print("No repositories found; skipping README update.")
        return
    section_html = render_featured_section(repos)
    changed = update_readme(section_html)
    print("Updated README.md Featured Projects." if changed else "Featured Projects already up to date.")


if __name__ == "__main__":
    main()
