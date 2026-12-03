# analytics-agent-crash-demo

A follow-along demo built around the fictional travel insurer **Compass Assistance**. It shows an actuarial
department moving from a **Legacy dashboard** to an **Analytics agent** backed by a **Context layer**, one
**Chapter** at a time, and from Chapter 3 on measures the agent's **Accuracy** at every step. All names and data are fictional.

**Following the video?** Each Chapter has a cheat sheet with every command in order: **<https://stephanefurderer.github.io/analytics-agent-crash-demo/>**.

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
| `uv run demo benchmark` | Ask the Benchmark questions with `nao test`, 3 runs each, and archive the run under the checked-out Chapter (see below). Costs API money; `--runs 1 --only NAME` makes a cheap trial run | yes |
| `uv run demo report` | Turn the archived runs into the Accuracy matrix (`benchmark-results/accuracy_matrix.md`) and its chart | no |
| `uv run demo results` | Open nao's test results viewer on the archived runs: each question's answer, the data it returned and the reference; `--port N` (default 8765) | no |
| `uv run demo clean` | Remove the local nao state for a clean start: chat users, history and memories (`.nao-app/`), synced metadata, `nao test` scratch. Keeps `inspect/` and `benchmark-results/` (add `--results` to remove the runs too). Never use `nao init` for this: it writes the key into `nao_config.yaml` | no |
| `uv run demo secret check [NAME...]` | Show the LLM route and where each secret comes from (shell, `.env`, Infisical), never the values | no |
| `uv run demo secret run [--name NAME]... -- CMD` | Run CMD with the LLM route (and named secrets) in its environment, e.g. `-- nao sync` | depends on CMD |
| `uv run pytest` | Run the code tests (no key, no cost) | no |

`reset`, `setup`, `dashboard` and `studio` accept `--path` (or the `COMPASS_WAREHOUSE` variable) to use another warehouse file.

## Chapters

Each Chapter is one annotated git tag named `chN-<slug>`. Its annotation says what the Chapter adds and, from
Chapter 3 on, gives its Accuracy matrix: read it with `git show <tag>`.

