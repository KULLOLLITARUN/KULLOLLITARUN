"""Rewrite the block between the ACTIVITY markers in README.md with the
latest public commits. Standard library only."""
import json
import os
import re
import urllib.request

USER = "KULLOLLITARUN"
LIMIT = 5
START, END = "<!-- ACTIVITY:START -->", "<!-- ACTIVITY:END -->"


def api(path):
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"https://api.github.com{path}", headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def build_lines():
    events = []
    for page in (1, 2, 3):
        events += api(f"/users/{USER}/events/public?per_page=100&page={page}")
    lines, seen_repos = [], set()
    for ev in events:
        if ev.get("type") != "PushEvent":
            continue
        repo = ev["repo"]["name"]
        if repo.lower() == f"{USER}/{USER}".lower() or repo in seen_repos:
            continue  # skip the profile repo itself; one line per repo
        if ev["payload"].get("ref") not in ("refs/heads/main", "refs/heads/master"):
            continue  # only work that landed on the default branch
        sha = ev["payload"]["head"]
        try:
            full = api(f"/repos/{repo}/commits/{sha}")["commit"]["message"]
        except Exception:
            continue
        parts = [ln.strip() for ln in full.splitlines() if ln.strip()]
        # A PR merge commit reads "Merge pull request #N from ..." and then the PR title.
        if parts and parts[0].startswith("Merge pull request") and len(parts) > 1:
            msg = parts[1]
        elif parts and not parts[0].startswith("Merge "):
            msg = parts[0]
        else:
            continue
        seen_repos.add(repo)
        short = repo.split("/", 1)[1]
        lines.append(f"- `{ev['created_at'][:10]}` [{short}](https://github.com/{repo}/commit/{sha}): {msg}")
        if len(lines) >= LIMIT:
            break
    return lines


def main():
    lines = build_lines()
    if not lines:
        return
    block = START + "\n" + "\n".join(lines) + "\n" + END
    text = open("README.md", encoding="utf-8").read()
    new = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: block, text, flags=re.S)
    if new != text:
        open("README.md", "w", encoding="utf-8").write(new)


if __name__ == "__main__":
    main()
