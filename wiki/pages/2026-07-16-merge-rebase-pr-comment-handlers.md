---
title: Merge/Rebase PR Comment Handlers — Not Found
date: '2026-07-16'
generated: {by: 'process:demetra', at: '2026-12-11T00:00:00Z'}
description: An exhaustive search found no existing GitHub PR merge/rebase comment handlers, webhook processing, or notification read-state tracking in odin, so any such integration must be built from scratch while current WebPush notifications remain fire-and-forget without read status; this page consolidates three same-day (2026-07-16) write-ups of that search.
type: investigation
status: stable
resolution: resolved
session_id: ses_0936bf8b4ffeicx7i5kyhe8LEa
services: []
branch: master
tickets: []
tags: [github, pr, webhooks, notifications, pr-comments, search, merge, rebase]
related: []
---

# Merge/Rebase PR Comment Handlers — Not Found

## TL;DR

Exhaustive search for GitHub PR merge/rebase comment handlers, notification mark-as-read logic, and webhook processing found **no relevant code**. The codebase has no GitHub integration features whatsoever — the only `pull_request` reference is a GitHub Actions CI workflow trigger.

## Net effect

Any GitHub PR/webhook integration would need to be built from scratch. The existing notification system is WebPush push only, with no read-status tracking.

> **Note 2026-09-29 (Consistency Agent):** corrected "Firebase Cloud Messaging" → WebPush here and
> below — `odin/apps/core/webpush.py` uses `pywebpush` (standard WebPush), not FCM.

> **Merge note 2026-12-11:** this page consolidates three same-day write-ups of the 2026-07-16 search.
> The sibling pages `2026-07-16-github-pr-webhooks-search.md` (search-scope detail, build-from-scratch
> follow-ups) and `2026-07-16-merge-rebase-pr-comment-listener.md` (external listener report, below)
> were merged into this page and deleted; no findings were lost.

## Areas explored

### GitHub PR / Webhook code

Searched for `merge`, `rebase`, `pull_request`, `pr_comment`, `issue_comment`, `webhook` across all Python files in `odin/apps/`, `odin/api/`, and `odin/`. No matches.

### Notification mark-as-read

Searched for `mark_read`, `mark_as_read`, notification read-state models, and view-level read tracking. No matches.

### Notification system (existing)

- **`odin/apps/core/webpush.py`** — Sends WebPush push notifications. No read tracking.
- **`odin/apps/core/models.py`** — `Device` model for WebPush subscriptions. No notification read-status field.

### Tangential matches (false positives)

| File                             | Match                  | Why irrelevant                |
| -------------------------------- | ---------------------- | ----------------------------- |
| `.github/workflows/checks.yml`   | `pull_request:`        | CI workflow trigger, not code |
| `.pre-commit-config.yaml`        | `check-merge-conflict` | Pre-commit hook, not runtime  |
| `odin/tests/api/test_relays.py`  | "merges" in docstring  | About relay schedule merging  |
| `odin/tests/api/test_sensors.py` | "merges" in docstring  | About sensor data merging     |

## Searched

| Area                      | Keywords                                        | Result                                                                                                     |
| ------------------------- | ----------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| All Python/JS/HTML source | `merge`, `rebase`, `pull_request`, `pr_comment` | Only unrelated hits: migration comments, test fixture comments, AGENTS.md workflow docs                    |
| All source                | `webhook`                                       | No matches                                                                                                 |
| All source                | `mark_read`, `mark_as_read`                     | No matches                                                                                                 |
| All source                | `notification` + read state                     | `webpush.py` sends push notifications but no read tracking; no `Notification` model with read/unread field |
| `odin/apps/`, `odin/api/` | Any GitHub/diff/PR endpoint or handler          | None                                                                                                       |
| `.github/workflows/`      | CI triggers on `pull_request`                   | Standard CI — not an application webhook handler                                                           |

Additional scope from the sibling search write-up:

- **Merge/rebase/PR keywords** (`merge`, `rebase`, `pull_request`, `pr_comment`, `webhook`) were also
  searched in `odin/services/` in addition to `odin/apps/` and `odin/api/`.
- **Read-state keywords** (`mark_read`, `mark_as_read`, `notification`) were also searched in
  `odin/static/js/`.
- **`github`, `pull request`, `pr`** (app code) were searched across the whole project.

## Existing notification surface

- **`odin/apps/core/webpush.py`** — Sends browser push notifications via `pywebpush` (no WebSocket). Fire-and-forget only; no persistence, no read/unread state.
- **`odin/static/js/sw.js`** — Django-era service worker handling `notificationclick` /
  `notificationclose` for browser push notifications (now orphaned; the live worker is
  `frontend/src/sw.ts`, built to `frontend/dist/sw.js` and served by Django — corrected
  2026-12-11).
- **`odin/apps/core/models.py`** — `Device` and `Log` models only; no notification read-state model. The `Log` model stores raw events but has no read-state field.

## External listener report (not in odin)

One of the merged sibling write-ups was framed as a debug page for a merge/rebase PR comment listener
that "unconditionally marks notifications as read even when processing errors or returning empty
results, silently dropping notifications" — its reported root cause was a `mark_as_read` call running
unconditionally after every attempt, and its suggested fix was to gate that call behind a success
condition (only mark read when the operation did meaningful work).

> **Note 2026-08-24 (Consistency Agent):** verified against the current codebase
> (`rg 'mark_as_read|mark_read|webhook|pull_request'` over all Python) that no
> such listener or notification read-state code exists anywhere in odin. The two
> same-day investigations merged into this page reached the same conclusion independently, so
> this page describes a component outside the odin codebase; kept for
> reference, `status` changed from `open` (no fix is owed here).

That report is preserved here for provenance only: it does not describe odin code, and no fix is owed
in this repository. The gating suggestion applies to the external component, wherever it lives.

---

## Follow-ups

- None owed in odin — this was a scoping/inventory task.
- If GitHub webhook integration is desired, a new endpoint (e.g. `/api/v1/webhooks/github/`) plus
  signature verification logic would need to be built from scratch.
- If notification read-tracking is needed, a `Notification` model with `is_read` and a read-receipt
  API would need to be added.
- External listener only: gate its `mark_as_read` call behind a success condition and test with
  error, empty, and success scenarios. Not applicable to odin.

## References

- Related: None — the two sibling 2026-07-16 write-ups were merged into this page on 2026-12-11
  (see the merge note above).
- External: Search performed per user request to locate merge/rebase PR comment processing code.
