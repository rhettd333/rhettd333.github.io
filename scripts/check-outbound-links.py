#!/usr/bin/env python3
"""Check outbound link behavior without network access (never deployed)."""

from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import urlsplit


VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr"}
EXPECTED = (
    ("Boston Capital Strategy", "https://bostoncapitalstrategy.com"),
    ("LinkedIn", "https://www.linkedin.com/in/rhett-d-318785129/"),
    ("X / @RhettDawson", "https://x.com/RhettDawson"),
)


class Node:
    def __init__(self, tag, attrs, parent):
        self.tag = tag
        self.attrs = dict(attrs)
        self.parent = parent
        self.children = []


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("document", [], None)
        self.stack = [self.root]
        self.nodes = []

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.stack[-1])
        self.stack[-1].children.append(node)
        self.nodes.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def descendants(node):
    for child in node.children:
        if isinstance(child, Node):
            yield child
            yield from descendants(child)


def visible_text(node):
    if (node.tag in {"script", "style", "template"} or
            "hidden" in node.attrs or node.attrs.get("aria-hidden", "").lower() == "true"):
        return ""
    return "".join(child if isinstance(child, str) else visible_text(child)
                   for child in node.children)


def rel_tokens(node):
    return set((node.attrs.get("rel") or "").lower().split())


def indicated(node):
    values = (visible_text(node), node.attrs.get("aria-label") or "",
              node.attrs.get("title") or "")
    return any(re.search(r"\bnew\s+(?:tab|window)\b", value, re.IGNORECASE)
               for value in values)


def main():
    root = Path(__file__).resolve().parent.parent
    page = PageParser()
    source = ""
    errors = []
    try:
        source = (root / "index.html").read_text(encoding="utf-8")
        page.feed(source)
        page.close()
    except (OSError, UnicodeError, ValueError) as exc:
        errors.append(str(exc))
    anchors = [node for node in page.nodes if node.tag == "a"]
    sections = [node for node in page.nodes if node.tag == "section" and
                node.attrs.get("id") == "elsewhere"]
    links = [node for node in descendants(sections[0]) if node.tag == "a" and
             (urlsplit(node.attrs.get("href") or "").scheme or
              urlsplit(node.attrs.get("href") or "").netloc)] if len(sections) == 1 else []
    actual = [(" ".join(visible_text(node).split()), node.attrs.get("href"))
              for node in links]
    blank_links = [node for node in anchors if
                   (node.attrs.get("target") or "").strip().lower() == "_blank"]
    fragments = [node for node in anchors if
                 (node.attrs.get("href") or "").startswith(("#", "/#"))]
    checks = [
        ("Elsewhere has the three expected external links in order",
         len(sections) == 1 and actual == list(EXPECTED)),
        ("Elsewhere external links open in the same tab",
         len(links) == len(EXPECTED) and all("target" not in node.attrs for node in links)),
        ("New tab links indicate their behavior and carry rel noopener",
         all(indicated(node) and "noopener" in rel_tokens(node) for node in blank_links)),
        ("Elsewhere external links have matching rel tokens including me",
         len(links) == len(EXPECTED) and all("me" in rel_tokens(node) for node in links) and
         len({frozenset(rel_tokens(node)) for node in links}) == 1),
        ("Anchors do not use JavaScript or inline handlers to open windows",
         all(not re.match(r"\s*javascript\s*:", node.attrs.get("href") or "", re.IGNORECASE) and
             all(not re.search(r"\bopen\s*\(", value or "", re.IGNORECASE)
                 for name, value in node.attrs.items() if name.startswith("on"))
             for node in anchors) and
         not re.search(r"\bwindow\s*\.\s*open\s*\(", source, re.IGNORECASE)),
        ("Internal fragment links have no target attribute",
         all("target" not in node.attrs for node in fragments)),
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
