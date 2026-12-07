# Research data contract, version 1

`scripts/research.py` validates and ingests a JSON batch. Each batch has `schema_version: 1`, a unique `batch_id`, a `summary`, and zero or more arrays named below. Look at the saved initial batch for real examples. Sources must be public HTTP(S) URLs; search results are discovery evidence only.

| Array | Required fields in addition to `id` |
| --- | --- |
| sources | url, title, source_type, checked_at, summary |
| organizations | name, kind, website, country, city, categories, verification_status, activity_status, source_ids |
| offices | organization_id, city, country, source_ids |
| contacts | organization_id, name, role, email, purpose, source_ids |
| routes | organization_id, category, channel, status, url, email, requirements, source_ids |
| applicants | display_name, profile_status |
| shortlists | applicant_id, organization_id, status, reason |
| searches | query, scope, performed_at, result, source_ids |
| jobs | id, kind, scope, instruction; optional priority (lower runs first) |

Optional fields in records are preserved in the database and JSON snapshot. Named CSV columns are defined by `FIELDS` in the helper; adding an optional field does not automatically make it a CSV column. Applicant private data is deliberately absent from this starter dataset.

## IDs and corrections

Use readable stable lowercase IDs such as `sutherland`, `sutherland-apply-20261206`, and `sutherland-model-form`. Source IDs identify an observation; append a new date/observation rather than overwriting historical evidence. Keep organization/contact/route IDs stable across corrections. A new batch with the same record ID replaces that complete record, so copy all preserved fields first. The previous input batch and event history remain available for recovery.

Never edit a previously imported batch. Its SHA-256 is recorded; an unchanged re-import does nothing, and a changed re-import fails. Make a new correction batch with updated source references.

`source_ids` is an array referencing saved source observations. Organization, office, contact, and route records require evidence. A source may be `official`, `industry_directory`, or `search`. Summaries are short paraphrases with the observed facts and limitations, not copied pages.

## Status meanings

- Organization verification: `official_verified` means identity/category facts were checked on an official site; `directory_only` means not yet checked; `needs_review` means incomplete or contradictory. It is not an endorsement.
- Activity: use `official_site_present`, `unconfirmed`, or `reported_inactive`. Do not turn site presence into a guarantee of trading.
- Route: `open`, `closed`, `no_unsolicited`, `referral_only`, `unknown`. `open` means official published acceptance instructions were observed; no applicant fit or end-to-end form success is implied.
- Channel: `email`, `form`, `manual`, `unknown`. A form needs a URL; email needs a published email address. General contacts are not automatically routes.
- Contact purpose: prefer `general`, `booking`, `submissions`, `agency_staff`, or `unknown`. A staff role does not imply acceptance of applications.
- Applicant: `needs_profile` until the user approves the required facts. All linked shortlist rows must also be `needs_profile` while intake is incomplete.
- Job: `pending`, `in_progress`, `done`, `blocked`. `done` means its stated scope is finished, not merely attempted. Expired in-progress jobs can be reclaimed.

## Source observation example

```json
{
  "schema_version": 1,
  "batch_id": "YYYY-MM-DD-unique-correction",
  "summary": "Describe actual researched changes",
  "sources": [{
    "id": "example-contact-YYYYMMDD",
    "url": "https://example.org/contact",
    "title": "Example official contact page",
    "source_type": "official",
    "checked_at": "YYYY-MM-DDT12:00:00+00:00",
    "summary": "Short paraphrase of the observed contact and role."
  }]
}
```

The example is documentation only. Replace its placeholder date and URL with actual observations before import. The helper does not verify web facts; the browsing agent owns factual verification.

## Export contract

Every complete snapshot has one CSV per record type plus jobs, a JSON data snapshot, status JSON, and a manifest of CSV row counts and SHA-256 hashes. `exports/LATEST.json` is published last. UTF-8 BOM CSV files open in Excel; list fields are JSON strings. Literal cells beginning with spreadsheet formula characters are escaped in CSV; raw JSON retains the actual observation.

Spreadsheets are review outputs. Corrections return through a JSON batch; there is no spreadsheet-to-database synchronization or approval importer in this phase.
