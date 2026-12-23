import logging
from datetime import datetime
from email.utils import parsedate_to_datetime

import requests
from defusedxml import ElementTree
from django.core.cache import cache

logger = logging.getLogger(__name__)

CACHE_TTL_OK = 45 * 60
CACHE_TTL_FAIL = 5 * 60
REQUEST_TIMEOUT = 5
MAX_BYTES = 512 * 1024
ATOM_NS = "{http://www.w3.org/2005/Atom}"


def _text(element, tag):
    found = element.find(tag)
    return found.text.strip() if found is not None and found.text else ""


def _parse_date(raw):
    if not raw:
        return None
    try:
        return parsedate_to_datetime(raw)
    except (TypeError, ValueError):
        pass
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def _parse_entries(content):
    root = ElementTree.fromstring(content)
    entries = []

    for item in root.iter("item"):
        entries.append(
            {
                "title": _text(item, "title"),
                "link": _text(item, "link"),
                "date": _parse_date(_text(item, "pubDate")),
            }
        )

    for entry in root.iter(f"{ATOM_NS}entry"):
        link = ""
        for candidate in entry.findall(f"{ATOM_NS}link"):
            if candidate.get("rel", "alternate") == "alternate":
                link = candidate.get("href", "")
                break
        entries.append(
            {
                "title": _text(entry, f"{ATOM_NS}title"),
                "link": link,
                "date": _parse_date(
                    _text(entry, f"{ATOM_NS}published")
                    or _text(entry, f"{ATOM_NS}updated")
                ),
            }
        )

    return entries


def _fetch_entries(url, limit):
    response = requests.get(url, timeout=REQUEST_TIMEOUT, stream=True)
    response.raise_for_status()
    content = response.raw.read(MAX_BYTES + 1, decode_content=True)
    if len(content) > MAX_BYTES:
        raise ValueError("feed is larger than the size limit")

    entries = [e for e in _parse_entries(content) if e["title"] and e["link"]]
    entries.sort(key=lambda e: e["date"].timestamp() if e["date"] else 0, reverse=True)
    return entries[:limit]


def get_feed_entries(url, limit=3):
    """Return up to `limit` newest entries from a feed, or [] on any failure."""
    if not url:
        return []

    cache_key = f"external_feed:{url}:{limit}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    try:
        entries = _fetch_entries(url, limit)
        cache.set(cache_key, entries, timeout=CACHE_TTL_OK)
        return entries
    except Exception:
        logger.warning("external feed unavailable: %s", url, exc_info=True)
        cache.set(cache_key, [], timeout=CACHE_TTL_FAIL)
        return []
