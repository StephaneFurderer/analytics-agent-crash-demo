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


class PrintLines(HTMLParser):
    """Each print-only Waitlist line (`<p class="waitlist-print">`): its text, and whether it holds a link."""

    def __init__(self):
        super().__init__()
        self.lines = []
        self.inside = False

    def handle_starttag(self, tag, attrs):
        if tag == "p" and "waitlist-print" in (dict(attrs).get("class") or "").split():
            self.inside = True
            self.lines.append({"text": "", "has_link": False})
        elif tag == "a" and self.inside:
            self.lines[-1]["has_link"] = True

    def handle_endtag(self, tag):
        if tag == "p":
            self.inside = False

    def handle_data(self, data):
        if self.inside:
            self.lines[-1]["text"] += data


def hrefs(page):
    parser = Links()
    parser.feed(page.read_text())
    return parser.hrefs


def print_lines(page):
    parser = PrintLines()
    parser.feed(page.read_text())
    return parser.lines


def test_the_glob_finds_the_published_pages():
    assert {p.name for p in PAGES} >= {"index.html", "ch1-legacy-dashboard.html", "ch5-metric-layer.html"}


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_page_links_to_the_waitlist_tagged_cheatsheet(page):
    assert f"https://{WAITLIST}?ref=cheatsheet" in hrefs(page)


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_every_waitlist_link_is_tagged_cheatsheet(page):
    untagged = [h for h in hrefs(page) if WAITLIST in h and "ref=cheatsheet" not in h]
    assert untagged == []


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_page_links_to_the_site(page):
    assert "https://stephanefurderer.github.io/" in hrefs(page)


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_printed_page_shows_one_plain_text_waitlist_line_tagged_print(page):
    """Plain text, not a link, so the print stylesheet appends no long URL after it."""
    [line] = print_lines(page)
    assert f"{WAITLIST}?ref=print" in line["text"]
    assert not line["has_link"]
