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


def hrefs(page):
    parser = Links()
    parser.feed(page.read_text())
    return parser.hrefs


def test_every_published_page_is_checked():
    assert {p.name for p in PAGES} >= {"index.html", "ch1-legacy-dashboard.html", "ch5-metric-layer.html"}


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_page_links_to_the_waitlist_tagged_cheatsheet(page):
    assert "https://tally.so/r/GedyJ2?ref=cheatsheet" in hrefs(page)


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_page_links_to_the_site(page):
    assert "https://stephanefurderer.github.io/" in hrefs(page)
