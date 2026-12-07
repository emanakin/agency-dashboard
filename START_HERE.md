# Canadian agency research

For Emmanuel's modeling applications, use the [model-free first-batch guide](applications/FIRST_BATCHES.md) for PowerShell startup, exact package review and checking receipts. The [local application pilot](applications/README.md) has implementation and test details. Its private data and approval workflow are separate from this research ledger; live entry/uploads/dispatch still require exact batch review. Gmail follows the form pilot.

This is the restart point for any agent. The current job is **research only**, starting with Toronto/GTA fashion and commercial modeling agencies, film/TV acting agencies, publicly listed staff, and independent talent managers. The user wants a broad master directory plus separate applicant shortlists.

## Resume in one minute

Open PowerShell in this folder and run:

```powershell
python scripts/research.py status
Get-Content state/HANDOFF.md
```

Read [AGENTS.md](AGENTS.md), [the comprehensive plan](docs/PLAN.md), and [operations](docs/OPERATIONS.md). Claim one small job, browse its actual sources, save a new JSON batch, ingest it, validate, then checkpoint. The database and batch files are authoritative; chat history is optional.

```powershell
python scripts/research.py claim --owner next-agent
python scripts/research.py ingest data/batches/YOUR-NEW-BATCH.json
python scripts/research.py validate
python scripts/research.py finish --owner next-agent --id JOB-ID --result "Exact completed scope and remaining work"
python scripts/research.py checkpoint --summary "What changed" --next-action "What the next agent should do"
python scripts/research.py release --owner next-agent
```

Replace uppercase example values before running. An empty or partial search does not complete a whole directory page.

## Review outputs

`exports/LATEST.json` points to the latest fully written CSV snapshot. Open its `organizations.csv` for the master directory, `routes.csv` for application channels, `contacts.csv` for published staff/addresses, and `jobs.csv` for remaining work. Other CSVs preserve evidence, searches, offices, and shortlist foundations.

For a human-readable current synthesis of requirements, known photo guidance, and open census work, start with [the Toronto submission-requirements report](reports/2026-12-06-toronto-submission-requirements.md). The initial research report is retained as a dated snapshot of the first batch, not the current progress summary.

`state/checkpoint.json` and `state/HANDOFF.md` describe current progress. `reports/` holds human-readable batch reports. `outputs/` holds an optional formatted Excel review workbook generated from an export snapshot; its cover states the snapshot, so it cannot be confused with live data.

Josh and Eman have name-only database placeholders. Emmanuel's user-reported measurements and conversions are saved locally in [private/applicants/eman/measurements.md](private/applicants/eman/measurements.md); the ignored `private/` folder is not included in exports or Git transfers. His profile remains incomplete. No fit assessment is possible until the user supplies the remaining approved profile facts. Additional applicants can be added without changing the directory.

## Longer runs and lower cost

[Agent pathways](docs/AGENT_PATHWAYS.md) describes handoffs, checkpoint discipline, stronger-model review, cheaper routine processing, and a future unattended runner. Those are documented paths, not installed services or a scheduled task. No added paid service has been enabled.

Application uploads, external drafts, email dispatch, and form submission are deferred. The later workflow must present an exact batch for approval before transmitting candidate data.
