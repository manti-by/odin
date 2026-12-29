---
title: odin Wiki — Index
generated: {by: 'process:demetra', at: '2026-12-29T00:00:00Z'}
description: The Odin Wiki Index is a stable, newest-first and topic-organized catalog consolidating the findings and outcomes of project investigations, implementations, and fixes across relays, boilers, the dashboard, sensors, CI, MCP and wiki tooling, and video.
type: Index
status: stable
tags: [wiki, index]
okf_version: '0.2'
---

# odin Wiki — Index

Session knowledge base for the odin project - one Markdown page per debugging
chase, investigation, code review, or set of changes. See [README.md](README.md) for conventions
and [TEMPLATE.md](TEMPLATE.md) for the page template. New pages are added and updated automatically
by the plugin.

## Pages

_Newest first._

- [Relays page live iteration: aligned window, filters, squares, servo colors, linked ordering](pages/2026-12-15-relays-page-live-iteration.md) — Iterated the /relays breakdown UI against the live backend, replaced RelayMode.FALLBACK with hysteresis dead-band state holding plus BASIC/UNKNOWN fallbacks, shortened the shared cycle window to 20 minutes, and made deploy run collectstatic via make static. (2026-12-15)
- [MNT-349: Relays swithes breakdown](pages/2026-12-14-mnt-349-relay-switches-breakdown.md) — Implemented a relay switch breakdown feature showing ON/OFF state history in 5-minute intervals over 24 hours, with backend aggregation from RelayLog, a new API endpoint, and frontend grid visualization grouped by relay type (PUMP/SERVO/VALVE), as part of MNT-349. (2026-12-14)
- [CH-22: Batch force update](pages/2026-12-10-ch-22-batch-force-update.md) — Added batch force-state actions (force_on, force_off, clear_force_state) to Django relay admin with transactional updates, audit logging, and Redis publishing while maintaining consistency with single-relay behavior. (2026-12-10)
- [OKF v0.2 wiki validation](pages/2026-12-01-okf-wiki-validation.md) — Migrated the project wiki to OKF v0.2 frontmatter, titled markdown links, normalized statuses, and regenerated descriptions, and updated the MCP wiki reader, tests, docs, and AGENTS.md; a later consistency sweep added date/resolution compatibility fields while retaining generated/status. (2026-12-01)
- [MNT-254: Spin up MCP server in a local network](pages/2026-11-26-mnt-254-mcp-network-server.md) — MNT-254 implemented bearer-authenticated Streamable HTTP network transport on port 7750 for the MCP server alongside systemd deployment, nginx TLS termination, OpenCode configuration, and database column filtering while preserving stdio debugging, with all 894 tests passing; later notes correct the registered OpenCode endpoint to https://odin.manti.by/mcp. (2026-11-26)
- [Boiler logging — hourly mode and setpoint snapshots](pages/2026-11-10-boiler-logging.md) — CH-9 added an hourly BoilerLog snapshot of the boiler mode and setpoints via a BoilerLog model, shared state reader, service, management command and RQ-backed scheduler job, later extended with live eBus setpoint fallback, a full JSON eBus status context, Django admin registration, and deletion of 44 historical NULL rows, with all 646 tests, 226 MCP tests and quality checks passing. (2026-11-10)
- [MNT-275: Video library backend in odin](pages/2026-10-31-mnt-275-video-backend.md) — The MNT-275 implementation delivered Odin's Django video library app and read API with incremental media scanning, cached OMDb metadata, yt-dlp Russian trailer downloads, and nginx X-Accel-Redirect streaming, passing all 636 tests along with Django, type, and pre-commit checks. (2026-10-31)
- [MNT-267: Override schedule admin component](pages/2026-10-27-mnt-267-override-schedule-admin-component.md) — MNT-267 added an editable override schedule component to the relay Django admin edit page via a new template, extended JavaScript, admin save logic, tests, and wiki documentation, with all tests passing despite minor pytest warnings. (2026-10-27)
- [RelayTargetStateService review — antifreeze fail-safe and rule order](pages/2026-10-26-relay-target-state-antifreeze-review.md) — This page documents a code review of a draft rewrite of RelayTargetStateService for the antifreeze fail-safe and rule ordering, detailing how the flawed implementation was corrected with a separate weather mode enum, a shared two-hour weather freshness check, restored manual controls across all relay types, and updated documentation and tests resulting in 539 passing odin tests, with later notes recording FALLBACK removal and the 20-minute cycle window. (2026-10-26)
- [MNT-255: Override by schedule](pages/2026-10-25-mnt-255-override-by-schedule.md) — This implementation page documents adding time-based relay override schedules with a new OVERRIDE mode, API validation, physical manual state handling, and antifreeze fail-safe precedence for pumps, servos, and valves, resulting in a merged feature verified by 210 relay tests and all 539 Odin tests passing on PostgreSQL, with later notes recording FALLBACK removal and the 20-minute cycle window. (2026-10-25)
- [MNT-253 — Midseason humidity & wind research](pages/2026-10-22-mnt-253-midseason-humidity-wind-research.md) — MNT-253 investigated how wind and humidity affect midseason relay control and indoor cooling, found that conduction dominates indoor heat loss, and resulted in a merged asymmetric Steadman apparent-temperature gate on the upper midseason edge while keeping the lower edge, missing-data fallback, and antifreeze protection on raw temperature. (2026-10-22)
- [MNT-250 spec review — schedule cycle rule](pages/2026-10-15-mnt-250-schedule-cycle-rule.md) — This page reviews and resolves the contradictory MNT-250 specification and documents implementing a schedule-branch cycle mode that turns pumps on and opens servos for 30 minutes every two hours, later shortened to a 20-minute window and updated for FALLBACK removal, complete with a migration, updated tests, and documentation verified by 666 passing tests. (2026-10-15)
- [MCP server review and project-agnostic refactor](pages/2026-10-11-mcp-server-review-agnostic-refactor.md) — This page documents the review and project-agnostic refactor of Odin's MCP server, fixing critical path, docstring search, caching, validation, security, and log-handling bugs alongside wiki and AGENTS.md updates, resulting in all eight PR #41 review threads being resolved with 621 tests and all quality checks passing; later consistency notes record the 20-minute cycle window and FALLBACK removal. (2026-10-11)
- [Midseason pump cadence — 30 minutes every 2 hours](pages/2026-10-11-midseason-pump-cadence-30min.md) — The midseason pump cadence in RelayTargetStateService was changed from one hour every three hours to thirty minutes every two hours during daytime while preserving the night guard and servo behavior, later shortened to 20 minutes on even hours (minute < 20) and complemented by FALLBACK removal, with relay tests and documentation updated. (2026-10-11)
- [Relay log consumer — review and fixes](pages/2026-09-29-relay-log-consumer-fixes.md) — A review of moving relay-log creation into the Redis consumer identified six issues, five of which were resolved through state validation, corrected user attribution and system-user fallback, dead-code and docstring cleanup, and test updates while preserving the intended asynchronous admin logging behavior, resulting in 391 passing tests with Ruff and ty checks clean; later notes record the 20-minute cycle window. (2026-09-29)
- [MNT-226: Relay state log](pages/2026-09-28-mnt-226-relay-state-log.md) — MNT-226 implemented a RelayLog model and RelayLogService to record relay state, mode, force-state, and context changes across the API, admin, and Redis consumer, completing the feature with a migration, passing tests, and documentation while later reviews noted potential drift between logged stored modes and live-computed API modes. (2026-09-28)
- [Boiler tile shows no temperatures — API returns override, not live status](pages/2026-09-27-boiler-live-status-api.md) — The boiler dashboard tile showed missing temperatures because the boiler status API only exposed override setpoints, so the API and frontend tile were updated to return and display live ebusd temperatures, setpoints, and modulation, with all tests and checks passing. (2026-09-27)
- [Sensor relation FKs and denormalized readings](pages/2026-09-24-sensor-fks-and-denormalized-readings.md) — The sensor refactor replaced free-form sensor, relay, and linked-sensor string identifiers with nullable foreign keys, denormalized calibrated temperature and humidity readings onto the Sensor model during ingestion while preserving the API contract, and completed across migrations 0016 through 0022 with 367 passing tests, leaving pre-existing rows to populate their cached readings on the next ingest. (2026-09-24)
- [Silk profiler unreachable — SPA catch-all shadows /silk/](pages/2026-09-24-silk-route-spa-catchall-shadow.md) — This page diagnoses why the local Django admin and Silk profiler were unreachable due to a stopped dev server and an SPA catch-all route shadowing /silk/, and records that starting the server and excluding silk from the catch-all lookahead restored both admin login and the Silk profiler pages. (2026-09-24)
- [MNT-218: Split dashboard API](pages/2026-09-23-mnt-218-split-dashboard-api.md) — MNT-218 split the monolithic core dashboard API into smaller Django-model-grouped endpoints and updated the React frontend to use dedicated per-tile API clients and polling hooks, resolving the issue with a more modular architecture and no follow-ups. (2026-09-23)
- [Relay mode computed on read](pages/2026-09-23-relay-mode-compute-on-read.md) — Stale persisted Relay mode values that caused servos sharing a pump to show inconsistent dashboard modes were resolved by adding a non-persisting target-state helper on the Relay model and computing mode and target state on read in both the CRUD and dashboard serializers, aligning live API responses with all 327 tests and checks passing while leaving database column drift and pump-state lag as follow-ups. (2026-09-23)
- [MNT-217: Relay schedule component](pages/2026-09-22-mnt-217-relay-schedule-component.md) — MNT-217 added a React modal for managing relay schedules and updated the relay API with schedule-aware context serialization and period overlap validation, resulting in a complete, tested schedule management feature with no remaining follow-ups. (2026-09-22)
- [ESP8266 relay indicators: SVG icons + mode tooltip](pages/2026-09-21-esp8266-indicator-icons.md) — Redesigned the ESP8266 dashboard tile relay indicators to use SVG icons for ON/OFF states, grey and red dots for IGNORED/UNKNOWN modes, and a tooltip in place of the one-letter mode block, with all frontend checks and dashboard tests passing and later commits removing the IGNORED state and flipping the ON/OFF icon mapping. (2026-09-21)
- [MNT-215: Midseason mode](pages/2026-09-19-mnt-215-midseason-mode.md) — This page documents the MNT-215 implementation of midseason relay mode, configuring pumps to cycle during daytime hours while keeping servos unconditionally open, removing the ignored relay state, and switching test settings to MD5 password hashing, resulting in all 58 relay tests passing and full suite runtime dropping from 82 seconds to 4 seconds. (2026-09-19)
- [MNT-207: Wire boiler mode controller into scheduler tick / cron](pages/2026-09-18-mnt-207-wire-boiler-mode-controller-into-scheduler-tick-cron.md) — MNT-207 implemented BoilerModeController with a testable wrapper and wired it into APScheduler as a DST-safe five-minute interval job, though the scheduled job was later commented out pending MNT-216 while leaving the controller service intact. (2026-09-18)
- [MNT-208: Boiler dashboard](pages/2026-09-18-mnt-208-boiler-dashboard.md) — MNT-208 implemented a boiler dashboard tile backed by a new GET /api/v1/boiler/status/ endpoint to display boiler mode, override state, target temperature, and the weekly boil schedule, and stabilized it with review fixes for boil-window timing and polling error alerts. (2026-09-18)
- [Relay state/mode refactor — review, test sync, and fixes](pages/2026-09-18-relay-state-mode-refactor.md) — This page documents the review, test synchronization, and API bug fixes for a refactor moving relay state and mode from JSON context into dedicated database columns, resulting in all 259 backend tests passing with clean lint and type checks while noting non-blocking follow-ups and later superseding changes. (2026-09-18)
- [MNT-206: Boiler mode controller](pages/2026-09-17-mnt-206-boiler-mode-controller.md) — MNT-206 refactored the monolithic boiler service into a modular package and implemented BoilerModeService to determine target boiler modes from aggregated pump states and outside temperature, resolving the ticket while deferring mode application and test updates to later follow-ups. (2026-09-17)
- [Add self-referential related_relay field to Relay](pages/2026-09-11-add-related-relay-field.md) — A nullable self-referential related_relay foreign key, database migration, and Django admin field were added to the Relay model to link servos to their controlling pumps without regressions, with follow-up pump-state logic and pre-existing test WIP later resolved while optional API exposure remains unimplemented. (2026-09-11)
- [ebusd lost its device config (boiler reads all failed) + refresh timer disabled](pages/2026-09-11-ebusd-config-load-boiler-refresh.md) — Diagnosing why boiler status reads failed while writes still worked revealed an outbound HTTPS failure in ebusd that prevented Vaillant device configs from loading alongside a disabled systemd refresh timer, and restarting ebusd with startup scanning pinned to address 08 plus enabling boiler-refresh.timer restored all 230 device messages, live boiler readings, and 60-second override refreshes. (2026-09-11)
- [Relay state sync — admin refresh and Redis consumer](pages/2026-09-11-relay-state-redis-consumer.md) — This page documents adding immediate relay state synchronization in ODIN by refreshing state on Django admin loads and extending the existing Redis consumer to handle RELAY_STATE_UPDATE messages without introducing a new systemd service, passing all lint checks and 49 tests. (2026-09-11)
- [Fix React SPA dev-mode issues: docs, proxy, base path, StrictMode Loading bug](pages/2026-08-24-react-spa-dev-mode-debug.md) — A debugging session updated project documentation for the React SPA migration and resolved two local development bugs where Vite redirected the root path to /static/ and React 18 StrictMode left dashboard tiles stuck loading, fixing both by scoping the Vite static base path to production, restoring the local Django proxy, and removing a broken mount-tracking ref in favor of fetch staleness checks so all tiles render live data in development. (2026-08-24)
- [Proterm Lynx 25 eBus Protocol Investigation](pages/2026-08-11-proterm-lynx-25-ebus-protocol.md) — This page investigates the eBus protocol for the Proterm Lynx 25 boiler via ebusd and an ICAR adapter, concluding that initial write rejections were caused by malformed B510 SetMode frames rather than controller pairing requirements and establishing full remote mode and setpoint control using properly framed active-write definitions, flock-synchronized state management, and a periodic refresh timer. (2026-08-11)
- [React frontend PR review — apply CodeRabbit + coding-guideline fixes](pages/2026-07-21-react-frontend-pr-review-fixes.md) — This page documents the review fixes applied to React frontend PR #14, including backend refactors, frontend bug fixes, test improvements, and CI integration, resulting in 236 passing backend tests and clean lint, type-check, and build results. (2026-07-21)
- [Mock Kafka and systemctl in dashboard tests for CI](pages/2026-07-17-mock-kafka-systemctl-in-tests.md) — The page documents mocking Kafka and systemctl in dashboard tests to remove CI dependencies, which made all 9 dashboard tests pass and reduced full-suite failures from 7 to 0, though Kafka mocking is now obsolete after Kafka’s removal while systemctl mocking remains relevant. (2026-07-17)
- [Fix type errors and verify CI flow](pages/2026-07-16-fix-type-errors-ci-flow.md) — The page documents fixing nine ty type errors across five files and two test stubs for non-debug mode, resulting in a clean type check and a fully passing 193-test CI run after configuring PostgreSQL, Redis, and sourcing the environment file. (2026-07-16)
- [Merge/Rebase PR Comment Handlers — Not Found](pages/2026-07-16-merge-rebase-pr-comment-handlers.md) — An exhaustive search found no existing GitHub PR merge/rebase comment handlers, webhook processing, or notification read-state tracking in odin, so any such integration must be built from scratch while current WebPush notifications remain fire-and-forget without read status; this page consolidates three same-day (2026-07-16) write-ups of that search. (2026-07-16)
- [Sensor Model QuerySet and Manager Investigation](pages/2026-07-16-sensor-model-queryset-manager.md) — This investigation documents the Sensor model, its queryset filters and manager proxies, and latest-log-per-sensor querying, finding no code changes or follow-ups were needed while noting that later work converted relations to foreign keys, denormalized readings, and replaced the original current() subquery with PostgreSQL DISTINCT ON. (2026-07-16)

