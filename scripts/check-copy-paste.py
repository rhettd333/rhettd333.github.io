#!/usr/bin/env python3
"""Check copy-friendly page structure without network access (never deployed)."""

from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import urlsplit


VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr"}
BLOCK = {"address", "article", "aside", "blockquote", "body", "div", "dl", "dt",
         "dd", "figure", "figcaption", "footer", "form", "h1", "h2", "h3", "h4",
         "h5", "h6", "header", "hr", "li", "main", "nav", "ol", "p", "section",
         "table", "td", "th", "tr", "ul", "br"}
FRAGMENTS = (
    "I work on buildings and capital decisions.",
    "I am a consultant at Deloitte in Boston.",
    "My work is corporate real estate strategy and capital planning, helping large building owners decide what gets funded next.",
    "My background is in mechanical engineering.",
)
LABELS = ("Boston Capital Strategy", "LinkedIn", "X / @RhettDawson")


class Node:
    def __init__(self, tag, attrs=None, parent=None):
        self.tag = tag
        self.attrs = dict(attrs or [])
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


def ancestor(node, tags):
    current = node.parent
    while current:
        if current.tag in tags:
            return current
        current = current.parent
    return None


def flex_footer(css):
    match = re.search(r"(?:^|})\s*\.footer-identity\s*\{([^{}]*)\}", css)
    if not match:
        return False
    declarations = match.group(1).split(chr(59))
    return any(re.fullmatch(r"\s*display\s*:\s*flex\s*", part, re.IGNORECASE)
               for part in declarations)


def inline_boundaries_safe(body, footer_flex):
    previous = None
    separated = True

    def visit(node):
        nonlocal previous, separated
        if node.tag in {"script", "style", "template"}:
            return
        is_block = node.tag in BLOCK
        if is_block:
            separated = True
        for child in node.children:
            if isinstance(child, str):
                if not child:
                    continue
                if (previous and not separated and not child[0].isspace() and
                        previous[0][-1].isalnum() and child[0].isalnum() and
                        previous[1] is not node):
                    return False
                if child.strip():
                    previous = (child, node)
                    separated = child[-1].isspace()
                elif previous:
                    separated = True
            else:
                if (footer_flex and node.tag == "div" and
                        "footer-identity" in node.attrs.get("class", "").split()):
                    separated = True
                if not visit(child):
                    return False
        if is_block:
            separated = True
        return True

    return visit(body)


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
    sections = [node for node in page.nodes if node.tag == "section"]
    intro = [node for node in sections if node.attrs.get("id") == "introduction"]
    elsewhere = [node for node in sections if node.attrs.get("id") == "elsewhere"]
    intro_nodes = list(descendants(intro[0])) if len(intro) == 1 else []
    containers = [node for node in intro_nodes
                  if "intro-text" in node.attrs.get("class", "").split()]
    headshots = [node for node in page.nodes if node.tag == "img" and
                 "headshot" in node.attrs.get("src", "")]
    links = [node for node in descendants(elsewhere[0]) if node.tag == "a"] if len(elsewhere) == 1 else []
    labels = [normalized(text(node)) for node in links]
    link_blocks = [ancestor(node, {"li", "p"}) for node in links]
    bodies = [node for node in page.nodes if node.tag == "body"]
    flex = flex_footer(css)
    checks = [
        ("Introduction headline and copy fragments appear in order",
         len(intro) == 1 and ordered(normalized(text(intro[0])), FRAGMENTS)),
        ("Headshot and its alt attribute are outside the intro text container",
         len(containers) == 1 and len(headshots) == 1 and
         "alt" in headshots[0].attrs and headshots[0] not in list(descendants(containers[0]))),
        ("Elsewhere links have readable labels and absolute HTTPS destinations in order",
         labels == list(LABELS) and all(
             urlsplit(node.attrs.get("href", "")).scheme == "https" and
             bool(urlsplit(node.attrs.get("href", "")).netloc) and
             not any(char.isspace() for char in node.attrs.get("href", ""))
             for node in links)),
        ("Each profile link has its own list item or paragraph",
         len(link_blocks) == len(LABELS) and all(link_blocks) and
         len({id(node) for node in link_blocks}) == len(LABELS)),
        ("Inline text does not glue words, allowing footer flex items when CSS declares flex",
         len(bodies) == 1 and flex and inline_boundaries_safe(bodies[0], flex)),
        ("Section headings and paragraphs are separate block elements",
         len(sections) == 4 and all(
             any(node.tag in {"h1", "h2", "h3", "h4", "h5", "h6"}
                 for node in descendants(section)) and
             any(node.tag == "p" and not ancestor(node, {"h1", "h2", "h3", "h4", "h5", "h6"})
                 for node in descendants(section)) and
             all(not any(child.tag == "p" for child in descendants(node))
                 for node in descendants(section) if node.tag in {"h1", "h2", "h3", "h4", "h5", "h6"})
             for section in sections)),
    ]
    for label, passed in checks:
        print(f"{'PASS' if passed and not errors else 'FAIL'}: {label}")
    for error in errors:
        print(f"Error: {error}")
    count = sum(passed for _, passed in checks) if not errors else 0
    print("Copy-friendly markup checks passed." if count == len(checks)
          else "Copy-friendly markup needs attention.")
    print(f"Summary: {count}/{len(checks)} checks passed.")
    return 0 if count == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
