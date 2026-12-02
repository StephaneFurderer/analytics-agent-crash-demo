# Chapter 1 has no agent; Chapter 2 installs nao

A follower at `ch1-legacy-dashboard` has the warehouse, the Metric layer, the Legacy dashboard and `demo secret`, but no nao: no `nao-core` dependency, no `nao/` project, and none of the agent's code or commands. Chapter 2 (`ch2-nao-setup`) adds nao with the setup, sync, chat, inspect and clean pieces only: the `nao-core[anthropic,duckdb]` dependency (what `uv add "nao-core[anthropic,duckdb]"` writes), `nao/nao_config.yaml`, and `demo sync`, `demo chat [--inspect]` and `demo clean`. So `git diff ch1-legacy-dashboard ch2-nao-setup` shows exactly what installing the agent brings. On camera, Chapter 2 jumps to its tag and shows the line `uv add` wrote rather than typing it: at Chapter 1 the commands that use nao don't exist yet, and a changed lockfile would block the jump.

Chapter 3 (`ch3-accuracy`), which is about measuring the agent, brings back only part of the benchmark material: the `benchmark` and `report` commands, `nao/.naoignore` and four Benchmark questions in `nao/tests/` (`lookup_booking_count_2025`, `lookup_policy_count_2025`, `definition_earned_premium_2026`, `judgment_ae_by_region_2026`), run 3 times each. `definition_earned_premium_2026` replaced `definition_ae_2025` after the first paid run: the agent answered the 2025 A/E correctly with no context, so Chapter 4 would have had nothing to fix (#42). The `judge` command, the Exploratory questions, the Held-out set and the other Working-set questions stay parked on `parked/ch3-benchmark`: running the full set on camera costs too much, and a small hand-picked set is enough to show how to start a benchmark.

The Chapter 1 cut is a commit on `main` that removes the agent. It is put back across two chapters, by ordinary commits, not by one revert commit and not by rewriting the history before the Chapter 1 tag.

*Amended 2026-12-01, before anything was published: Chapter 2 was first planned to restore everything at once and was named `ch2-raw-schema`.*

*Amended 2026-12-02, before Chapter 3 was built: Chapter 3 was first planned to bring back all the benchmark material, `judge` and the Exploratory questions included.*

## Considered options

- **Keep the agent code at Chapter 1 and only leave `nao-core` out**: rejected, `nao/` and `demo chat` would sit in Chapter 1 without working, so the code would show Chapter 2 before the video does.
- **Rewrite history so earlier commits never had the agent**: rejected, it needs a force push of a published `main` and much more work, for a cleaner log that followers don't read.
- **Restore the whole agent, benchmark included, in Chapter 2**: rejected, Chapter 2 is about seeing what the agent receives; the benchmark belongs to the chapter that asks how to trust it.

## Consequences

- `demo chapter N` runs `uv sync --frozen` after the checkout. `uv run` only adds packages, so without it nao would stay in `.venv/` after going back to Chapter 1.
- `.gitignore` keeps the nao entries (`.nao-app/`, `nao/databases/`, `inspect/`, `benchmark-results/`, ...) at Chapter 1. Without them a follower coming back from a later chapter would see that local state as untracked files, and the next `demo chapter N` would refuse to run.
- `matplotlib` (the Accuracy matrix chart) stays a dependency at Chapter 1, so the `uv add` in Chapter 2 is the whole dependency change.
- Changes to the agent made later are ordinary commits after Chapter 2; the Chapter 1 commit is not edited again.
