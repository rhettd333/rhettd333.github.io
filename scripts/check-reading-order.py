#!/usr/bin/env python3
"""Check simulated reading order without network access (never deployed)."""

from collections import Counter
from html.parser import HTMLParser
from pathlib import Path


VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr"}
HEADINGS = {f"h{level}" for level in range(1, 7)}
SECTIONS = ("introduction", "background", "outside-work", "elsewhere")
FRAGMENTS = (
    "Skip to content", "Rhett Dawson", "Introduction", "Background", "Outside work",
    "Elsewhere", "Introduction", "I work on buildings and capital decisions.",
    "I am a consultant at Deloitte in Boston.", "My background is in mechanical engineering.",
    "Background", "I studied mechanical engineering and philosophy at Northeastern",
    "industrial commissioning, naval propulsion overhaul, and manufacturing research.",
    "Outside work", "Outside work, I play tenor banjo, sail, make things out of wood, and train Brazilian jiu-jitsu.",
    "Elsewhere", "I write about capital planning and deferred maintenance at",
    "Boston Capital Strategy", "LinkedIn", "X / @RhettDawson", "Rhett Dawson",
    "Boston, Massachusetts", "Personal website. Views are my own and do not represent my employer.",
)


class Node:
    def __init__(self, tag, attrs=(), parent=None):
        self.tag = tag
        self.attrs = dict(attrs)
        self.parent = parent
        self.children = []


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("document")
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


def text(node):
    if node.tag in {"script", "style", "template"}:
        return ""
    return "".join(child if isinstance(child, str) else text(child)
                   for child in node.children)


def normalized(value):
    return " ".join(value.split())


def ordered(value, fragments):
    position = 0
    for fragment in fragments:
        position = value.find(fragment, position)
        if position < 0:
            return False
        position += len(fragment)
    return True


def focusable(node):
    return (node.tag in {"input", "select", "textarea", "button", "iframe"} or
            (node.tag in {"a", "area"} and "href" in node.attrs) or
            ("tabindex" in node.attrs and node.attrs["tabindex"] != "-1") or
            "contenteditable" in node.attrs)


def main():
    page = PageParser()
    errors = []
    try:
        page.feed((Path(__file__).resolve().parent.parent / "index.html").read_text(encoding="utf-8"))
        page.close()
    except (OSError, UnicodeError, ValueError) as exc:
        errors.append(str(exc))
    bodies = [node for node in page.nodes if node.tag == "body"]
    body = bodies[0] if len(bodies) == 1 else Node("body")
    nodes = list(descendants(body))
    top = [node for node in body.children if isinstance(node, Node)]
    headers = [node for node in nodes if node.tag == "header"]
    navs = [node for node in nodes if node.tag == "nav"]
    mains = [node for node in nodes if node.tag == "main"]
    sections = [node for node in nodes if node.tag == "section"]
    headings = [node for node in nodes if node.tag in HEADINGS]
    ids = Counter(node.attrs["id"] for node in page.nodes if "id" in node.attrs)
    links = [node for node in nodes if node.tag == "a"]
    lists = [node for node in nodes if node.tag in {"ul", "ol"} and
             "social-links" in node.attrs.get("class", "").split()]
    hidden = [node for node in nodes if node.attrs.get("aria-hidden", "").lower() == "true"]
    headshots = [node for node in nodes if node.tag == "img" and "headshot" in node.attrs.get("src", "")]
    levels = [int(node.tag[1]) for node in headings]
    generic = {"click here", "here", "read more", "more", "link", "learn more"}
    checks = [
        ("Skip link and landmarks follow body order", len(bodies) == 1 and
         [node.tag for node in top] == ["a", "header", "main", "footer"] and
         top[0].attrs.get("href") == "#main" and len(headers) == len(navs) == len(mains) == 1 and
         navs[0] in list(descendants(headers[0])) and mains[0].attrs.get("id") == "main"),
        ("Heading outline follows the introduction and section order", len(headings) >= 4 and
         levels.count(1) == 1 and headings[0].tag == "h1" and
         normalized(text(headings[0])) == "I work on buildings and capital decisions." and
         bool(sections) and headings[0] in list(descendants(sections[0])) and
         all(current <= previous + 1 for previous, current in zip(levels, levels[1:])) and
         [normalized(text(node)) for node in headings if node.tag == "h2"] ==
         ["Background", "Outside work", "Elsewhere"]),
        ("Sections and their heading labels have unique IDs", len(sections) == 4 and
         tuple(node.attrs.get("id") for node in sections) == SECTIONS and
         all(count == 1 for count in ids.values()) and all(
             all(ids[label] == 1 and any(child.tag in HEADINGS and child.attrs.get("id") == label
                 for child in descendants(section)) for label in section.attrs["aria-labelledby"].split())
             and bool(section.attrs["aria-labelledby"].split())
             for section in sections if "aria-labelledby" in section.attrs)),
        ("Key announcements follow DOM text order", ordered(normalized(text(body)), FRAGMENTS)),
        ("Links and navigation have clear visible names", bool(links) and all(
             bool(normalized(text(link))) and normalized(text(link)).lower() not in generic and
             not any(attr in link.attrs for attr in ("aria-label", "aria-labelledby", "title")) and
             not any(child.tag == "img" or child.attrs.get("aria-hidden", "").lower() == "true"
                     for child in descendants(link)) for link in links) and
         len(navs) == 1 and bool(navs[0].attrs.get("aria-label", "").strip())),
        ("Social list label does not duplicate or conflict with its content", len(lists) == 1 and
         ("aria-label" not in lists[0].attrs or
          (normalized(lists[0].attrs["aria-label"]) == "Find me online" and
           normalized(lists[0].attrs["aria-label"]).lower() not in
           {normalized(text(node)).lower() for node in headings + links}))),
        ("No hidden content or focus traps and headshot has alt text", all(
             not (node.attrs.get("tabindex", "").lstrip("+").isdigit() and
                  int(node.attrs["tabindex"]) > 0) for node in nodes) and
         all(not normalized(text(node)) and not any(focusable(child) for child in [node] + list(descendants(node)))
             for node in hidden) and len(mains) == 1 and mains[0].attrs.get("tabindex") == "-1" and
         len(headshots) == 1 and bool(headshots[0].attrs.get("alt", "").strip())),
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