## By topic

_Topic clusters maintained by the Consistency Agent; topics with the most pages first._

### Relay control (state, mode, schedules, midseason/weather gate, indicators, breakdown UI)

> Manual force/override `target_state` is applied verbatim for every relay type since 2026-11-09 —
> the servo inversion from MNT-255 was removed; see the notes in the MNT-255 and antifreeze-review pages below.

- [Add self-referential related_relay field to Relay](pages/2026-09-11-add-related-relay-field.md)
- [Relay state sync — admin refresh and Redis consumer](pages/2026-09-11-relay-state-redis-consumer.md)
- [Relay state/mode refactor — review, test sync, and fixes](pages/2026-09-18-relay-state-mode-refactor.md)
- [MNT-215: Midseason mode](pages/2026-09-19-mnt-215-midseason-mode.md)
- [ESP8266 relay indicators: SVG icons + mode tooltip](pages/2026-09-21-esp8266-indicator-icons.md)
- [MNT-217: Relay schedule component](pages/2026-09-22-mnt-217-relay-schedule-component.md)
- [Relay mode computed on read](pages/2026-09-23-relay-mode-compute-on-read.md)
- [MNT-226: Relay state log](pages/2026-09-28-mnt-226-relay-state-log.md)
- [Relay log consumer — review and fixes](pages/2026-09-29-relay-log-consumer-fixes.md)
- [Midseason pump cadence — 30 minutes every 2 hours](pages/2026-10-11-midseason-pump-cadence-30min.md)
- [MNT-250 spec review — schedule cycle rule](pages/2026-10-15-mnt-250-schedule-cycle-rule.md)
- [MNT-253 — Midseason humidity & wind research](pages/2026-10-22-mnt-253-midseason-humidity-wind-research.md)
- [MNT-255: Override by schedule](pages/2026-10-25-mnt-255-override-by-schedule.md) — also covers MNT-259
- [RelayTargetStateService review — antifreeze fail-safe and rule order](pages/2026-10-26-relay-target-state-antifreeze-review.md)
- [MNT-267: Override schedule admin component](pages/2026-10-27-mnt-267-override-schedule-admin-component.md)
- [CH-22: Batch force update](pages/2026-12-10-ch-22-batch-force-update.md)
- [MNT-349: Relays swithes breakdown](pages/2026-12-14-mnt-349-relay-switches-breakdown.md) — also in Dashboard API & frontend SPA
- [Relays page live iteration: aligned window, filters, squares, servo colors, linked ordering](pages/2026-12-15-relays-page-live-iteration.md) — also in Dashboard API & frontend SPA

