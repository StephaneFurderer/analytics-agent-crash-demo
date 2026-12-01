"""`demo clean`: remove the local state nao and the chat build up, for a clean start (e.g. before recording).
Everything it removes is git-ignored and is recreated when needed; nothing committed is touched. The pages
`demo chat --inspect` writes in inspect/ are kept: they are the record a later Chapter compares against.

Do not use `nao init` for this: it rewrites `nao/nao_config.yaml` with the key inlined.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

STATE = {
    ".nao-app": "nao chat's users, chat history and memories (sign up again on the next `demo chat`)",
    "nao/databases": "table metadata from `nao sync` (`demo sync` and `demo chat` write it again)",
    "nao/.meta": "nao sync's bookkeeping",
}
KEPT = "inspect"


def clean(repo: Path) -> tuple[list[str], list[str]]:
    """Remove the local state in `repo`.

    Returns (what was removed, files in nao/ that git doesn't track: kept, as they may be your own context work).
    """
    removed = []
    for name in STATE:
        path = repo / name
        if path.exists():
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
            removed.append(name)
    untracked = subprocess.run(
        ["git", "-C", str(repo), "ls-files", "--others", "--exclude-standard", "--", "nao"],
        capture_output=True, text=True, check=True,
    ).stdout.split()
    return removed, untracked
