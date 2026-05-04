import pytest

from path_b.utils.url_utils import URL_PATTERN, deduplicate_urls, normalize_url


class TestURLPattern:
    @pytest.mark.parametrize(
        "text,expected",
        [
            ("visit https://example.com", ["https://example.com"]),
            ("go to http://example.com/page", ["http://example.com/page"]),
            ("check www.example.com", ["www.example.com"]),
            ("https://sub.domain.co.uk/path?q=1&r=2", ["https://sub.domain.co.uk/path?q=1&r=2"]),
            ("http://example.com:8080/api", ["http://example.com:8080/api"]),
            ("no url here", []),
        ],
    )
    def test_pattern_matches(self, text: str, expected: list[str]) -> None:
        assert URL_PATTERN.findall(text) == expected

    def test_multiple_urls_in_text(self) -> None:
        text = "Visit https://a.com and http://b.org/path for info"
        assert URL_PATTERN.findall(text) == ["https://a.com", "http://b.org/path"]

    def test_url_not_greedy_past_whitespace(self) -> None:
        text = "https://example.com/page next word"
        matches = URL_PATTERN.findall(text)
        assert matches == ["https://example.com/page"]


class TestNormalizeURL:
    def test_lowercases(self) -> None:
        assert normalize_url("HTTPS://EXAMPLE.COM") == "https://example.com"

    def test_strips_trailing_slash(self) -> None:
        assert normalize_url("https://example.com/") == "https://example.com"

    def test_strips_multiple_trailing_slashes(self) -> None:
        assert normalize_url("https://example.com///") == "https://example.com"

    def test_www_gets_scheme(self) -> None:
        assert normalize_url("www.example.com") == "http://www.example.com"

    def test_preserves_path(self) -> None:
        assert normalize_url("https://example.com/path/to/page") == "https://example.com/path/to/page"


class TestDeduplicateURLs:
    def test_removes_exact_duplicates(self) -> None:
        urls = ["https://a.com", "https://b.com", "https://a.com"]
        assert deduplicate_urls(urls) == ["https://a.com", "https://b.com"]

    def test_removes_case_duplicates(self) -> None:
        urls = ["https://Example.COM", "https://example.com"]
        assert deduplicate_urls(urls) == ["https://example.com"]

    def test_removes_trailing_slash_duplicates(self) -> None:
        urls = ["https://example.com/", "https://example.com"]
        assert deduplicate_urls(urls) == ["https://example.com"]

    def test_preserves_order(self) -> None:
        urls = ["https://c.com", "https://a.com", "https://b.com"]
        assert deduplicate_urls(urls) == ["https://c.com", "https://a.com", "https://b.com"]

    def test_empty_list(self) -> None:
        assert deduplicate_urls([]) == []

    def test_www_and_scheme_dedup(self) -> None:
        urls = ["www.example.com", "http://www.example.com"]
        assert deduplicate_urls(urls) == ["http://www.example.com"]
