# Current handoff

Saved: 2026-12-06T20:30:34+00:00 (UTC). User timezone: America/Toronto.

Batch 059 updates the status and unknown routes for four Peel/York directory leads after linked-site attempts; batch 058 holds 8th Wonder and OQ rechecks. Completed the six-lead census slice, with agency status/routes unresolved. The regional discovery/search sweep and two saturation passes remain incomplete.

## Next action

Continue outstanding source-page, Toronto/Peel/York/Durham/Halton category search jobs; resolve other candidate records. Do not claim GTA completeness until all sources/search jobs are dispositioned and two successive regional saturation passes each add under 5% new in-scope organizations.

## Saved state

- Database: `data/research.sqlite3`
- Immutable input batches: `data/batches/`
- Latest complete export: `exports/snapshots/20261206T203034Z-63c8bb6b1a`
- Counts: {"sources": 348, "organizations": 157, "offices": 145, "contacts": 237, "routes": 168, "applicants": 2, "shortlists": 30, "searches": 68}
- Job states: {"blocked": 4, "done": 15, "in_progress": 2, "pending": 62}
- Application automation: disabled. No agency contact is authorized.

## Next queued tasks

- `verify-kontakt-enrique-current-agencies-20261206` — Verify current operations and applicant routes for Kontakt and Enrique Model Agency: Use new public access paths, agency-owned sources or official linked public profiles to determine whether Kontakt Model and Talent Management and Enrique Modeling Agency currently operate as GTA talent/model representation agencies. Resolve contradictory addresses, record only publicly stated staff/contact roles, and verify any application route and exact materials. Existing leads are third-party listings only. Do not contact or submit.
- `verify-marquee-model-management` — Marquee Model Management Toronto: Recheck the official domain and public official social links for current Toronto identity, model roster and applicant route. Until official evidence can be opened, retain needs_review/unconfirmed and do not use directory contact details as a route.
- `verify-movie-magic-principal-roster-intake-20261206` — Movie Magic Talent Agency Pickering principal-roster intake details: Review additional official public pages or official-linked public profiles for the actual Movie Magic Talent Agency principal-roster submission destination and requested materials. The official homepage says it is accepting talent but does not show an intake method. Do not contact, submit, or infer a route from general information.
- `verify-na-management-model-route` — NA Management Brampton model application destination: Using only public official materials, determine whether info@namanagement.co is for model representation submissions, agent/scout recruitment, or a consultation request. Do not contact the agency, book, or submit. Preserve unknown if official wording remains ambiguous.
- `verify-soho-reopen-2027-02-01` — Recheck SoHo Management actor submissions after February 1, 2027: After the published reopening date, check the current SoHo submit page for open/closed status, age/experience profile fields, exact materials and file/image requirements. Do not send, save a draft or enter applicant data. Replace the closed route only after public official page confirms the new flow.
- `verify-splash-mannhattan-current-representation-20261206` — Verify Splash Model Marketing and Mannhattan Models agency activity: Find new direct public access to splashmm.com or an agency-controlled profile to confirm whether Splash Model Marketing currently books or represents models. For Mannhattan Models and Talent Agency Inc., seek official registry or company-owned evidence of actual talent representation, roster, public staff and application route, and determine whether it is distinct from M Models & Talent. Do not contact or submit.
- `verify-stargo-freshness-20261206` — Stargo Model & Talent Agency Markham current intake and activity: Recheck current official roster/social links and whether the Be Discovered form and model@stargo.ca remain active intake channels. The official site's latest identifiable news is a December 2022 audition notice. Do not contact or submit; retain the current published requirements with a freshness caveat until evidence is more recent.
- `verify-velocci-submission-route` — Velocci Model & Talent Management Toronto current representation, site and applicant requirements: Find direct current public official web/social evidence for Velocci's Toronto model/talent representation, active roster and applicant channel. ACTRA and TAMAC list Mario Velocci and Rupa Aggarawal; TAMAC lists info@velocci.ca and phone but this is not marked as an application route. Do not contact or submit. Record exact current photo/profile requirements only if published; otherwise retain route unknown and needs_review.

## Blockers

- `retry-dwm-management-official-site`: Tried the HTTPS root and legacy HTTP about page with the public browser and web reader; official pages remained inaccessible (SSL/client block). Focused search found no verified agency-controlled social profile. Third-party directory evidence is insufficient to promote current identity/activity/routes; preserve needs_review and route unknown. Do not repeat without a new access path.
- `verify-primary-artist-current-submission-form-20261206`: Read the official /join link in a public browser; it displays 'Seems like this page does not exist.' No application fields or requirements exist at that URL. Kept the route unknown and did not use the general inbox. Reopen only if the agency publishes a working link.
- `verify-six-milne-directory-gap-agencies-20261206`: Official-domain checks were attempted for all six leads. JAM's official site is live but says website coming soon; the other five official URLs could not be retrieved via the web reader. No exact submission requirements could be verified. Directory evidence remains useful but insufficient to complete this official verification task; preserve all six leads and their unknown routes.
- `verify-spot6`: Official homepage, contact and application paths repeatedly failed in web extraction. Only indexed official-domain search text was available; use an available public browser route before requeueing.

Read `START_HERE.md`, `AGENTS.md`, and `docs/OPERATIONS.md` before continuing. Claim a small task, ingest evidence, finish only completed scope, then checkpoint again.
