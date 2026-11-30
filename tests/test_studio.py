"""The Studio: DuckDB's browser UI on a warehouse connection with the Metric layer applied."""

import socket
import urllib.request

import duckdb
import pytest

from compass import cli, studio


def _ui_available() -> bool:
    try:
        duckdb.connect().execute("LOAD ui")
    except duckdb.Error:
        return False
    return True


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("localhost", 0))
        return s.getsockname()[1]


@pytest.mark.skipif(not _ui_available(), reason="DuckDB's ui extension is not installed (needs one online run)")
def test_the_studio_serves_while_open_and_stops_after(full_warehouse):
    port = _free_port()
    seen = {}

    def wait(url):
        seen["url"] = url
        seen["status"] = urllib.request.urlopen(url, timeout=10).status

    studio.serve(full_warehouse, port=port, open_browser=False, wait=wait)

    assert seen == {"url": f"http://localhost:{port}/", "status": 200}
    with pytest.raises(OSError):
        urllib.request.urlopen(seen["url"], timeout=2)


def test_demo_studio_refuses_a_missing_warehouse(tmp_path, capsys):
    assert cli.main(["studio", "--path", str(tmp_path / "missing.duckdb")]) == 1
    assert "demo reset" in capsys.readouterr().err
