"""The Studio: DuckDB's browser UI on the warehouse, with the Metric layer applied.

Until Chapter 5 the Metric layer lives in memory per connection (ADR 0005), so opening the warehouse file in a
plain DuckDB UI would show the raw tables only. The Studio serves the connection `metrics.connect` builds: the `metric_*` views
are in its `memory` database, the raw tables in `warehouse` (attached read-only, so queries cannot change it).

DuckDB downloads its `ui` extension on first use and loads the page's assets from duckdb.org; queries and data
stay on this machine.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path

from compass import metrics

DEFAULT_PORT = 4213


def _until_interrupted() -> None:
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        pass


def serve(path: Path, *, port: int = DEFAULT_PORT, open_browser: bool = True,
          wait: Callable[[str], object] | None = None) -> None:
    """Serve the Studio on `port` for the warehouse at `path` until `wait(url)` returns (default: Ctrl+C)."""
    con = metrics.connect(path)
    try:
        con.execute(f"SET ui_local_port = {int(port)}")
        con.execute("CALL start_ui()" if open_browser else "CALL start_ui_server()")
        url = f"http://localhost:{port}/"
        if wait is None:
            print(f"Studio running at {url} (Metric layer in `memory`, raw tables in `warehouse`). "
                  "Press Ctrl+C to stop.", flush=True)
            _until_interrupted()
        else:
            wait(url)
        con.execute("CALL stop_ui_server()")
    finally:
        con.close()
