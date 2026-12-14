"""The published cheat sheets: every page carries the Waitlist banner, on screen and on paper, so no landing page is a dead end."""

from html.parser import HTMLParser
from pathlib import Path

import pytest

CHEATSHEETS = Path(__file__).resolve().parent.parent / "cheatsheets"
PAGES = sorted(CHEATSHEETS.glob("*.html"))
WAITLIST = "tally.so/r/GedyJ2"


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.hrefs.append(dict(attrs).get("href", ""))


class Paragraphs(HTMLParser):
    """Each `<p>` carrying a given class: its text and the links inside it."""

    def __init__(self, css_class):
        super().__init__()
        self.css_class = css_class
        self.found = []
        self.inside = False

    def handle_starttag(self, tag, attrs):
        if tag == "p" and self.css_class in (dict(attrs).get("class") or "").split():
            self.inside = True
            self.found.append({"text": "", "hrefs": []})
        elif tag == "a" and self.inside:
            self.found[-1]["hrefs"].append(dict(attrs).get("href", ""))

    def handle_endtag(self, tag):
        if tag == "p":
            self.inside = False

    def handle_data(self, data):
        if self.inside:
            self.found[-1]["text"] += data


def hrefs(page):
    parser = Links()
    parser.feed(page.read_text())
    return parser.hrefs


def paragraphs(page, css_class):
    parser = Paragraphs(css_class)
    parser.feed(page.read_text())
    return parser.found


def test_the_glob_finds_the_published_pages():
    assert {p.name for p in PAGES} >= {"index.html", "ch1-legacy-dashboard.html", "ch5-metric-layer.html"}


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_banner_offers_the_waitlist_tagged_cheatsheet_then_the_homepage(page):
    """One call to action, then the way back to the homepage."""
    [banner] = paragraphs(page, "waitlist-banner")
    assert banner["text"] == "Build actuarial analytics agents you can trust. Join the waitlist. · Go to the homepage"
    assert banner["hrefs"] == [f"https://{WAITLIST}?ref=cheatsheet", "https://stephanefurderer.github.io/"]


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_every_waitlist_link_is_tagged_cheatsheet(page):
    untagged = [h for h in hrefs(page) if WAITLIST in h and "ref=cheatsheet" not in h]
    assert untagged == []


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_printed_page_shows_one_plain_text_waitlist_line_tagged_print(page):
    """Plain text, not a link, so the print stylesheet appends no long URL after it."""
    [line] = paragraphs(page, "waitlist-print")
    assert line["text"] == f"Build actuarial analytics agents you can trust. Join the waitlist: {WAITLIST}?ref=print"
    assert line["hrefs"] == []
