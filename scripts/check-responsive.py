#!/usr/bin/env python3
"""Check responsive layout safeguards without network access (never deployed)."""

from html.parser import HTMLParser
from pathlib import Path
import re


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.viewports = []
        self.headshots = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("name", "").lower() == "viewport":
            self.viewports.append(attrs.get("content", ""))
        if tag == "img" and "headshot" in attrs.get("src", ""):
            self.headshots.append(attrs)


def block_after(text, pattern):
    match = re.search(pattern, text, re.IGNORECASE)
    if not match:
        return ""
    start = text.find("{", match.end())
    if start < 0:
        return ""
    depth = 1
    for index in range(start + 1, len(text)):
        if text[index] == "{":
            depth += 1
        elif text[index] == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:index]
    return ""


def declaration(text, selector, name, value):
    rule = block_after(text, r"(?<![\w.-])" + re.escape(selector) + r"\s*(?=\{)")
    pattern = r"(?:^|" + chr(59) + r")\s*" + name + r"\s*:\s*" + value + r"\s*(?:" + chr(59) + r"|$)"
    return bool(re.search(pattern, rule, re.IGNORECASE))


def main():
    root = Path(__file__).resolve().parent.parent
    page = PageParser()
    errors = []
    css = ""
    try:
        page.feed((root / "index.html").read_text(encoding="utf-8"))
        page.close()
        css = (root / "styles.css").read_text(encoding="utf-8")
    except (OSError, UnicodeError, ValueError) as exc:
        errors.append(str(exc))
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    media = block_after(css, r"@media\s*\(\s*max-width\s*:\s*40em\s*\)")
    checks = [
        ("Viewport declares width=device-width", any(
            re.search(r"(?:^|,)\s*width\s*=\s*device-width\s*(?:,|$)", value, re.IGNORECASE)
            for value in page.viewports)),
        ("Stylesheet uses the 40em breakpoint", bool(media)),
        ("No pixel based max-width media query remains", not re.search(
            r"@media\b[^{}]*\(\s*max-width\s*:\s*[\d.]+px\s*\)", css, re.IGNORECASE)),
        ("Header stacks in a column within the breakpoint",
         declaration(media, ".site-header", "flex-direction", "column")),
        ("Introduction grid collapses to one column",
         declaration(media, ".intro-grid", "grid-template-columns", "1fr")),
        ("Detail sections collapse to one column",
         declaration(media, ".detail-section", "grid-template-columns", "1fr")),
        ("Navigation wraps", declaration(css, "nav", "flex-wrap", "wrap")),
        ("Main grid columns can shrink", all(
            declaration(css, selector, "grid-template-columns", pattern)
            for selector, pattern in (
                (".intro-grid", r"minmax\(\s*0\s*,\s*1fr\s*\)\s+\S+"),
                (".detail-section", r"\S+\s+minmax\(\s*0\s*,\s*1fr\s*\)")))),
        ("Headshot has a maximum width within the breakpoint",
         declaration(media, ".headshot", "max-width", r"(?:\d*\.)?\d+(?:px|em|rem|%|vw)")),
        ("Headshot sizes uses the 40em condition", len(page.headshots) == 1 and bool(
            re.search(r"\(\s*max-width\s*:\s*40em\s*\)",
                      page.headshots[0].get("sizes", ""), re.IGNORECASE))),
    ]
    for label, passed in checks:
        print(f"{'PASS' if passed and not errors else 'FAIL'}: {label}")
    for error in errors:
        print(f"Error: {error}")
    count = sum(passed for _, passed in checks) if not errors else 0
    print(f"Summary: {count}/{len(checks)} checks passed.")
    return 0 if count == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
