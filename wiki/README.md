---
title: odin Wiki
generated: {by: 'opencode/deepseek-v4.1-flash-free', at: '2026-12-16T19:27:37Z'}
description: "The page describes Odin’s wiki as a persistent, session-based knowledge base and establishes stable conventions for page layout, naming, OKF v0.2 frontmatter including date and resolution, and cross-linking, including specific legacy exceptions."
type: Reference
status: stable
tags: [wiki, conventions]
---

# odin Wiki

A persistent, compounding knowledge base for this project. Each page captures **one session** -
a debugging chase, a code review, an investigation into how something works, or a set of changes
- so the reasoning survives after the terminal scrollback is gone.

Inspired by [Karpathy's LLM-maintained wiki pattern](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f):
the human curates and directs; the agent does the bookkeeping (writing pages, cross-linking,
keeping the index current). Pages are plain Markdown so they stay human-readable and diff cleanly in git.

## Layout

- `README.md` - This file - conventions (the "schema").
- `TEMPLATE.md` - The one unified page template. Copy its fenced frontmatter block (not the file's
  own frontmatter) into a new page and fill in the placeholders.
- `INDEX.md` - Catalog of every page with a one-line summary. Kept current on each new page.
- `QUESTIONS.md` - Open questions from the Consistency Agent about wiki discrepancies, awaiting a human answer.
- `.sessions.json` - Maps session IDs to the wiki page each agent session produced.
- `pages/YYYY-MM-DD-<topic>.md` - The pages themselves.

## Naming convention

```
pages/YYYY-MM-DD-kebab-case-topic.md
```

- Date-prefixed so pages sort chronologically and filenames stay unique.
- `topic` is a short kebab-case slug of the subject (e.g. `multi-agent-plan-step`, `composite-command`).
- Meta files (`README.md`, `TEMPLATE.md`, `INDEX.md`, `QUESTIONS.md`) are **not** date-prefixed.

## Page types

Every page declares a `type` in its frontmatter. The template lists the recommended sections for each:

- `debug` - Chasing a symptom to a root cause. Symptom -> steps -> root cause -> fix.
- `investigation` - Understanding how a subsystem works / where a gap is. No single fix.
- `code-review` - Findings against a diff or branch. Numbered findings + summary table.
- `implementation` - A set of changes that were made. Steps with before/after + test results.

The meta files are the exceptions: `README.md`/`QUESTIONS.md` use type `Reference`,
`TEMPLATE.md` uses `Template`, and `INDEX.md` uses `Index`.

## Frontmatter

Every page is an OKF v0.2 concept with YAML frontmatter (see `TEMPLATE.md`). This is what makes
the wiki machine-queryable — you can grep for a ticket, a service, or a tag across all pages.

- `title`, `date`, `generated`, `description`, `type`, `status`, `resolution`, `session_id` -
  always set on concept pages (the meta files omit `date`, `resolution` and `session_id`).
- `date` - `YYYY-MM-DD`, mirroring the filename prefix.
- `generated` - `{ by: <producer>/<model> | process:<id> | human:<id>, at: <ISO 8601 UTC> }`,
  the page's last meaningful change.
- `description` - one sentence generated from the page contents.
- `status` - one of `draft`, `stable`, `deprecated`.
- `resolution` - one of `resolved`, `open`, `in-progress`, `reference`.
- `services`, `branch`, `tickets`, `tags` - set what applies on concept pages; leave empty
  (`[]` / `-`) otherwise (the meta files omit these fields entirely).
- `related` - filenames of pages this one links to. Keep it in sync with the markdown links in the body.

## Cross-linking

Link related pages inline with `[Title](/pages/filename.md)` (e.g.
`[OTel SSL cert debug](/pages/2026-07-09-otel-ssl-cert-debug.md)`) and mirror the filename in the
`related:` frontmatter list. The body link is bundle-relative and carries the target page title;
`related:` keeps the bare `.md` filename.

`/pages/...` is relative to the bundle root (`wiki/pages/`), not to the repository root, so GitHub's
repository view does not resolve these inline links. That is deliberate: the wiki tooling treats the
link as bundle-relative. Browse the wiki through `INDEX.md` on GitHub - its entries use
repository-relative `pages/...` links.

Cross-links are what turn a folder of notes into a knowledge graph - always link back to prior pages
on the same subsystem.

## Legacy exceptions

The no-GFM-tables rule in the umbrella `AGENTS.md` landed on 2026-08-24. Three pages predate it and
still contain tables: `2026-07-16-fix-type-errors-ci-flow`, `2026-07-16-merge-rebase-pr-comment-handlers`
(the survivor of the 2026-12-11 dedup merge of the three 2026-07-16 GitHub/PR search write-ups),
`2026-08-11-proterm-lynx-25-ebus-protocol`. They are
left as written - they were correct when authored, and the eBus payload tables lose information as
bullet lists. Do not reformat them in a consistency pass; new pages must follow the rule.
