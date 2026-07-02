"""Pure stdlib helpers for the quora-manager skill."""
from urllib.parse import urlsplit


def build_quora_query(term):
    return 'site:quora.com "%s"' % term.strip()


def domain_of(url):
    netloc = urlsplit(url).netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    return netloc


def is_quora(url):
    d = domain_of(url)
    return d == "quora.com" or d.endswith(".quora.com")


def _normalize_url(url):
    parts = urlsplit(url)
    path = parts.path.rstrip("/")
    return "%s://%s%s" % (parts.scheme.lower(), domain_of(url), path.lower())


def dedup_by_url(items):
    seen = set()
    out = []
    for item in items:
        key = _normalize_url(item["url"])
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out
