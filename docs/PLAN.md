# Canadian agency research implementation plan

## Goal and decisions

Maintain a sourced directory of Canadian fashion/commercial modeling and film/TV representation, prioritizing Toronto and the GTA. Include agencies, their publicly listed staff, and independent talent managers. Keep the directory broad and applicant fit separate. The intended applicants are Josh, Eman, and future additions.

The first delivery is a reusable Codex workflow on this Windows computer, with spreadsheets, progress reports, saved state, and on-demand refreshes. Research does not depend on finished photos. Application automation is a later phase with batch review before any upload or dispatch. Existing photos remain unchanged.

## Working foundation delivered in this phase

| Component | Responsibility | Continuity artifact |
| --- | --- | --- |
| Project research skill | Route any Codex agent into the same scope and operating procedure | `.agents/skills/agency-research/SKILL.md` in the parent workspace |
| Local ledger | Store records, queued jobs, leases, imports, and history | `data/research.sqlite3` |
| Evidence batches | Preserve reviewed inputs and corrections independently of chat | `data/batches/*.json` |
| Command line helper | Validate/import, claim/finish work, export, back up, checkpoint | `scripts/research.py` |
| Review exports | Excel-friendly flat tables and a snapshot manifest | `exports/snapshots/` and `exports/LATEST.json` |
| Agent handoff | State what is complete, blocked, and next | `state/HANDOFF.md`, `state/checkpoint.json`, `state/checkpoints.jsonl` |
| Research reports | Explain findings and material limitations | `reports/` |

The helper is a local ledger, not an autonomous web crawler. Codex performs browsing using whatever authorized tools are available, then stores reviewed evidence. It does not need an extra API key or paid search service for this first batch.

## Research flow

1. **Discover.** Process every page of ACTRA Toronto's directory and TAMAC's Toronto member list. Log direct searches for fashion agencies, commercial modeling agencies, film/TV agents, and independent talent managers in Toronto, Durham, Halton, Peel, and York.
2. **Verify.** Open each organization's official website. Check identity, location/service area, relevant division, professional staff, contact purpose, submission route, asset requirements, and visible restrictions. A listing, copyright year, or working site is not a guarantee of current trading or legitimacy.
3. **Resolve.** Separate brands, offices, divisions, routes, and contacts. Merge only with supporting identity evidence; keep ambiguous matches queued. Preserve contradictions and old policies as review tasks.
4. **Persist.** Add short paraphrases and public URLs to a new batch. Validate the complete resulting record graph before a transaction commits. Re-importing an unchanged batch is a no-op; changed imported batches are rejected.
5. **Report.** Checkpoint and export after a useful batch, with a small amount of newly researched work. Report counts by verification/route status and the remaining tasks. Resume from the queue after context, usage, or computer interruptions.

## Data and interfaces

[The data contract](DATA_CONTRACT.md) defines stable IDs and the batch format. SQLite stores versioned JSON records for sources, organizations, offices, contacts, routes, applicants, shortlists, and performed searches; separate tables track jobs, imports, and events. This keeps schema changes small while preserving explicit relationships and deterministic exports.

The stable CLI provides `init`, `status`, `ingest`, `validate`, `claim`, `finish`, `release`, `requeue`, `export`, `checkpoint`, and `backup`. All data writing uses a short writer lock. Jobs use expiring ownership leases. Future workers should call this interface rather than edit the database or spreadsheets directly.

General or booking emails remain professional contacts, not application routes. Only official evidence can support an `open` route. An official URL may be accessible while a form is untested; store that distinction. Candidate eligibility is never inferred from appearance. Unknown applicant details produce `needs_profile` shortlist rows.

## Coverage and checkpoints

Toronto/GTA completion is measured against recorded sources and searches, not a promise of every agency. All discovered leads need a disposition, including unresolved and excluded cases. Every directory page and each area/category search gets a job, so skipped work remains visible.

After the initial sweep, complete two additional discovery passes. A pass that finds fewer than 5% new in-scope organizations relative to the total before that pass can count toward saturation. Do not compute saturation before the coverage sweep is complete or claim it with unresolved discovery tasks. If there are zero prior records, saturation is not assessable. These are configurable project defaults, not industry standards.

Checkpoint at most five newly reviewed records between durable saves, and always before stopping or a usage limit. A checkpoint publishes an immutable export snapshot and only then updates `LATEST.json`. Expired job leases can be reclaimed; partial research is stored before releasing tasks.

The initial batch is deliberately a starter batch. It does not complete the GTA matrix, all ACTRA/TAMAC entries, all staff lists, form runtime testing, or national coverage. The current handoff and report name the exact remaining work.

## Roadmap and acceptance

| Stage | Deliverable | Acceptance |
| --- | --- | --- |
| 1. Foundation | Skill, ledger, docs, queue, safe exports, checkpoints | Tests demonstrate atomic rejection, no duplicate re-imports, safe lease handoff, correct export counts, and recoverable checkpoints |
| 2. Initial Toronto batch | A useful set of official-site checks spanning models, actors, and management | Every recorded claim has evidence; unknown/blocked routes remain visible; no applications or contact occur |
| 3. Toronto coverage | All agreed source pages and area/category searches dispositioned | Queue coverage is reconciled and two discovery passes satisfy the stopping rule |
| 4. National expansion | Other Canadian markets, including French-language Quebec sources | Explicitly requested regions get their own source/search jobs, without rerunning completed Toronto work |
| 5. Applicant fit | User-approved profiles and materials, tailored shortlists | Each assessment has reasons and missing prerequisites; no fabricated applicant facts |
| 6. Application workflow | Local review packages, future email/form adapters, receipts | Selected rows are explicitly approved before transmission; changed packages return to review; uncertain sends never retry blindly |

Only stages 1 and an initial stage-2 batch are part of the current execution. Later stages are pathways, not completion claims.

## Longer-running and cost-aware operation

Keep small batch checkpoints as the shared contract between models. Ordinary extraction, deduplication, exports, and integrity checks belong in deterministic scripts. A stronger model is useful for ambiguous identities, contradictory requirements, and final quality review; routine discovery can use a user-selected less costly model when available.

[Agent pathways](AGENT_PATHWAYS.md) covers the upgrade sequence, spending controls, and an unattended-runner skeleton. Actual tools, allowance, authentication, and model access vary by agent session and must be checked at launch. No recurring task, new subscription, model override, or API spend is configured here.

## Failure handling and verification

- Website failure: retry at most twice after the first attempt, then use another public official route or queue a blocked task. Never substitute a stale directory contact as verified.
- Partial batch: validate before import; failed validation commits no records. Source corrections arrive in a new immutable batch.
- Interrupted process: committed data survives; pending work remains queued. Check the process ID before removing a stale writer lock. Reclaim only expired work leases.
- Locked export: keep the database, retry the local write briefly, and leave the prior complete pointer in place on failure.
- Future submissions: CAPTCHA, missing personal facts, consent choices, unexpected terms, and uncertain send outcomes go to human review. This research helper has no send capability.
- Tests use temporary databases and synthetic records; they never contact an agency or touch the original photos. CSV cells are escaped against spreadsheet formula execution.

## Deferred choices

Applicant intake, final asset selection, email provider, upload behavior, consent fields, receipt/reply handling, and follow-up rules will be finalized when the application phase is requested. Batch approval of the exact package is already agreed. International research remains deferred.
