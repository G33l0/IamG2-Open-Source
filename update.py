"""Rebuild README.md from the owner's public GitHub repositories.

Reads only GitHub's public listing, so a private repo can never appear here,
and a repo that goes private drops off on the next run. Standard library only.

    python update.py            # writes README.md
    GITHUB_TOKEN=... python update.py   # same, with a higher rate limit
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

OWNER = os.environ.get("OWNER", "G33l0")
HERE = Path(__file__).resolve().parent
THIS_REPO = os.environ.get("GITHUB_REPOSITORY", f"{OWNER}/{HERE.name}").split("/")[-1]
TEMPLATE = HERE / "README.template.md"
README = HERE / "README.md"
ABOUT_LIMIT = 110


def get(path: str):
    request = urllib.request.Request("https://api.github.com" + path, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "iamg2-open-source-list",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise


def public_repos() -> list[dict]:
    repos, page = [], 1
    while True:
        batch = get(f"/users/{OWNER}/repos?type=owner&per_page=100&page={page}") or []
        repos += batch
        if len(batch) < 100:
            break
        page += 1
    return [r for r in repos
            if not r.get("private") and r.get("visibility", "public") == "public" and r["name"] != THIS_REPO]


def latest_release(repo: dict) -> tuple[str, str] | None:
    release = get(f"/repos/{repo['full_name']}/releases/latest")
    if not release:
        return None
    return release.get("tag_name") or release.get("name") or "latest", release["html_url"]


def cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip()


def about(repo: dict) -> str:
    text = re.sub(r"\s+", " ", (repo.get("description") or "").replace("**", "")).strip()
    text = re.sub(r"\s*[.…]{2,}\s*$", "", text)  # "Load testing bot......." -> "Load testing bot"
    if len(text) > ABOUT_LIMIT:
        text = text[:ABOUT_LIMIT].rsplit(" ", 1)[0].rstrip(" ,.;:-–") + "…"
    text = cell(text) or "–"
    if repo.get("homepage"):
        text += f" · [site]({repo['homepage']})"
    return text


def month(stamp: str | None) -> str:
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").strftime("%b %Y") if stamp else "–"


def row(repo: dict, release) -> str:
    rel = f"[{cell(release[0])}]({release[1]})" if release else "–"
    return (f"| [**{repo['name']}**]({repo['html_url']}) | {about(repo)} | {repo.get('language') or '–'} "
            f"| {repo.get('stargazers_count', 0)} | {rel} | {month(repo.get('pushed_at'))} |")


def table(repos: list[dict], releases: dict) -> str:
    head = "| Project | About | Language | ★ | Release | Updated |\n|---|---|---|---:|---|---|"
    return "\n".join([head, *(row(r, releases.get(r["full_name"])) for r in repos)])


def badge(label: str, value: object, colour: str) -> str:
    def part(s: object) -> str:
        return str(s).replace("-", "--").replace("_", "__").replace(" ", "%20")
    return f"![{label}](https://img.shields.io/badge/{part(label)}-{part(value)}-{colour}?style=flat-square)"


def render(repos: list[dict], releases: dict, template: str) -> str:
    repos = sorted(repos, key=lambda r: r.get("pushed_at") or "", reverse=True)
    active = [r for r in repos if not r.get("fork") and not r.get("archived")]
    forks = [r for r in repos if r.get("fork") and not r.get("archived")]
    archived = [r for r in repos if r.get("archived")]
    languages = sorted({r["language"] for r in active if r.get("language")})
    sections = [table(active, releases)]
    if forks:
        sections += ["", "### Forks", "", table(forks, releases)]
    if archived:
        sections += ["", "### Archived", "", "No longer maintained, kept for reference.", "", table(archived, releases)]
    downloads = [r for r in active if r["full_name"] in releases]
    badges = " ".join([
        badge("projects", len(active), "0b7285"),
        badge("with downloads", len(downloads), "5f3dc4"),
        badge("stars", sum(r.get("stargazers_count", 0) for r in repos), "e67700"),
    ])
    return (template
            .replace("{{OWNER}}", OWNER)
            .replace("{{BADGES}}", badges)
            .replace("{{COUNT}}", str(len(active)))
            .replace("{{LANGUAGES}}", " · ".join(languages) or "–")
            .replace("{{PROJECTS}}", "\n".join(sections)))


def main() -> None:
    repos = public_repos()
    releases = {r["full_name"]: rel for r in repos if (rel := latest_release(r))}
    text = render(repos, releases, TEMPLATE.read_text(encoding="utf-8"))
    old = README.read_text(encoding="utf-8") if README.exists() else ""
    if text != old:
        README.write_text(text, encoding="utf-8", newline="\n")
        print(f"README.md updated: {len(repos)} public repos, {len(releases)} with a release.")
    else:
        print("No change.")


if __name__ == "__main__":
    main()
