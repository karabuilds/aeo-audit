"""API base URLs for the provider SDKs.

The Anthropic and OpenAI SDKs read ANTHROPIC_BASE_URL and OPENAI_BASE_URL from the
environment. AI coding assistants and corporate proxies often set those for their own
traffic, which would send audit calls, and the audit's API key, somewhere else. aeo-audit
therefore always passes the provider's official URL, unless an AEO_-prefixed override is
set (for example AEO_ANTHROPIC_BASE_URL), the same convention as API keys.
"""

from __future__ import annotations

import os

DEFAULT_BASE_URLS = {
    "anthropic": "https://api.anthropic.com",
    "openai": "https://api.openai.com/v1",
}


def base_url(provider: str) -> str:
    override = os.environ.get(f"AEO_{provider.upper()}_BASE_URL", "").strip()
    return override or DEFAULT_BASE_URLS[provider]
