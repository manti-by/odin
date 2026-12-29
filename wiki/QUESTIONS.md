---
title: odin Wiki — Open Questions
generated: {by: 'process:demetra', at: '2026-12-29T00:00:00Z'}
description: This reference page tracks unresolved wiki discrepancies for human review and explains how answers are applied and moved to Resolved, with one open question about the missing MNT-275 session id.
type: Reference
status: stable
tags: [wiki, questions]
---

# odin Wiki — Open Questions

Questions raised by the Consistency Agent when wiki pages disagree and the discrepancy could not
be resolved from the codebase, connected MCPs, or other data sources. A human answers inline in
the **Answer** field; on its next run the Consistency Agent applies the answer to the affected
pages and moves the entry to **Resolved**.

## Open

_Newest first. Entry format:_

<!--
### Q-001 — <short title of the discrepancy>

- **Date:** YYYY-MM-DD
- **Pages:** [<page A title>](/pages/<page-a-filename>.md), [<page B title>](/pages/<page-b-filename>.md)
- **Discrepancy:** <what the pages claim, and how the claims conflict>
- **Checked:** <sources consulted and why they didn't settle it — codebase paths, MCPs, docs>
- **Answer:** _(human writes here)_
-->

### Q-001 — MNT-275 page has placeholder session_id

- **Date:** 2026-12-29
- **Pages:** [MNT-275: Video library backend in odin](/pages/2026-10-31-mnt-275-video-backend.md)
- **Discrepancy:** The page sets `session_id: '-'` while `wiki/README.md` requires a real agent
  session id on every concept page; all other concept pages carry one.
- **Checked:** `wiki/.sessions.json` has no entry for `2026-10-31-mnt-275-video-backend.md`, and git
  history shows `session_id: -` since the original page import, so the original id cannot be
  recovered from the repository.
- **Answer:** _(human writes here)_

## Resolved

_Newest first. Moved here by the Consistency Agent, with a one-line note of what was applied._
