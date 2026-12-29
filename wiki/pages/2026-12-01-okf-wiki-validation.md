---
title: OKF v0.2 wiki validation
date: '2026-12-01'
generated: {by: 'opencode/deepseek-v4.1-flash-free', at: '2026-12-16T19:27:37Z'}
description: "Migrated the project wiki to OKF v0.2 frontmatter, titled markdown links, normalized statuses, and regenerated descriptions, and updated the MCP wiki reader, tests, docs, and AGENTS.md; a later consistency sweep added date/resolution compatibility fields while retaining generated/status."
type: implementation
status: stable
resolution: resolved
session_id: ses_dcd8c7728ffeRABIV3wBIFiKa6
services: [wiki, mcp-server, AGENTS]
branch: ch-18-wiki-okf-validation
tickets: [CH-18]
tags: [wiki, okf, migration, frontmatter, links]
related: [2026-11-26-mnt-254-mcp-network-server.md]
---

# OKF v0.2 wiki validation

## TL;DR

Migrated every wiki document to OKF v0.2: `date` became `generated`, `description` was generated from each page, statuses were normalized to `draft`/`stable`/`deprecated`, and wikilink syntax became titled `/pages/<slug>.md` markdown links. The MCP wiki reader and its tests now read `generated.at`, and the conventions are documented in the wiki meta files and `AGENTS.md`.

## Create migration script

A throwaway migration script (kept outside the repo, not committed) held the canonical serializer, status map, wikilink converter and `opencode run` description helper, with `--apply`, `--describe` and `--check` modes. The migration is not wired into CI.

## Process meta files

`wiki/INDEX.md` (type `Index`, `okf_version: '0.2'`), `README.md` and `QUESTIONS.md` (type `Reference`) and `TEMPLATE.md` (type `Template`, example kept in a fenced `yaml` block) now carry OKF frontmatter.

## Run migration

All `wiki/pages/*.md` were rewritten: `date`/`updated` removed, `generated` and `description` added, statuses normalized, and every wikilink converted to a titled `[Title]` link pointing at `/pages/slug.md`.

## Update wiki tools

`mcp_server/tools/wiki.py` — `summarize_meta()` renders `generated.at` instead of the old `date`, and the `wiki_list_pages` description advertises `generated`.

## Update tests

`mcp_server/tests/test_wiki.py` — renamed the summary test and added cases for a `generated` mapping and a non-mapping value.

## Update documentation

`wiki/README.md`, `wiki/TEMPLATE.md` and `wiki/QUESTIONS.md` document the OKF fields, `draft|stable|deprecated` statuses and titled markdown links.

> **Note 2026-12-16 (Consistency Agent):** the OKF v0.2 migration removed `date` in favor of
> `generated`; a later consistency sweep restored `date` (mirroring the filename date) and added
> `resolution` to every concept page for consumer compatibility, while keeping `generated` and
> `status`. Legacy `generated.by: demetra` values were normalized to `process:demetra` following
> the actor convention.

## Update AGENTS.md

Added a `wiki/` Project Structure bullet and a `## Wiki (OKF v0.2)` section describing the bundle, frontmatter, statuses and link form.

## Verification

- one-off migration script `--check` → `OK: 42 files valid`
- `uv run pytest mcp_server/tests/` → 254 passed
- `ruff check`, `ruff format --check`, `ty check` → clean
- `make django-checks` → no migration drift, no system-check issues

## Follow-ups

- None.

## References

- Related: [MNT-254: Spin up MCP server in a local network](/pages/2026-11-26-mnt-254-mcp-network-server.md)
