#!/usr/bin/env python3
"""Check translation markup without network access (never deployed)."""

from html.parser import HTMLParser
from pathlib import Path
import re


VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr"}
PROSE = {"html", "body", "main", "section", "h1", "h2", "h3", "h4", "h5",
         "h6", "p"}
LINKS = {
    "https://bostoncapitalstrategy.com": "Boston Capital Strategy",
    "https://www.linkedin.com/in/rhett-d-318785129/": "LinkedIn",
    "https://x.com/RhettDawson": "X / @RhettDawson",
}
SECTIONS = ["introduction", "background", "outside-work", "elsewhere"]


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


def text(node):
    return "".join(child if isinstance(child, str) else text(child)
                   for child in node.children)


def inside(node, ancestor):
    parent = node.parent
    while parent:
        if parent is ancestor:
            return True
        parent = parent.parent
    return False


def main():
    root = Path(__file__).resolve().parent.parent
    pages = {}
    errors = []
    for name in ("index.html", "404.html"):
        page = PageParser()
        try:
            page.feed((root / name).read_text(encoding="utf-8"))
            page.close()
        except (OSError, UnicodeError, ValueError) as exc:
            errors.append(f"{name}: {exc}")
        pages[name] = page

    checks = []
    for name, page in pages.items():
        html = [node for node in page.nodes if node.tag == "html"]
        wordmarks = [node for node in page.nodes if node.tag == "span" and
                     "wordmark" in node.attrs.get("class", "").split()]
        checks.extend([
            (f"{name} uses English as its only declared language",
             len(html) == 1 and html[0].attrs.get("lang") == "en" and
             all(node.attrs.get("lang") == "en" for node in page.nodes
                 if "lang" in node.attrs)),
            (f"{name} protects both exact wordmarks",
             len(wordmarks) == 2 and all(
                 node.attrs.get("translate") == "no" and text(node) == "Rhett Dawson"
                 for node in wordmarks)),
            (f"{name} leaves prose available for translation",
             all(node.attrs.get("translate", "").lower() != "yes" and
                 not (node.tag in PROSE and "translate" in node.attrs) and
                 not (node.tag == "meta" and re.search(
                     r"\bnotranslate\b", " ".join((node.attrs.get("name", ""),
                                                       node.attrs.get("content", ""))),
                     re.IGNORECASE))
                 for node in page.nodes)),
        ])

    page = pages["index.html"]
    sections = [node for node in page.nodes if node.tag == "section"]
    elsewhere = [node for node in sections if node.attrs.get("id") == "elsewhere"]
    for href, label in LINKS.items():
        anchors = [node for node in page.nodes if node.tag == "a" and
                   node.attrs.get("href") == href]
        checks.append((f"Elsewhere protects the {label} link",
                       len(elsewhere) == 1 and len(anchors) == 1 and
                       inside(anchors[0], elsewhere[0]) and
                       anchors[0].attrs.get("translate") == "no" and
                       text(anchors[0]) == label))
    checks.append(("Homepage sections retain their IDs in order",
                   [node.attrs.get("id") for node in sections] == SECTIONS))

    for label, passed in checks:
        print(f"{'PASS' if passed and not errors else 'FAIL'}: {label}")
    for error in errors:
        print(f"Error: {error}")
    count = sum(passed for _, passed in checks) if not errors else 0
    print(f"Summary: {count}/{len(checks)} checks passed.")
    return 0 if count == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
