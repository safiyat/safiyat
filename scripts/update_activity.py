#!/usr/bin/env python3
"""Refresh the recent-activity section of README.md.

Lists the latest public pull requests that are open or merged, excluding
repositories owned by the accounts in EXCLUDED_OWNERS, plus the pull requests
in PINNED, which are always shown. Newest first.
"""

import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

USER = "safiyat"
EXCLUDED_OWNERS = ["safiyat", "VoerEirAB"]
MAX_ITEMS = 5  # latest pull requests, not counting pinned ones
PINNED = [
    "wolever/pip2pi#75",
    "wolever/pip2pi#102",
    "VoerEirAB/samplevnf#1",
]

README = Path(__file__).resolve().parent.parent / "README.md"
START = "<!-- activity:start -->"
END = "<!-- activity:end -->"


def get_json(path):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "profile-readme-updater",
    }
    if token := os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(f"https://api.github.com/{path}", headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def fetch_pinned():
    # The issues endpoint returns the same fields as the search results.
    return [
        get_json("repos/{}/issues/{}".format(*pin.split("#"))) for pin in PINNED
    ]


def fetch_latest():
    query = " ".join(
        [f"author:{USER}", "type:pr", "is:public"]
        + [f"-user:{owner}" for owner in EXCLUDED_OWNERS]
    )
    params = urllib.parse.urlencode(
        {"q": query, "sort": "created", "order": "desc", "per_page": 50}
    )
    result = get_json(f"search/issues?{params}")
    if result["incomplete_results"]:
        raise SystemExit("GitHub returned incomplete results; README left unchanged.")
    return result["items"]


def escape(text):
    """Escape Markdown, HTML and @mentions, since PR titles are free text."""
    text = re.sub(r"([\\`*_\[\]~|])", r"\\\1", " ".join(text.split()))
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return text.replace("@", "&#64;")


def select(latest, pinned):
    pinned_urls = {item["html_url"] for item in pinned}
    latest = [
        item
        for item in latest
        if item["html_url"] not in pinned_urls
        and (item["state"] == "open" or item["pull_request"].get("merged_at"))
    ]
    return sorted(
        latest[:MAX_ITEMS] + pinned, key=lambda item: item["created_at"], reverse=True
    )


def render(items):
    lines = []
    for item in items:
        if item["pull_request"].get("merged_at"):
            icon, state = "🟣", "merged"
        elif item["state"] == "open":
            icon, state = "🟢", "open"
        else:
            icon, state = "⚪", "closed"
        repo = item["repository_url"].split("/repos/", 1)[1]
        lines.append(
            f"- {icon} [{escape(item['title'])}]({item['html_url']}) "
            f"in [{repo}](https://github.com/{repo}) ({state})"
        )
    return "\n".join(lines)


def main():
    section = render(select(fetch_latest(), fetch_pinned()))
    if not section:
        raise SystemExit("No pull requests found; README left unchanged.")
    readme = README.read_text(encoding="utf-8")
    before, start, rest = readme.partition(START)
    _, end, after = rest.partition(END)
    if not (start and end):
        raise SystemExit("Activity markers are missing from README.md.")
    README.write_text(
        f"{before}{START}\n{section}\n{END}{after}", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
