# Follow-along cheat sheets

One HTML page per Chapter: every command shown in the video, in order. Read them online at **<https://stephanefurderer.github.io/analytics-agent-crash-demo/>**, or open
them from your clone:

```sh
open cheatsheets/index.html        # macOS
start cheatsheets/index.html       # Windows (PowerShell)
```

| Ch | Cheat sheet |
|---|---|
| 1 | [`ch1-legacy-dashboard.html`](ch1-legacy-dashboard.html) |
| 2 | [`ch2-nao-setup.html`](ch2-nao-setup.html) |
| 3 | [`ch3-accuracy.html`](ch3-accuracy.html) |
| 4 | [`ch4-context-layer.html`](ch4-context-layer.html) |
| 5 | [`ch5-metric-layer.html`](ch5-metric-layer.html) (bonus) |

They live on `main` only: `uv run demo chapter N` checks out a Chapter's tag, which predates them, so the folder
disappears from your clone while you are on a Chapter. Use the online pages instead.

Every page opens with a one-line banner: the Waitlist link (tagged `ref=cheatsheet`), then "Go to the homepage";
`tests/test_cheatsheets.py` fails a page without it, and CI (`.github/workflows/tests.yml`) runs it on every push
and pull request, so a new Chapter page needs the banner too. On paper the
banner gives way to a plain-text Waitlist line tagged `ref=print`, so printed signups are counted apart.

Every push to `main` that changes this folder republishes it (`.github/workflows/pages.yml`).
