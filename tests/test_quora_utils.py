import sys, os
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
