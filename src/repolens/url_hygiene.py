"""Drop credentials and query strings from HTTP(S) URLs before they are stored."""

from __future__ import annotations

from urllib.parse import urlsplit, urlunsplit


def strip_url_userinfo(value: str) -> str:
    """Drop userinfo, query, and fragment from an HTTP(S) URL.

    Other strings, including ``git@host:path`` and ``ssh://`` URLs, pass
    through. Query strings are removed even when they hold a token and there
    is no ``user:pass@``.
    """
    if "://" not in value:
        return value
    parts = urlsplit(value)
    if parts.scheme not in {"http", "https"}:
        return value
    host = parts.hostname or ""
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    netloc = f"{host}:{parts.port}" if parts.port is not None else host
    return urlunsplit((parts.scheme, netloc, parts.path, "", ""))