| Ch | Tag | Content | Context layer | Cheat sheet |
|---|---|---|---|---|
| 1 | `ch1-legacy-dashboard` | Setup, the Legacy dashboard and the pain point | none | [Chapter 1](https://stephanefurderer.github.io/analytics-agent-crash-demo/ch1-legacy-dashboard.html) |
| 2 | `ch2-nao-setup` | Set up nao and see the Built-in context | none: the agent has nao's Built-in context only | [Chapter 2](https://stephanefurderer.github.io/analytics-agent-crash-demo/ch2-nao-setup.html) |
| 3 | `ch3-accuracy` | How can I trust this? Measure the agent's Accuracy | none yet: the benchmark measures the Built-in context | [Chapter 3](https://stephanefurderer.github.io/analytics-agent-crash-demo/ch3-accuracy.html) |
| 4 | `ch4-context-layer` | Write the first Rules and a Skill, measure again | Rules (drafted by `write-context-rules`), the `loss-ratio-analysis` Skill | [Chapter 4](https://stephanefurderer.github.io/analytics-agent-crash-demo/ch4-context-layer.html) |
| 5 | `ch5-metric-layer` | Bonus: give the agent the Metric layer and the Business glossary, measure again | the above, plus the Business glossary and the Metric layer | [Chapter 5](https://stephanefurderer.github.io/analytics-agent-crash-demo/ch5-metric-layer.html) |

The cheat sheets are published at <https://stephanefurderer.github.io/analytics-agent-crash-demo/> from `cheatsheets/` on `main`. Read them there: after `demo chapter N`
the checked-out tag predates them, so `cheatsheets/` is not in your clone.

The tags are cut while the demo is recorded; until then, `demo chapter N` reports which chapters exist. Chapter 5
is a **Bonus chapter**: it ships with its recorded run and a cheat sheet, but is not in the video.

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

## Measure the agent

**Accuracy** is the share of **Benchmark questions** the agent answers correctly on every one of 3 runs. An agent
that is right once and wrong the next time can't be trusted with the answer, so one lucky run doesn't count.

A Benchmark question is a business question with a known correct answer, in a YAML file under `nao/tests/<set>/`:

```yaml
name: lookup_policy_count_2025          # unique: nao's results refer to questions by name
prompt: How many policies did we write in underwriting year 2025?
tags: [tier:lookup, set:working,        # one Tier (lookup, definition or judgment) and one set, the folder's
       trap:booking_vs_policy]          # and the mistakes it is meant to catch
sql: |                                  # the reference answer, written on the Metric layer
  SELECT count(policy_id) AS policy_count FROM metric_policies WHERE underwriting_year = 2025
```

`nao test` asks the agent the prompt and compares the numbers in its final answer with the reference answer's rows
(columns by name, row order ignored, numbers rounded). The agent never sees the questions: `nao/.naoignore` hides
`nao/tests/` from its file tools.

```sh
uv run demo benchmark --runs 1 --only lookup_policy_count_2025   # a cheap trial of one question
uv run demo benchmark                 # every question in the Working set, 3 runs each
uv run demo report                    # the Accuracy matrix by Tier, one column per Chapter
uv run demo results                   # nao's results viewer: every answer next to the reference
```

A run is filed under the Chapter whose tag is checked out (`demo chapter N`); anywhere else, say which with
`--chapter N` (ADR 0004). Trial runs are kept apart and never reach the matrix.

**You don't have to pay to follow along.** Each Chapter ships the run recorded for the video, under
`benchmark-results/`, so `uv run demo report` and `uv run demo results` work straight after `demo chapter N`, with
no key. Your own runs are added beside it and the latest one counts.

**From results to context.** `demo results` shows, per question and run, the agent's answer, the data it returned
and the reference answer. Two of nao's own skills, installed for Claude Code and Codex in this repo, take it from
there: `audit-context` reads the latest results and sorts each failure by cause, and `write-context-rules` writes
`RULES.md`. In your own project, install them with `uv run nao skills` (needs Node).

The demo's four questions sit in the **Working set**, the questions you look at while you write context. In your
own project, also write a few questions *before* any context work, put them in `nao/tests/heldout/` (tag
`set:heldout`) and never tune on them: that **Held-out set** tells you whether the context helps in general or
only on the questions you studied. Start small: a handful of questions your users really ask, one mistake each,
plus one control that should already pass.

**Cost.** Every run is a full agent conversation: about US$0.10 for a simple lookup, more for a multi-step one, so
4 questions x 3 runs cost a few dollars. The report lists each run's cost. An OpenRouter key needs enough credit
for nao's large per-request token budget; if it refuses, raise the key's limit or use an Anthropic key
(`COMPASS_LLM_PROVIDER=anthropic`).

## Where things live

- `src/compass/`: the generator, warehouse, Metric layer, dashboard, Analytics agent launcher and the `demo` CLI
- `inspect/`: one page per question asked with `demo chat --inspect`, by Chapter (git-ignored)
- `benchmark-results/`: the archived benchmark runs, by Chapter and set, and the Accuracy matrix (git-ignored)
- `nao/`: the Analytics agent's nao project: `nao_config.yaml`, the Rules (`RULES.md`), the Business glossary
  (`docs/glossary.md`), the Skills (`agent/skills/`), the Benchmark questions (`tests/`, hidden from the agent by `.naoignore`), and the metadata `demo sync` writes (git-ignored)
- `cheatsheets/`: the follow-along cheat sheet for each Chapter, as HTML pages, published to GitHub Pages by `.github/workflows/pages.yml`
- `docs/`: ADRs (`docs/adr/`), the chapter tag policy
- `GLOSSARY.md`: the demo's own vocabulary
