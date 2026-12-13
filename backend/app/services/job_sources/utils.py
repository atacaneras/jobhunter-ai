import re
from html.parser import HTMLParser
from datetime import datetime


def parse_datetime(value) -> datetime | None:
    if not value:
        return None

    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def to_int(value) -> int | None:
    if value is None or value == "":
        return None

    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


BLOCK_TAGS = {
    "p", "div", "li", "ul", "ol", "tr", "table", "section", "article",
    "header", "footer", "blockquote",
    "h1", "h2", "h3", "h4", "h5", "h6",
}


class HTMLTextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        text = " ".join(data.split())
        if text:
            self.parts.append(text)

    def handle_starttag(self, tag, attrs):
        if tag == "br":
            self.parts.append("\n")
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")
            if tag == "li":
                self.parts.append("•")

    def handle_endtag(self, tag):
        if tag in BLOCK_TAGS:
            self.parts.append("\n")

    def get_text(self):
        text = " ".join(self.parts)
        text = re.sub(r"[ \t\r]+", " ", text)
        text = re.sub(r" *\n *", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        text = re.sub(r"•\n", "• ", text)
        return text.strip()


def clean_html(value: str | None) -> str | None:
    if not value:
        return None

    parser = HTMLTextParser()
    parser.feed(value)
    parser.close()

    result = parser.get_text()
    return result or None
