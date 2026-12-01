# PROTOTYPE: Chapter 2 walkthrough (throwaway, never merged)

Answers "The Chapter 2 walkthrough" (issue #36, map #33). Rough outline to react to, not the script.
Numbers come from the first-run capture (issue #34): 85,773 bookings, 8 requests, about $0.24.

## Choices (settled with the user, 2026-12-01)

- **A. `uv add`:** jump with `uv run demo chapter 2`, then open `pyproject.toml` on the nao-core line: "this is
  what `uv add "nao-core[anthropic,duckdb]"` writes; in your own project you type that".
- **B. Second question:** the Ch1 pain point, "What is the A/E by destination region for underwriting year 2026?".
- **C. Tabs:** Anatomy (long), Timeline (short); Folder left for followers.
- **D. Key:** no key beat on camera. The program tells you: without a key, `demo chat` stops with "No LLM key
  found", which says to put it in `.env` and (build note) points to the README's "LLM key" section.

## The walkthrough

| # | On screen | Typed / opened | Said (gist) |
|---|---|---|---|
| 0 | Ch1 dashboard, Performance tab | none | Ch1 ended on a question the dashboard can't answer. Today: install an agent, and before trusting it, look at exactly what it is given. |
| 1 | terminal | `uv run demo chapter 2` | Jump to the chapter. Prints the tag message. |
| 2 | `pyproject.toml` | the `nao-core[anthropic,duckdb]` line | nao is the open-source agent framework; this line is all `uv add` wrote. (A) |
| 3 | `nao/nao_config.yaml` | top to bottom | `databases`: our DuckDB warehouse, sync `columns` + `preview`, `metric_*` excluded: the Metric layer stays hidden. `llm`: Anthropic, Claude Opus 5.5, key read from the env, never written here. Never run `nao init`: it writes the key into this file. |
| 4 | terminal | `uv run demo sync` | nao reads the warehouse and writes what it found to disk. |
| 5 | `nao/databases/…/table=bookings/columns.md`, then `preview.md` | file tree + both files | Column names, types, a row count, "_No description available._", and 10 sample rows. That's all nao knows about Compass Assistance. Note the folder says `compass` (the file name), not `warehouse`. This is **Retrieved context**: it sits on disk until the agent reads it. |
| 6 | terminal, then browser | `uv run demo chat --inspect` | `--inspect` records every request nao sends to Claude. Ignore the terminal noise. Sign up with a throwaway account: it lives in `.nao-app/` on your machine. |
| 7 | nao chat | "What is the volume of bookings?" | 85,773 bookings and a monthly chart. Looks right. |
| 8 | nao chat | second question (B) | A confident table by region. Is it right? Before judging, look at what it was given. |
| 9 | `inspect/ch2-nao-setup/what-is-the-volume-of-bookings.html`, Anatomy | left column | **Upfront context**, sent with every question: a 16.5K-char system prompt that is generic (charts, SQL, stories, skills); one line is about us: `duckdb database=compass`. 17 tools, whose schemas outweigh the prompt. Our question: 31 characters. |
| 10 | same, Anatomy | right column | **Retrieved context**: the agent grepped for "booking", read `columns.md`, looked for a `RULES.md` that doesn't exist, ran 2 SQL queries. That's all of its knowledge of our business. |
| 11 | same, Anatomy | side calls | Two extra calls: a chat title, and a memory extractor that saves what it learns about you in `.nao-app/` for later chats. |
| 12 | same, Timeline | 8 rows | One question, 8 requests. The same Upfront context is resent at each step (mostly cache reads), the conversation grows, about $0.24. |
| 13 | the second question's page | Anatomy, right column | Nothing it read defines A/E. It guessed. |
| 14 | camera | none | Together this is the **Built-in context**: what nao gives the agent before anyone writes context. The agent answered anyway. **How can I trust this?** That's Chapter 3. |

Off camera: `uv run demo clean` (keeps `inspect/`), README "See the context".

## Draft tag message (`ch2-nao-setup`)

```
Chapter 2: Set up nao and see the Built-in context

What this chapter adds:
- nao, the Analytics agent's framework: `uv add "nao-core[anthropic,duckdb]"` and `nao/nao_config.yaml`
  (the DuckDB warehouse, Claude Opus 5.5, the Metric layer hidden)
- An LLM key, needed from `demo chat` on: Anthropic or OpenRouter, in your shell or `.env` (see the README)
- `uv run demo sync`: nao writes the table metadata (`columns.md`, `preview.md`) under `nao/databases/`
- `uv run demo chat --inspect`: chat with the Analytics agent (Claude only); every request is recorded as
  one page per question in `inspect/ch2-nao-setup/`
- `uv run demo clean`: removes nao's generated files and chat data; keeps `inspect/`
- The point: the agent answers from the Built-in context alone. Upfront, nao's generic instructions and
  17 tools; retrieved on demand, column names and sample rows. Nothing about Compass Assistance's business.

No Accuracy matrix yet. Chapter 3 asks "How can I trust this?" and starts measuring.
```
