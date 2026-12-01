# analytics-agent-crash-demo

A follow-along demo built around the fictional travel insurer **Compass Assistance**. It shows an actuarial
department moving from a **Legacy dashboard** to an **Analytics agent** backed by a **Context layer**, one
**Chapter** at a time, and from Chapter 3 on measures the agent's **Accuracy** at every step. All names and data are fictional.

Everything runs locally: a DuckDB warehouse rebuilt from a seed, a Streamlit dashboard, and the
[nao](https://github.com/getnao/nao) agent. The only account you need is an LLM key: Anthropic or OpenRouter.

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

The Analytics agent calls Claude Opus 5.5 with your key, through Anthropic or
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
| `uv run demo sync` | Write the table metadata the agent can read (`nao/databases/`), from the warehouse | no |
| `uv run demo chat` | Sync, then open the Analytics agent (nao chat) in your browser. Claude only: other providers' keys in your shell are ignored | yes |
| `uv run demo chat --inspect` | The same, writing one page per question that shows what nao sent to the model (see below); `--inspect-port N` (default 8787) | yes |
| `uv run demo clean` | Remove the local nao state for a clean start: chat users, history and memories (`.nao-app/`), synced metadata. Keeps `inspect/`. Never use `nao init` for this: it writes the key into `nao_config.yaml` | no |
| `uv run demo secret check [NAME...]` | Show the LLM route and where each secret comes from (shell, `.env`, Infisical), never the values | no |
| `uv run demo secret run [--name NAME]... -- CMD` | Run CMD with the LLM route (and named secrets) in its environment, e.g. `-- nao sync` | depends on CMD |
| `uv run pytest` | Run the code tests (no key, no cost) | no |

`reset`, `setup`, `dashboard` and `studio` accept `--path` (or the `COMPASS_WAREHOUSE` variable) to use another warehouse file.

## Chapters

Each Chapter is one annotated git tag named `chN-<slug>`. Its annotation says what the Chapter adds and, from
Chapter 3 on, gives its Accuracy matrix: read it with `git show <tag>`.

| Ch | Tag | Content | Context layer |
|---|---|---|---|
| 1 | `ch1-legacy-dashboard` | Setup, the Legacy dashboard and the pain point | none |
| 2 | `ch2-nao-setup` | Set up nao and see the Built-in context | none: the agent has nao's Built-in context only |
| 3 | to come | How can I trust this? An Accuracy strategy, its cost, and when a human must decide | none yet |
| later | to come | Add pieces of the Context layer, measure again, answer the loss-ratio drift; then governance and wrap-up | built up chapter by chapter |

Each chapter is planned once the previous one is tagged, so later tags are named then. The tags are cut while the
demo is recorded; until then, `demo chapter N` reports which chapters exist.

### Jumping to a Chapter

```sh
uv run demo chapter 2
```

This

1. checks out the tag `ch2-nao-setup`, the one annotated tag matching `ch2-*` (a detached HEAD). The Context layer is versioned, so the checkout puts it in
   exactly that chapter's state: you never see context from a later chapter;
2. syncs `.venv/` to that chapter's `uv.lock` (`uv sync`), so it has exactly that chapter's packages: back at
   Chapter 1, nao is uninstalled again;
3. rebuilds the warehouse from the seed with that chapter's code;
4. prints the chapter's annotation.

If you have local changes (for example your own context file), the jump is refused so they are not mixed into the
chapter. Commit or stash them first, or use `uv run demo chapter 2 --force` to discard them. `--force` deletes
untracked files too, but keeps ignored ones such as `.venv/` and the warehouse.

Go back to the latest version with `git switch main && uv run demo reset`. Compare two chapters with
`git diff ch1-legacy-dashboard ch2-nao-setup` (add `--stat` for a list of changed files).

Run the commands from the repo root. The tag policy (tags are re-cut until recording, then frozen) and the
annotation convention are in [docs/chapters.md](docs/chapters.md).

## See the context

An agent is **model + context + environment**. To see the context, everything nao sends to the model:

```sh
uv run demo sync              # nao writes what it knows about the warehouse to nao/databases/
uv run demo chat --inspect    # ask a question in the chat, then open its page in inspect/
```

`demo sync` writes, per table, `columns.md` (column names and types, a row count, "_No description available._")
and `preview.md` (10 sample rows) under `nao/databases/`. That is all nao knows about the warehouse.

`--inspect` starts a proxy on `127.0.0.1:8787` and points nao at it. The proxy forwards every request unchanged to
Anthropic or OpenRouter and streams the answer back. For each question it writes one self-contained page,
`inspect/<chapter tag>/<question>.html` (git-ignored), rewritten after every request while the agent works: reload
it for the latest. The terminal prints one line per request with the page's name; ignore the rest of nao's output.
The proxy strips the key: no page and no output ever contains it. Asking the same question again writes a new page
with a time suffix, and `demo clean` keeps `inspect/`, so a later Chapter can compare against this one's pages.

One question is several requests: the agent's steps, plus side calls nao makes for a chat title and to extract
memories about you. The page has three tabs:

1. **Anatomy** (the default): the **Upfront context**, sent with every question before the agent does anything
   (nao's system prompt by section, its tools with their schemas, your question), drawn to scale, next to the
   **Retrieved context**: what the agent chose to read with its tools (the synced `columns.md`, for instance) and
   the query results it got. Side calls are listed below.
2. **Timeline**: one row per request with its input tokens and, through OpenRouter, its cost. The same Upfront
   context is sent again at every step while the conversation grows.
3. **Folder**: the same content as files (`upfront/`, `retrieved/`, `queries/`, `side-calls/`, `steps/`), raw
   requests included.

Together, the Upfront and Retrieved context are the agent's **Built-in context**: what nao gives it before anyone
writes any context.

## Where things live

- `src/compass/`: the generator, warehouse, Metric layer, dashboard, Analytics agent launcher and the `demo` CLI
- `inspect/`: one page per question asked with `demo chat --inspect`, by Chapter (git-ignored)
- `nao/`: the Analytics agent's nao project: `nao_config.yaml`, and the metadata `demo sync` writes (git-ignored)
- `docs/`: ADRs (`docs/adr/`), the Business glossary (`docs/business/GLOSSARY.md`), the chapter tag policy
- `GLOSSARY.md`: the demo's own vocabulary
