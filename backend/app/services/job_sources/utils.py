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


class HTMLTextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        text = " ".join(data.split())
        if text:
            self.parts.append(text)

    def get_text(self):
        return " ".join(self.parts)


def clean_html(value: str | None) -> str | None:
    if not value:
        return None

    parser = HTMLTextParser()
    parser.feed(value)
    parser.close()

    result = parser.get_text()
    return result or None
