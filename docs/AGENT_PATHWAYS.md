# Longer-running and cost-effective agent pathways

## Working now: Codex with durable local state

Launch the project research skill or paste the restart prompt from OPERATIONS.md. Keep each task small and checkpoint every five reviewed organizations or sooner. The database, jobs, immutable input batches, evidence, and CSV snapshots are shared by every replacement agent.

The local helper has no model dependency, networking code, paid service, or API key. It does not scrape on its own. A usage limit stops the active agent; saved files let a different available agent continue. Do not describe this as automatically switching accounts/models or evading usage limits.

## Stronger reasoning with less repeated work

Use a stronger model for a short planning/review pass: ambiguous company aliases, office/division merges, conflicting emails, or old submission restrictions. Use a user-selected economical model for bounded official-page extraction when it can meet the same evidence contract. Use Python for duplicate checks, stable IDs, validation, exports, and reports rather than asking a model to rewrite them.

Read `state/HANDOFF.md` and query pending jobs instead of replaying long chat history. Keep source observations small, cache reviewed summaries with dates, and reopen only changed, stale, or application-critical pages. Do not re-fetch official pages merely to make the next agent appear busy.

A stronger model's output is still a proposed evidence batch. It passes the same validation and review rules; a cheap model cannot silently promote unknown facts. Route unresolved cases to a review job rather than spending repeatedly on the same failed URL.

## Optional local CLI runner

The installed CLI's `codex exec --help` was inspected during setup. It supports noninteractive runs, `--json`, `--output-schema`, an output-last-message file, working directory selection, and explicit session resume. A reusable skill is documented by [OpenAI](https://learn.chatgpt.com/docs/build-skills); [noninteractive mode](https://developers.openai.com/codex/noninteractive) documents the programmatic path. Recheck installed flags before implementing a runner.

An unattended runner should be a separate opt-in enhancement. Its skeleton is:

```text
start -> acquire supervisor lock -> read budget and checkpoint
  -> claim at most 5 jobs -> launch one worker with bounded prompt and allowed tools
  -> validate returned evidence batch -> ingest transaction -> checkpoint/export
  -> append duration/model/usage observations -> stop on budget, error, or no work
```

The runner must capture CLI exit status and JSON events, enforce a wall-time limit, stop on quota/authentication failures, and avoid an infinite retry loop. Reuse the ledger and expiring leases. A model cannot run continually while the computer sleeps. Do not disable platform sandboxing or approval mechanisms to make the runner work.

Before implementing it, test a one-job dry run using synthetic records and then a read-only official-site task. CLI/web/browser capabilities may differ from the desktop app; a runnable CLI binary does not establish tool access. No runner, scheduled task, CLI worker, or model override has been launched in this delivery.

## Optional provider-neutral agent

If a separate API-driven agent is later requested, keep the local contract and add an adapter rather than rebuilding the data. The adapter accepts a job, uses an explicitly configured search/fetch/browser provider, and returns a version-1 JSON evidence batch. It gets no application dispatch tool.

Required controls: user-selected model; explicit model/search prices checked at that time; per-job, per-run, and daily spend caps; maximum pages/retries; token/latency accounting from actual responses; deterministic validation; separate extraction and complex-review queues; operator stop switch; and no new job claim after an exceeded budget.

Quality evaluation should include a small gold set of agencies with known official URLs and changed/closed submission examples. Compare missing routes, invented emails, wrong office matches, false-open statuses, and cost per reviewed organization. Pick the least expensive setup that meets those checks, not the lowest nominal token rate.

Store credentials in environment variables or a local secret store, never batches, exports, or committed files. No API integration or new spending is included in the current implementation.

## Later application agent

Keep a separate workflow and permission boundary. Build frozen local packages containing the applicant's approved answers/assets, destination, message, policy evidence, and required consent choices. Export batch review with stable package IDs and content hashes. Approval applies only to those exact packages, before any external transmission.

Dispatch needs explicit email/form adapters, duplicate history, receipts, and an uncertain-send state that blocks blind retry. Login, CAPTCHA, missing facts, consent declarations, changed requirements, and failed confirmation all need a deliberate operator path. These interfaces are a future design, not enabled code.
