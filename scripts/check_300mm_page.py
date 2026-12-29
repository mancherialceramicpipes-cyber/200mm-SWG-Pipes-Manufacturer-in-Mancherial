import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


PAGE = Path(__file__).resolve().parents[1] / "300mm-swg-pipes-in-mancherial.html"
README = PAGE.parent / "README.md"
VOID_ELEMENTS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.errors = []
        self.stack = []
        self.ids = set()
        self.fragments = []
        self.titles = 0
        self.h1s = 0
        self.html_seen = False
        self.head_seen = False
        self.body_seen = False
        self.description_seen = False

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        names = [name for name, _ in attrs]
        if len(names) != len(set(names)):
            self.errors.append(f"duplicate attribute on <{tag}>")
        if tag == "html":
            self.html_seen = True
        elif tag == "head":
            self.head_seen = True
        elif tag == "body":
            self.body_seen = True
        elif tag == "title":
            self.titles += 1
        elif tag == "h1":
            self.h1s += 1
        elif tag == "meta" and attributes.get("name", "").lower() == "description":
            if attributes.get("content", "").strip():
                self.description_seen = True
        if tag == "a":
            href = attributes.get("href", "").strip()
            if not href:
                self.errors.append("anchor is missing href")
            else:
                link = urlsplit(href)
                if link.scheme == "tel":
                    if not re.fullmatch(r"\+[1-9]\d{6,14}", link.path):
                        self.errors.append(f"invalid telephone link: {href}")
                elif link.scheme in {"http", "https"}:
                    if not link.netloc:
                        self.errors.append(f"invalid web link: {href}")
                elif link.scheme:
                    self.errors.append(f"unsupported link scheme: {link.scheme}")
                elif link.netloc:
                    self.errors.append(f"invalid local link: {href}")
                else:
                    target = (PAGE.parent / unquote(link.path)).resolve() if link.path else PAGE.resolve()
                    if link.path and not target.is_file():
                        self.errors.append(f"local link target does not exist: {href}")
                    if link.fragment and target == PAGE.resolve():
                        self.fragments.append(unquote(link.fragment))
        element_id = attributes.get("id")
        if element_id:
            if element_id in self.ids:
                self.errors.append(f"duplicate id: {element_id}")
            self.ids.add(element_id)
        if tag not in VOID_ELEMENTS:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in VOID_ELEMENTS:
            self.errors.append(f"void element has an end tag: </{tag}>")
        elif not self.stack or self.stack[-1] != tag:
            self.errors.append(f"unexpected closing tag: </{tag}>")
        else:
            self.stack.pop()


def main():
    parser = PageParser()
    parser.feed(PAGE.read_text(encoding="utf-8"))
    parser.close()
    if parser.stack:
        parser.errors.append(f"unclosed elements: {', '.join(parser.stack)}")
    if not parser.html_seen or not parser.head_seen or not parser.body_seen:
        parser.errors.append("expected html, head, and body elements")
    if parser.titles != 1:
        parser.errors.append(f"expected one title, found {parser.titles}")
    if parser.h1s != 1:
        parser.errors.append(f"expected one h1, found {parser.h1s}")
    if not parser.description_seen:
        parser.errors.append("missing non-empty meta description")
    for fragment in parser.fragments:
        if fragment not in parser.ids:
            parser.errors.append(f"link references missing fragment: #{fragment}")
    if "[300mm SWG pipe product page](300mm-swg-pipes-in-mancherial.html)" not in README.read_text(encoding="utf-8"):
        parser.errors.append("README is missing the product page link")
    if parser.errors:
        raise SystemExit("\n".join(parser.errors))
    print(f"Validated {PAGE.name}")


if __name__ == "__main__":
    main()
