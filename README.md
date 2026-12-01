# analytics-agent-crash-demo

A follow-along demo built around the fictional travel insurer **Compass Assistance**. It shows an actuarial
department moving from a **Legacy dashboard** to an **Analytics agent** backed by a **Context layer**, one
**Chapter** at a time, and measures the agent's **Accuracy** at every step. All names and data are fictional.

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
| `uv run demo clean` | Remove the local nao state for a clean start: chat history (`.nao-app/`), `inspect/`, synced metadata, test scratch. Keeps `benchmark-results/` unless `--results`. Never use `nao init` for this: it writes the key into `nao_config.yaml` | no |
| `uv run demo chat` | Open the Analytics agent (nao chat) | yes |
| `uv run demo chat --inspect` | The same, logging each request nao sends to the model into `inspect/` (see below); `--inspect-port N` (default 8787) | yes |
| `uv run demo inspect` | Show the latest captured request: system prompt, tools, messages, with sizes; `--all` to list, `N` to pick one, `--full` for tool schemas, `--html` for a page | no |
| `uv run demo benchmark` | Run the Benchmark questions (3 runs each) for the current Chapter; `--set heldout`, `--chapter N`; `--runs N` / `--only NAME` for a cheaper trial run | yes, costs money |
| `uv run demo judge` | Score the current Chapter's Exploratory questions run against its rubric, Claude as judge; `--chapter N` | yes, costs money |
| `uv run demo report` | Turn benchmark results into the Accuracy matrix and a chart, plus Exploratory scores (`benchmark-results/`) | no |
| `uv run demo secret check [NAME...]` | Show the LLM route and where each secret comes from (shell, `.env`, Infisical), never the values | no |
| `uv run demo secret run [--name NAME]... -- CMD` | Run CMD with the LLM route (and named secrets) in its environment, e.g. `-- nao test` | depends on CMD |
| `uv run pytest` | Run the code tests (no key, no cost) | no |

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

## See the context

An agent is **model + context + environment**. To see the context, the exact request nao sends to the model:

```sh
uv run demo chat --inspect    # ask a question in the chat, then, in another terminal:
uv run demo inspect           # the latest request, in three parts with their sizes
```

`--inspect` starts a logging proxy on `127.0.0.1:8787` and points nao at it. The proxy forwards every request unchanged
to Anthropic or OpenRouter, streams the answer back, and saves each request body as a JSON file in `inspect/`
(git-ignored), plus a readable Markdown file per request (`inspect/<time>.md`, everything in full), and prints one line
per request in the terminal with that file's name. It strips the key: no file and no output ever contains it.
Each Markdown file, and `demo inspect` on screen, splits a request into

1. the **system prompt**: nao's own instructions,
2. the **tool definitions**: name and description (`--full` adds each input schema),
3. the **messages**, by role: your question, the agent's tool calls, the tool results,

with the size of each part and the input tokens the provider reported (cached and uncached). Look for the synced
table descriptions: they are the part `nao sync` added; the rest is what nao provides from the start. `--html` also writes
the view as a page next to the JSON file, easier to scroll on screen. Only Messages requests are shown; anything else
nao calls is forwarded and logged too. `uv run demo clean` empties `inspect/` (and the rest of the local nao state).

## Benchmark and the Accuracy matrix

```sh
uv run demo chapter 3            # the Chapter whose agent you want to measure
uv run demo benchmark            # Working set; add --set heldout for the Held-out set
uv run demo report               # Accuracy matrix + chart in benchmark-results/
```

- `demo benchmark` syncs the table metadata, starts a private `nao chat` server (ports 5105/8105, so an open
  `demo chat` keeps running), signs up a throwaway local user on it, runs `nao test -k 3` on one set and stops the
  server. The run is filed under `benchmark-results/ch<N>/<set>/`. The Chapter is the `chN-*` tag checked out; on
  any other commit, say which Chapter the run is for with `--chapter N` (see
  [ADR 0004](docs/adr/0004-benchmark-runs-filed-by-chapter.md)). Re-running replaces that Chapter's result in the
  report (the latest file wins; older files are kept).
- **Trial runs** are for iterating on a Chapter's context cheaply: `--runs 1` asks each question once, and
  `--only NAME` (repeatable) asks only the named questions. Either makes the run a trial, filed under
  `benchmark-results/ch<N>/<set>/trial/`. The report never reads trials, so a trial never replaces a Chapter's
  3-run result. Exploratory trials are not judged.
- `demo report` reads the latest run of each Chapter and set, and writes `accuracy_matrix.md` and
  `accuracy_matrix.png`. A question is correct only if all 3 runs pass. The Working set and the Held-out set are
  separate tables: Held-out results never count towards Working-set Accuracy. It needs no key and costs nothing.
- `benchmark-results/` is git-ignored, so it survives `demo chapter N` and the matrix collects a column per Chapter.

### Adding a Benchmark question

One YAML file per question in `nao/tests/working/` (or `nao/tests/heldout/`):

