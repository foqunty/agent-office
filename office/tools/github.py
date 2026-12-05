"""GitHub REST API (public; GITHUB_TOKEN raises the rate limit)."""
from __future__ import annotations

import base64
import os

from . import S, tool
from .web import http_json

API = "https://api.github.com"


def _h() -> dict:
    h = {"Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        h["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    return h


@tool("gh_search_repos", "Search GitHub repositories, best first (by stars).",
      {"query": S("search query, e.g. 'multi agent office language:python'"), "limit": S("max", "integer")},
      ["query"], untrusted=True)
def gh_search_repos(ctx, query: str, limit: int = 8):
    data = http_json(f"{API}/search/repositories", _h(), {"q": query, "sort": "stars", "per_page": limit})
    return [{"repo": r["full_name"], "stars": r["stargazers_count"], "lang": r["language"],
             "updated": r["pushed_at"][:10], "desc": (r["description"] or "")[:200], "url": r["html_url"]}
            for r in data.get("items", [])]


@tool("gh_repo_info", "Details of a repo: topics, license, size, open issues, latest release.",
      {"repo": S("owner/name")}, ["repo"], untrusted=True)
def gh_repo_info(ctx, repo: str):
    r = http_json(f"{API}/repos/{repo}", _h())
    return {"repo": r["full_name"], "stars": r["stargazers_count"], "forks": r["forks_count"],
            "topics": r.get("topics", []), "license": (r.get("license") or {}).get("spdx_id"),
            "open_issues": r["open_issues_count"], "default_branch": r["default_branch"], "desc": r["description"]}


@tool("gh_readme", "Read a repo's README (first 12k chars).", {"repo": S("owner/name")}, ["repo"], untrusted=True)
def gh_readme(ctx, repo: str):
    r = http_json(f"{API}/repos/{repo}/readme", _h())
    return base64.b64decode(r["content"]).decode("utf-8", errors="ignore")[:12000]


@tool("gh_tree", "Top-level file tree of a repo (to compare structure).", {"repo": S("owner/name")},
      ["repo"], untrusted=True)
def gh_tree(ctx, repo: str):
    info = http_json(f"{API}/repos/{repo}", _h())
    tree = http_json(f"{API}/repos/{repo}/git/trees/{info['default_branch']}", _h(), {"recursive": 1})
    paths = [t["path"] for t in tree.get("tree", []) if t["type"] == "blob"]
    return {"files": len(paths), "sample": paths[:150]}