### Boiler / eBus control

- [Proterm Lynx 25 eBus Protocol Investigation](pages/2026-08-11-proterm-lynx-25-ebus-protocol.md)
- [ebusd lost its device config (boiler reads all failed) + refresh timer disabled](pages/2026-09-11-ebusd-config-load-boiler-refresh.md)
- [MNT-206: Boiler mode controller](pages/2026-09-17-mnt-206-boiler-mode-controller.md)
- [MNT-207: Wire boiler mode controller into scheduler tick / cron](pages/2026-09-18-mnt-207-wire-boiler-mode-controller-into-scheduler-tick-cron.md)
- [MNT-208: Boiler dashboard](pages/2026-09-18-mnt-208-boiler-dashboard.md)
- [Boiler tile shows no temperatures — API returns override, not live status](pages/2026-09-27-boiler-live-status-api.md)
- [Boiler logging — hourly mode and setpoint snapshots](pages/2026-11-10-boiler-logging.md)

### Dashboard API & frontend SPA

- [React frontend PR review — apply CodeRabbit + coding-guideline fixes](pages/2026-07-21-react-frontend-pr-review-fixes.md)
- [Fix React SPA dev-mode issues: docs, proxy, base path, StrictMode Loading bug](pages/2026-08-24-react-spa-dev-mode-debug.md)
- [MNT-218: Split dashboard API](pages/2026-09-23-mnt-218-split-dashboard-api.md)
- [Silk profiler unreachable — SPA catch-all shadows /silk/](pages/2026-09-24-silk-route-spa-catchall-shadow.md)
- [MNT-349: Relays swithes breakdown](pages/2026-12-14-mnt-349-relay-switches-breakdown.md) — also in Relay control
- [Relays page live iteration: aligned window, filters, squares, servo colors, linked ordering](pages/2026-12-15-relays-page-live-iteration.md) — also in Relay control