```yaml
name: lookup_policy_count_2025        # unique across all questions
prompt: How many policies did we write in underwriting year 2025?
tags: [tier:lookup, set:working,      # tier: lookup | definition | judgment; set matches the folder
       trap:booking_vs_policy]        # optional: the actuarial traps it probes
sql: |                                # the reference answer, from the Metric layer (metric_* views)
  SELECT count(policy_id) AS policy_count FROM metric_policies WHERE underwriting_year = 2025
```

nao compares the agent's answer with the reference SQL's result: same columns, rows in any order, numbers to 2
decimals. The warehouse file the agent queries has no Metric layer before Chapter 6
([ADR 0005](docs/adr/0005-metric-layer-applied-per-connection.md)), so `demo benchmark` computes each reference answer
through the Metric layer first and hands nao the result as literal rows (staged in the git-ignored `nao/tests/_run/`).
`uv run pytest` checks every question's tags and runs its reference SQL on a fresh warehouse; it never runs
the agent. The agent can't read `nao/tests/` (`nao/.naoignore`), so the reference SQL can't leak into its answers.

### The Working set

26 questions in `nao/tests/working/`: 8 Lookup, 8 Definition, 10 Judgment. They are asked the way an actuary
would ask them, with the ambiguity left in: the Context layer is what has to resolve it, using the definitions in
the [Business glossary](docs/business/GLOSSARY.md). Each targets one or more actuarial traps, named in its
`trap:<id>` tags:

| Trap | What goes wrong | Questions |
|---|---|---|
| `booking_vs_policy` | counting Policies where Bookings are meant | 5 |
| `pure_vs_commercial` | the wrong premium basis (A/E is on Pure premium, Loss ratio on Commercial) | 10 |
| `purchase_vs_departure` | the departure year instead of the Underwriting year (purchase) | 10 |
| `written_vs_earned` | written premium where Earned premium is meant | 7 |
| `immature_year` | treating immature 2026 as final (no IBNR) | 8 |
| `expert_judgment` | leaving out the Development factors or the Hurricane loading | 8 |
| `geographic_ae` | A/E by destination region, which the Legacy dashboard can't show | 3 |

The `expert_judgment` questions use the assumptions in their reference answers, so they are expected to fail until
Chapter 5 adds them to the context. `uv run pytest` also checks that every trap is covered, that each Expert-judgment
answer changes when the assumptions are taken out, and that no answer names a different segment, region or A/E band
when the book is drawn with another seed (so "correct" never hangs on noise).

### Exploratory questions and the rubric

Open questions such as "What's driving our underperformance?" have no single correct number. They live in
`nao/tests/exploratory/`, one YAML each with `tags: [set:exploratory]`, no `sql`, and a published `rubric`: a list
of `{id, criterion}`, each a finding a good answer makes (for example "found the destination effect", "stated that
2026 is immature", "did not invent a cause"). The rubric sits under `nao/tests/`, so the agent never sees it.

```sh
uv run demo benchmark --set exploratory   # runs them 3 times with nao test, then judges the answers
uv run demo judge                         # (re-)judge the current Chapter's latest Exploratory run
```

The judge is Claude Opus 5.5, on the same route and key as the agent. Per answer it gets the question, the rubric and the
answer, and says which criteria are met. Its prompts, raw replies and per-criterion verdicts are saved next to the run
as `benchmark-results/ch<N>/exploratory/scores_<stamp>.json`, for review. `demo report` shows them in a separate
"Exploratory questions" section (score = share of criteria met, averaged over the runs, plus runs meeting each
criterion); they are never part of Accuracy or the matrix chart.

## Benchmark cost

The benchmark runs only when you ask for it, per Chapter. Each Benchmark question is asked 3 times, and each
answer is then checked by the model in a short follow-up (it writes the query that returns the final answer).

**Estimate, not yet measured:** the Working set has 26 questions, so one Chapter's run is 78 agent conversations of
roughly 30k input and 2k output tokens, plus 78 shorter checks: about 100 full conversations' worth, or **roughly
US$10 to US$30** at Claude Opus list prices. The Held-out set adds a smaller, separate run. Chat in the web UI costs cents per question. `nao test`
reports the actual cost of each run in its results, and this section will be updated with measured numbers.
One measured data point so far: a simple Lookup question cost US$0.09 (57k tokens over 3 tool calls, 7.6 s).
nao already uses Anthropic prompt caching (the system prompt is cached for an hour, the conversation for five
minutes), so questions after the first in a run reuse the cached context at a fraction of the input price.
To keep costs down while building a Chapter's context, use trial runs (`--runs 1`, `--only NAME`) and run the full
3-run benchmark once, for the number that goes in the Chapter's tag.
Set a spending limit in the Anthropic or OpenRouter console if you want a hard cap. OpenRouter adds a small fee on top of Anthropic's prices.

## Where things live

- `src/compass/`: the generator, warehouse, Metric layer, dashboard, Analytics agent launcher and the `demo` CLI
- `inspect/`: requests captured by `demo chat --inspect` (git-ignored)
- `nao/`: the Analytics agent's nao project (its Context layer); `nao/tests/` holds the Benchmark questions
- `docs/`: ADRs (`docs/adr/`), the Business glossary (`docs/business/GLOSSARY.md`), the chapter tag policy
- `GLOSSARY.md`: the demo's own vocabulary
