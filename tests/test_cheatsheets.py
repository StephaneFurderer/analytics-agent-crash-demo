"""The published cheat sheets: every page carries the Waitlist banner, so no landing page is a dead end."""

from html.parser import HTMLParser
from pathlib import Path

import pytest

CHEATSHEETS = Path(__file__).resolve().parent.parent / "cheatsheets"
PAGES = sorted(CHEATSHEETS.glob("*.html"))


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.hrefs.append(dict(attrs).get("href", ""))


class PrintLine(HTMLParser):
    """The text of the print-only Waitlist line, the `<p class="waitlist-print">`."""

    def __init__(self):
        super().__init__()
        self.inside = False
        self.text = ""

    def handle_starttag(self, tag, attrs):
        if tag == "p" and dict(attrs).get("class") == "waitlist-print":
            self.inside = True

    def handle_endtag(self, tag):
        if tag == "p":
            self.inside = False

    def handle_data(self, data):
        if self.inside:
            self.text += data


def hrefs(page):
    parser = Links()
    parser.feed(page.read_text())
    return parser.hrefs


def test_the_glob_finds_the_published_pages():
    assert {p.name for p in PAGES} >= {"index.html", "ch1-legacy-dashboard.html", "ch5-metric-layer.html"}


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_page_links_to_the_waitlist_tagged_cheatsheet(page):
    assert "https://tally.so/r/GedyJ2?ref=cheatsheet" in hrefs(page)


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_every_waitlist_link_is_tagged_cheatsheet(page):
    untagged = [h for h in hrefs(page) if "tally.so" in h and "ref=cheatsheet" not in h]
    assert untagged == []


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_page_links_to_the_site(page):
    assert "https://stephanefurderer.github.io/" in hrefs(page)


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_printed_page_shows_the_waitlist_tagged_print(page):
    parser = PrintLine()
    parser.feed(page.read_text())
    assert "tally.so/r/GedyJ2?ref=print" in parser.text