### MCP server & wiki tooling

- [MCP server review and project-agnostic refactor](pages/2026-10-11-mcp-server-review-agnostic-refactor.md)
- [MNT-254: Spin up MCP server in a local network](pages/2026-11-26-mnt-254-mcp-network-server.md)
- [OKF v0.2 wiki validation](pages/2026-12-01-okf-wiki-validation.md)

### Sensor data model

- [Sensor Model QuerySet and Manager Investigation](pages/2026-07-16-sensor-model-queryset-manager.md)
- [Sensor relation FKs and denormalized readings](pages/2026-09-24-sensor-fks-and-denormalized-readings.md)

### Type checking, CI & test infrastructure

- [Fix type errors and verify CI flow](pages/2026-07-16-fix-type-errors-ci-flow.md)
- [Mock Kafka and systemctl in dashboard tests for CI](pages/2026-07-17-mock-kafka-systemctl-in-tests.md)

### GitHub integration & notifications

- [Merge/Rebase PR Comment Handlers — Not Found](pages/2026-07-16-merge-rebase-pr-comment-handlers.md) — consolidated from three same-day write-ups

### Video & media

- [MNT-275: Video library backend in odin](pages/2026-10-31-mnt-275-video-backend.md) — absorbed MNT-274 (scanner + OMDb + trailer fetcher)
