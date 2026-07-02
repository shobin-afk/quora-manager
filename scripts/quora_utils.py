"""Pure stdlib helpers for the quora-manager skill."""
import re
from datetime import date, timedelta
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


_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun",
     "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}

_REL_RE = re.compile(r"(\d+)\s+(day|week|month|year)s?\s+ago", re.I)
_ABS_RE = re.compile(r"([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})")


def parse_relative_date(text, today):
    m = _ABS_RE.search(text)
    if m:
        mon = _MONTHS.get(m.group(1)[:3].lower())
        if mon:
            return date(int(m.group(3)), mon, int(m.group(2)))
    m = _REL_RE.search(text)
    if m:
        n = int(m.group(1))
        unit = m.group(2).lower()
        days = {"day": 1, "week": 7, "month": 30.5, "year": 365}[unit] * n
        return today - timedelta(days=int(days))
    return None


def rank_questions(items, keywords, today):
    def key(item):
        score = item.get("relevance_score", 0)
        d = item.get("date")
        has_date = 0 if d is not None else 1
        ordinal = d.toordinal() if d is not None else 0
        return (-score, has_date, -ordinal)
    return sorted(items, key=key)


def rank_by_recency(items, today):
    """Order newest-first; unknown-date items last, relevance as tiebreaker."""
    def key(item):
        score = item.get("relevance_score", 0)
        d = item.get("date")
        has_date = 0 if d is not None else 1
        ordinal = d.toordinal() if d is not None else 0
        return (has_date, -ordinal, -score)
    return sorted(items, key=key)


def output_filename(mode, now):
    slug = re.sub(r"[^a-z0-9]+", "-", mode.lower()).strip("-")
    return "%s-%s.md" % (now.strftime("%Y-%m-%d-%H%M"), slug)


def _cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def render_questions_table(rows):
    header = "| # | Question | URL | Recency | Relevance |"
    sep = "| --- | --- | --- | --- | --- |"
    lines = [header, sep]
    for i, r in enumerate(rows, start=1):
        lines.append("| %d | %s | %s | %s | %s |" % (
            i, _cell(r.get("title", "")), _cell(r.get("url", "")),
            _cell(r.get("recency", "")), _cell(r.get("relevance", ""))))
    return "\n".join(lines)
