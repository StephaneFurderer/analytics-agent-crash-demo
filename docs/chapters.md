# Chapter tags

Each **Chapter** is an annotated git tag on a linear `main`. `uv run demo chapter N` checks it out and resets the
warehouse and the Context layer to it (see the README).

## Naming

`chN-<slug>`, exactly one annotated tag per Chapter. `demo chapter N` resolves the single annotated tag matching
`chN-*` and refuses if there are none or several (lightweight tags are ignored).

| Ch | Tag |
|---|---|
| 1 | `ch1-legacy-dashboard` |
| 2 | `ch2-nao-setup` |
| 3 | `ch3-accuracy` |
| 4 | `ch4-context-layer` |
| 5 | `ch5-metric-layer` |

Chapter 5 is the last one, and a **Bonus chapter**: tagged and benchmarked like the others, but not recorded.

Re-cut a tag under the same name; never leave an old and a new tag for one Chapter side by side.

## Annotation convention

The tag message is what a follower reads instead of watching the video. `demo chapter N` prints it after the jump,
and `git tag -n99 ch2-nao-setup` or `git show ch2-nao-setup` shows it at any time. Use this shape:

```
Chapter N: <title>

What this chapter adds:
- <the context files, code or data introduced, in one line each>
- <the point the chapter makes>

Accuracy matrix (Working set, correct on all 3 runs):

| Tier       | Ch3 | Ch4 | ... | ChN |
|------------|-----|-----|-----|-----|
| Lookup     |  x% |  x% |     |  x% |
| Definition |  x% |  x% |     |  x% |
| Judgment   |  x% |  x% |     |  x% |

Held-out set: <x% overall, or "not run in this chapter">
Benchmark: <date>, <model>, <cost reported by nao test>
```

- The title matches the chapter table in the README.
- The matrix comes from `uv run demo report` for that chapter. Chapters 1 and 2 have none: Chapter 1 has no agent,
  and measuring starts in Chapter 3. Their messages end with a line saying so instead.
- Each chapter's matrix includes all earlier chapters' columns, so the latest tag carries the full story.

Create a tag with the message in a file, so the table stays intact:

```sh
git tag -a ch2-nao-setup -F ch2.txt          # first cut
git tag -a -f ch2-nao-setup -F ch2.txt <sha> # re-cut (before publishing only)
```

## Tag policy

- **Until recording, tags are re-cut freely.** Fixing an earlier chapter means rewriting `main` from that point and
  re-cutting that chapter's tag and every later one, so each chapter stays clean on camera.
- **Once a chapter is recorded and published, its tag is frozen.** It is never moved or deleted, and `main` is no
  longer rewritten before it. Later fixes are new commits on `main`; if a fix matters to followers, say so in the
  README rather than moving the tag. This keeps followers' clones and links working.
- Pushing a re-cut tag needs `git push --force origin <tag>`. After publishing, never do that.
