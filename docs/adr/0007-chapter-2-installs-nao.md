# Chapter 1 has no agent; Chapter 2 installs nao

A follower at `ch1-legacy-dashboard` has the warehouse, the Metric layer, the Legacy dashboard and `demo secret`, but no nao: no `nao-core` dependency, no `nao/` project, and none of the agent's code or commands (`chat`, `inspect`, `benchmark`, `judge`, `report`, `clean`). The commit after the Chapter 1 tag adds them back, and Chapter 2 opens with `uv add "nao-core[anthropic,duckdb]"` typed on camera, so `git diff ch1-legacy-dashboard ch2-raw-schema` shows exactly what installing the agent brings.

The cut is a commit on `main` that removes the agent, followed by the revert of that commit, not a rewrite of the history before it.

## Considered options

- **Keep the agent code at Chapter 1 and only leave `nao-core` out**: rejected, `nao/` and `demo chat` would sit in Chapter 1 without working, so the code would show Chapter 2 before the video does.
- **Rewrite history so earlier commits never had the agent**: rejected, it needs a force push of a published `main` and much more work, for a cleaner log that followers don't read.

## Consequences

- `demo chapter N` runs `uv sync --frozen` after the checkout. `uv run` only adds packages, so without it nao would stay in `.venv/` after going back to Chapter 1.
- `.gitignore` keeps the nao entries (`.nao-app/`, `nao/databases/`, `inspect/`, `benchmark-results/`, ...) at Chapter 1. Without them a follower coming back from Chapter 2 would see that local state as untracked files, and the next `demo chapter N` would refuse to run.
- `matplotlib` (the Accuracy matrix chart) stays a dependency at Chapter 1, so the `uv add` in Chapter 2 is the whole dependency change.
- Changes to the agent made later are ordinary commits after Chapter 2; the Chapter 1 commit is not edited again.
