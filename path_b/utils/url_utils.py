import re


URL_PATTERN: re.Pattern[str] = re.compile(
    r"(?:https?://|www\.)"
    r"[a-zA-Z0-9](?:[a-zA-Z0-9\-]*[a-zA-Z0-9])?"
    r"(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9\-]*[a-zA-Z0-9])?)*"
    r"(?:\.[a-zA-Z]{2,})"
    r"(?::\d{1,5})?"
    r"(?:/[^\s\)\]\}>\"']*)?",
    re.IGNORECASE,
)


def normalize_url(url: str) -> str:
    url = url.lower().rstrip("/")
    if url.startswith("www."):
        url = "http://" + url
    return url


def deduplicate_urls(urls: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for url in urls:
        normalized = normalize_url(url)
        if normalized not in seen:
            seen.add(normalized)
            result.append(normalized)
    return result
