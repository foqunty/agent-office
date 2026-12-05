"""Shared HTTP helper + a plain web fetch tool (output treated as untrusted)."""
from __future__ import annotations

import html
import json
import re
import urllib.parse
import urllib.request

from . import S, tool

UA = "agent-office/0.1"


def http_get(url: str, headers: dict | None = None, timeout: int = 20) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def http_json(url: str, headers: dict | None = None, params: dict | None = None):
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode({k: v for k, v in params.items() if v not in (None, "")})
    return json.loads(http_get(url, headers))


def strip_html(text: str) -> str:
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


@tool("web_fetch", "Fetch a public web page as plain text (max 15k chars).", {"url": S("https URL")},
      ["url"], untrusted=True)
def web_fetch(ctx, url: str):
    if not url.startswith(("https://", "http://")):
        return "only http(s) URLs"
    return strip_html(http_get(url))[:15000]
