# analytics-agent-crash-demo

A follow-along demo built around the fictional travel insurer **Compass Assistance**. It shows an actuarial
department moving from a **Legacy dashboard** to an **Analytics agent** backed by a **Context layer**, one
**Chapter** at a time, and measures the agent's **Accuracy** at every step. All names and data are fictional.

Everything runs locally: a DuckDB warehouse rebuilt from a seed, a Streamlit dashboard, and the
[nao](https://github.com/getnao/nao) agent, which Chapter 2 installs. The only account you need is an LLM key:
Anthropic or OpenRouter.

## Setup

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/). Nothing else: no Python, Node or
   database install. `uv` installs the pinned Python (3.13) and every dependency on first run.
   - macOS / Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`
   - Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
2. Clone the repo and, from its root, run:

   ```sh
   uv run demo setup
   ```

   This installs the dependencies, builds the warehouse at `warehouse/compass.duckdb` and checks your LLM key.
3. From Chapter 2 on, the agent needs an LLM key (see below).
4. Work through [Phase one: setup and architecture decisions](docs/phase-one-setup.md) before Chapter 2.

**Platforms.** Setup is tested on macOS (Apple silicon). Windows 10/11 on x86-64 should work the same way: `uv`,
DuckDB, Streamlit and nao all ship Windows builds, and nothing needs Node or WSL. It has not been tested on
Windows yet. Run the commands from PowerShell, and set the key with `$env:ANTHROPIC_API_KEY = "sk-ant-..."` (or a `.env` file).
Windows on ARM is not supported by nao.

## LLM key

The Analytics agent, the benchmark and the judge call Claude Opus 5.5 with your key, through Anthropic or
OpenRouter; nothing else is hosted (Infisical is optional). Any one of these works; `demo` takes the first it finds:

1. **Your shell**: `export ANTHROPIC_API_KEY=sk-ant-...` or `export OPENROUTER_API_KEY=sk-or-...`
   (PowerShell: `$env:ANTHROPIC_API_KEY = "sk-ant-..."`).
2. **A `.env` file** at the repo root, gitignored: copy `.env.example` to `.env` and fill in one key.
3. **Infisical** (optional): after `infisical login`, `OPENROUTER_API_TOKEN` or `ANTHROPIC_API_TOKEN` from the
   `infra` project, `prod` environment. Override with `INFISICAL_ENV` or `INFISICAL_PROJECT_ID`.

Either way the model is `claude-opus-5-5`: an Anthropic key goes straight to Anthropic, an OpenRouter key goes
through OpenRouter's Anthropic-compatible endpoint (served as `anthropic/claude-opus-5.5`). Within a source OpenRouter is tried first. There is no automatic fallback: if
OpenRouter fails, set `COMPASS_LLM_PROVIDER=anthropic` (or `openrouter`) to force a provider.

```sh
uv run demo secret check      # which route and which source; never prints the key
```

Create a key at <https://console.anthropic.com/> or <https://openrouter.ai/keys>. Chapter 1 (setup, warehouse and
dashboard) does not need one. Never commit it.

## Commands

| Command | What it does | Needs the key |
|---|---|---|
| `uv run demo setup` | One-time setup after cloning: dependencies, warehouse, key check | no |
| `uv run demo reset` | Rebuild the warehouse from the seed. Identical every time; use it to undo any experiment | no |
| `uv run demo dashboard` | Open the Legacy dashboard in your browser | no |
| `uv run demo studio` | Query the warehouse in DuckDB's browser UI, with the Metric layer (`metric_*` views) applied; read-only | no |
| `uv run demo chapter N` | Jump to Chapter N (see below) | no |
| `uv run demo secret check [NAME...]` | Show the LLM route and where each secret comes from (shell, `.env`, Infisical), never the values | no |
| `uv run demo secret run [--name NAME]... -- CMD` | Run CMD with the LLM route (and named secrets) in its environment, e.g. `-- nao test` from Chapter 2 on | depends on CMD |
| `uv run pytest` | Run the code tests (no key, no cost) | no |

Chapter 2 installs nao (`uv add "nao-core[anthropic,duckdb]"`) and adds the Analytics agent's commands: `chat`,
`inspect`, `benchmark`, `judge`, `report` and `clean`.

`reset`, `setup`, `dashboard` and `studio` accept `--path` (or the `COMPASS_WAREHOUSE` variable) to use another warehouse file.

## Chapters

Each Chapter is one annotated git tag named `chN-<slug>`. Its annotation says what the Chapter adds and gives its
Accuracy matrix: read it with `git show <tag>`.

| Ch | Tag | Content | Context layer |
|---|---|---|---|
| 1 | `ch1-legacy-dashboard` | Setup, the Legacy dashboard and the pain point | none |
| 2 | `ch2-raw-schema` | Agent on the raw schema | synced table metadata only |
| 3 | `ch3-rules` | Plus Rules and annotations | Rules, per-table annotations |
| 4 | `ch4-business-glossary` | Plus the Business glossary | the Business glossary as a context document |
| 5 | `ch5-expert-judgment` | Expert judgment | the actuary's development factors, hurricane loading, Rules on immaturity |
| 6 | `ch6-metric-layer` | Metric layer | the Metric layer definitions |
| 7 | `ch7-trust` | Trust and the Ripple effect | Held-out set, regression suite, a coding agent refitting the pricing GLM |

The tags are cut while the demo is recorded; until then, `demo chapter N` reports which chapters exist.

### Jumping to a Chapter

```sh
uv run demo chapter 3
```

This

1. checks out the tag `ch3-rules`, the one annotated tag matching `ch3-*` (a detached HEAD). The Context layer is versioned, so the checkout puts it in
   exactly that chapter's state: you never see context from a later chapter;
2. syncs `.venv/` to that chapter's `uv.lock` (`uv sync`), so it has exactly that chapter's packages: back at
   Chapter 1, nao is uninstalled again;
3. rebuilds the warehouse from the seed with that chapter's code;
4. prints the chapter's annotation.

If you have local changes (for example your own context file), the jump is refused so they are not mixed into the
chapter. Commit or stash them first, or use `uv run demo chapter 3 --force` to discard them. `--force` deletes
untracked files too, but keeps ignored ones such as `.venv/` and the warehouse.

Go back to the latest version with `git switch main && uv run demo reset`. Compare two chapters with
`git diff ch3-rules ch4-business-glossary` (add `--stat` for a list of changed context files).

Run the commands from the repo root. The tag policy (tags are re-cut until recording, then frozen) and the
annotation convention are in [docs/chapters.md](docs/chapters.md).

## Where things live

- `src/compass/`: the generator, warehouse, Metric layer, dashboard and the `demo` CLI
- `docs/`: ADRs (`docs/adr/`), the Business glossary (`docs/business/GLOSSARY.md`), the chapter tag policy
- `GLOSSARY.md`: the demo's own vocabulary
