"""Service-level tests for SmartScrape."""

import pytest
from app.services.parser import extract_text, extract_title, extract_metadata, extract_links
from app.services.diff import compute_diff, compute_structural_diff
from app.utils.validators import validate_url, validate_css_selector, validate_cron, sanitize_filename


class TestParser:
    def test_extract_text_removes_scripts(self):
        html = "<html><body><script>alert(1)</script><p>Hello world</p></body></html>"
        text = extract_text(html)
        assert "alert" not in text
        assert "Hello world" in text

    def test_extract_text_removes_styles(self):
        html = "<html><body><style>body{color:red}</style><p>Content</p></body></html>"
        text = extract_text(html)
        assert "color" not in text
        assert "Content" in text

    def test_extract_title_h1_fallback(self):
        html = "<html><body><h1>Page Title</h1></body></html>"
        title = extract_title(html)
        assert title == "Page Title"

    def test_extract_title_og(self):
        html = '<html><head><meta property="og:title" content="OG Title"/></head><body></body></html>'
        title = extract_title(html)
        assert title == "OG Title"

    def test_extract_metadata(self):
        html = '''<html><head>
            <meta name="description" content="A test page"/>
            <meta property="og:image" content="https://example.com/img.png"/>
            <link rel="canonical" href="https://example.com/page"/>
        </head><body></body></html>'''
        meta = extract_metadata(html)
        assert meta["description"] == "A test page"
        assert meta["canonical"] == "https://example.com/page"

    def test_extract_links(self):
        html = '<html><body><a href="https://a.com">A</a><a href="/b">B</a></body></html>'
        links = extract_links(html, "https://example.com")
        assert len(links) >= 2


class TestDiff:
    def test_compute_diff_identical(self):
        result = compute_diff("Hello world", "Hello world")
        assert result["added"] == 0
        assert result["removed"] == 0

    def test_compute_diff_added(self):
        result = compute_diff("Line one", "Line one\nLine two")
        assert result["added"] > 0

    def test_compute_diff_removed(self):
        result = compute_diff("Line one\nLine two", "Line one")
        assert result["removed"] > 0

    def test_structural_diff(self):
        html_a = "<html><body><h1>Title</h1></body></html>"
        html_b = "<html><body><h1>Title</h1><h2>Subtitle</h2></body></html>"
        result = compute_structural_diff(html_a, html_b)
        assert "headings_diff" in result


class TestValidators:
    def test_validate_url_valid(self):
        assert validate_url("https://example.com") is True
        assert validate_url("http://sub.domain.org/path?q=1") is True

    def test_validate_url_invalid(self):
        assert validate_url("not-a-url") is False
        assert validate_url("") is False
        assert validate_url("ftp://bad.com") is False

    def test_validate_css_selector(self):
        assert validate_css_selector("div.class") is True
        assert validate_css_selector("#id > p") is True
        assert validate_css_selector("") is False

    def test_validate_cron(self):
        assert validate_cron("0 */6 * * *") is True
        assert validate_cron("* * * * *") is True
        assert validate_cron("bad cron") is False
        assert validate_cron("") is False

    def test_sanitize_filename(self):
        assert sanitize_filename("file name.txt") == "file_name.txt"
        assert sanitize_filename("../../../etc/passwd") == "etcpasswd"
        assert sanitize_filename("a" * 300) == "a" * 200
