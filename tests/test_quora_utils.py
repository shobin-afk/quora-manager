import sys, os
from datetime import date, datetime
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import quora_utils as q


def test_build_quora_query():
    assert q.build_quora_query("junk removal cost") == 'site:quora.com "junk removal cost"'


def test_domain_of_strips_www():
    assert q.domain_of("https://www.Quora.com/What-is-X") == "quora.com"


def test_is_quora():
    assert q.is_quora("https://quora.com/abc") is True
    assert q.is_quora("https://example.com/abc") is False


def test_dedup_by_url_normalizes_and_preserves_order():
    items = [
        {"url": "https://quora.com/A/", "title": "first"},
        {"url": "https://quora.com/A?ref=x", "title": "dup"},
        {"url": "https://quora.com/B", "title": "second"},
    ]
    out = q.dedup_by_url(items)
    assert [i["title"] for i in out] == ["first", "second"]


def test_parse_relative_date_months_ago():
    today = date(2026, 7, 2)
    assert q.parse_relative_date("2 months ago", today) == date(2026, 5, 2)


def test_parse_absolute_date():
    today = date(2026, 7, 2)
    assert q.parse_relative_date("Mar 3, 2026", today) == date(2026, 3, 3)


def test_parse_relative_date_none():
    assert q.parse_relative_date("no date here", date(2026, 7, 2)) is None


def test_rank_known_date_beats_unknown_at_equal_relevance():
    today = date(2026, 7, 2)
    items = [
        {"title": "unknown", "relevance_score": 5, "date": None},
        {"title": "recent", "relevance_score": 5, "date": date(2026, 6, 1)},
        {"title": "top", "relevance_score": 9, "date": None},
    ]
    out = q.rank_questions(items, ["x"], today)
    assert [i["title"] for i in out] == ["top", "recent", "unknown"]


def test_rank_by_recency_newest_first_unknown_last():
    today = date(2026, 7, 2)
    items = [
        {"title": "old", "relevance_score": 9, "date": date(2020, 1, 1)},
        {"title": "unknown", "relevance_score": 9, "date": None},
        {"title": "fresh", "relevance_score": 1, "date": date(2026, 6, 1)},
    ]
    out = q.rank_by_recency(items, today)
    assert [i["title"] for i in out] == ["fresh", "old", "unknown"]


def test_output_filename():
    ts = datetime(2026, 7, 2, 9, 5)
    assert q.output_filename("find questions", ts) == "2026-07-02-0905-find-questions.md"


def test_render_questions_table_headers_and_escaping():
    rows = [{"title": "a|b", "url": "http://x", "recency": "2 mo", "relevance": "high"}]
    out = q.render_questions_table(rows)
    assert "| # | Question | URL | Recency | Relevance |" in out
    assert "a\\|b" in out
    assert "| 1 |" in out
