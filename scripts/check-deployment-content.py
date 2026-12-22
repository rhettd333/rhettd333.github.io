#!/usr/bin/env python3
"""Compare deployed homepage text with the repository homepage."""

from html.parser import HTMLParser
from http.client import HTTPException
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen


URL = "https://rhettd333.github.io/"
LOCAL_PAGE = Path(__file__).resolve().parent.parent / "index.html"
USER_AGENT = "deployment-content-check/1.0"


class BodyTextParser(HTMLParser):
    """Collect body text while discarding script and style content."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.in_body = False
        self.excluded_tag = None

    def handle_starttag(self, tag, attrs):
        if tag == "body":
            self.in_body = True
        elif self.in_body and tag in ("script", "style"):
            self.excluded_tag = tag

    def handle_endtag(self, tag):
        if tag == self.excluded_tag:
            self.excluded_tag = None
        elif tag == "body":
            self.in_body = False

    def handle_data(self, data):
        if self.in_body and self.excluded_tag is None:
            self.parts.append(data)


def normalized_text(source):
    parser = BodyTextParser()
    parser.feed(source)
    parser.close()
    return " ".join(" ".join(parser.parts).split())


def first_difference(local, deployed):
    position = next(
        (i for i, (left, right) in enumerate(zip(local, deployed)) if left != right),
        min(len(local), len(deployed)),
    )
    start = max(0, position - 30)
    end = position + 30
    return (
        f"first difference at position {position} (zero-based)\n"
        f"  local: {local[start:end]!r}\n"
        f"  deployed: {deployed[start:end]!r}"
    )


def main():
    deployed = None
    local = None
    passed_count = 0
    try:
        request = Request(URL, headers={"User-Agent": USER_AGENT})
        with urlopen(request, timeout=15) as response:
            deployed = response.read().decode(
                response.headers.get_content_charset() or "utf-8", errors="replace"
            )
        print(f"PASS: deployed homepage fetched successfully from {URL}")
        passed_count += 1
    except (URLError, OSError, HTTPException, ValueError, LookupError) as exc:
        print(f"FAIL: unable to fetch deployed homepage: {exc}")

    try:
        local = LOCAL_PAGE.read_text(encoding="utf-8")
        print(f"PASS: local homepage read successfully from {LOCAL_PAGE}")
        passed_count += 1
    except (OSError, UnicodeError) as exc:
        print(f"FAIL: unable to read local homepage: {exc}")

    if deployed is None or local is None:
        print("FAIL: normalized substantive text comparison unavailable")
    else:
        local_text = normalized_text(local)
        deployed_text = normalized_text(deployed)
        if local_text == deployed_text and local_text:
            print("PASS: normalized substantive text matches exactly")
            passed_count += 1
        elif not local_text and not deployed_text:
            print("FAIL: both pages have empty body text")
        else:
            print(f"FAIL: normalized substantive text differs: {first_difference(local_text, deployed_text)}")

    print(f"Summary: {passed_count}/3 checks passed.")
    return 0 if passed_count == 3 else 1


if __name__ == "__main__":
    raise SystemExit(main())
