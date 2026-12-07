# Operations and handoff

## Start or continue

Run commands from `agency-research/`. Python 3 with its standard library is enough for the ledger and CSV exports. The initial environment has Python and SQLite available. The optional Excel builder uses Codex's bundled artifact-tool runtime; CSV/checkpoint continuity does not depend on it.

1. Read `START_HERE.md`, this folder's `AGENTS.md`, and `state/HANDOFF.md`.
2. Run `python scripts/research.py status` and inspect `exports/LATEST.json`.
3. Claim one job: `python scripts/research.py claim --owner your-agent-name`.
4. Use the available web tool to perform its scope. Browse official pages. Record a new batch under `data/batches/` using `DATA_CONTRACT.md`.
5. Ingest and validate. Finish only fully completed scope. Use `--blocked` with an exact reason when the work cannot proceed.
6. Checkpoint, then release any unfinished leases owned by you.

```powershell
python scripts/research.py ingest data/batches/NEW-BATCH.json
python scripts/research.py validate
python scripts/research.py finish --id JOB-ID --owner your-agent-name --result "Completed scope; evidence batch ID"
python scripts/research.py checkpoint --summary "Changes and limitations" --next-action "Exact next task"
python scripts/research.py release --owner your-agent-name
```

Create and ingest a follow-up job if only part of a task was completed. A task can be reclaimed after its 45-minute lease expires. `finish` requires the same owner and an unexpired lease. Renew by letting an expired task be reclaimed; do not silently overwrite another worker's lease. Operate one browsing worker at a time for the initial local workflow.

## Stop before usage runs out

Save any reviewed evidence immediately, even if the full batch is unfinished. Ingest it under a new batch ID, validate, and checkpoint with what remains. Release your leases. If interrupted before saving new evidence, another agent will redo only that uncommitted work.

## Paste into another agent

```text
Continue the Canadian agency research in C:\Users\19053\Pictures\headshot-portfolio\agency-research.
Read START_HERE.md, AGENTS.md, state/HANDOFF.md, and docs/RESEARCH_POLICY.md. Run status.
Use the existing queue and stable IDs. Claim a small task, research public official sources,
save a new immutable JSON batch, ingest, validate, and checkpoint/export before stopping.
Current scope is Toronto/GTA fashion/commercial modeling and film/TV representation,
including public agency staff and independent talent managers. Research only: do not contact
agencies, create external drafts, enter applicant data, upload files, or submit forms.
Use the existing model/tools and no additional paid services. Report actual coverage and blockers.
```

This prompt works even when the project skill is not visible to a fresh agent. Do not require access to this chat, a particular model, or a provider-specific memory system.

## Recovery

- `data/research.sqlite3` is the working source of truth. `data/batches/` plus their import order reconstruct the factual ledger; generated job results also live in the database/CSV snapshots.
- `python scripts/research.py backup` makes a consistent local SQLite backup. Copy the whole research folder to another disk for protection from disk failure; the local backup alone is not off-device protection.
- A stale writer lock contains a PID and timestamp. Use `Get-Content state/.writer.lock`, then `Get-Process -Id PID`. Remove exactly that lock with `Remove-Item -LiteralPath state/.writer.lock` only after confirming its process is gone. A live writer must finish first.
- A failed import leaves the transaction unchanged. Correct the new batch, not an already imported one. Re-importing the exact same file is safe.
- `exports/LATEST.json` is the commit pointer. If an export fails, use the previous complete snapshot. Do not open an unreferenced partial directory as current output.
- Excel may lock an old CSV or workbook. New CSV exports use a new snapshot folder, avoiding overwriting the file you have open. Rebuild the optional workbook after closing it if Windows reports a lock.
- When a blocked task has a new public access path or the relevant state changes, explicitly retry it with `python scripts/research.py requeue --id JOB-ID --reason "New public browser path available"`, then claim it. Do not loop on an unchanged block. Completed work gets a new dated refresh job rather than being overwritten.
- Do not regenerate a database over existing data. Restore a backup into a separate temporary root, validate it, then choose a deliberate recovery path.

## Checks

```powershell
python -m unittest discover -s tests -v
python scripts/research.py validate
python scripts/research.py status
python scripts/verify_snapshot.py
```

Tests use temporary folders and synthetic evidence. The ledger performs no web requests and no external writes. A successful test is not a verification of agency claims or end-to-end form behavior. Use `verify_snapshot.py --workbook PATH` after a workbook build to check its exported tables, panes, error cells, and snapshot match. Expected counts come from the current manifest, not the initial batch.

## Optional Excel workbook

After checkpointing, ask Codex to locate its bundled Node executable and node_modules using `load_workspace_dependencies`. Run `scripts/build_review.ps1` with those exact paths as `-NodeExecutable` and `-NodeModules`, plus an `-OutputFile` under `outputs/`. The helper copies one builder into a temporary directory and creates a junction to the read-only bundled dependencies; it installs no packages. It builds, inspects, renders five review sheets, then exports the workbook. Review the generated PNGs before delivery. The workbook is a dated snapshot; CSV/checkpoint continuity remains available if the artifact runtime is unavailable to the next agent.
