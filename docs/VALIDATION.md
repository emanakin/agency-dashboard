# Validation record

## Local software

Eight synthetic-data tests pass. They cover immutable/idempotent batch imports, source-observation preservation, invalid evidence references, atomic transaction rollback, refusal to call directory-only routes open, job ownership/lease expiry, spreadsheet formula escaping, manifest hashes, checkpoint handoff, and preservation of the previous export pointer when a new export fails.

The real initial dataset passes record graph validation and SQLite integrity checking. CSV snapshot row counts and SHA-256 manifests are produced by the helper. A consistent SQLite backup is included under `backups/`.

The optional workbook is built with the Codex bundled artifact-tool runtime, with table/value inspection, a formula-error scan, frozen headers, filters, and rendered sheet previews. Saved XLSX XML was also checked for five expected sheets, current table row counts, frozen headers/first columns, and absence of error cells. The output is a snapshot, not a live database connection. Excel desktop behavior was not separately tested.

## Skill validation

The bundled skill validator was attempted with both installed Python runtimes but could not load its PyYAML dependency. No package was installed to bypass that limitation. The simple frontmatter, skill name/description, references, restart instructions, and research-only boundary were checked directly. Operational scripts and state recovery were tested separately.

## Research boundaries

Official-page reading establishes the recorded observations only. Form submission/delivery, agency response, operational status, and applicant fit were not tested. Spot 6 and TAMAC were blocked in web extraction; Ambition, Campbell and the Talent House form retain specific review tasks. The initial report explains the actual coverage.
