# Emmanuel modeling application pilot

This local Windows application imports Emmanuel's intake, catalogues the existing exports, prepares application previews and controls a visible Chrome or Edge browser. Gmail comes after the form pilot. No live package is approved by installation or startup.

## Start

From PowerShell:

```powershell
cd C:\Users\19053\Pictures\headshot-portfolio\agency-research
.\Start-Applications.ps1
```

Open [the local dashboard](http://127.0.0.1:8787) if it does not open automatically. No model or API key is used. Keep the PowerShell process running. Ctrl+C stops the server; a later launch keeps the history. Restart an older server after updating the worker; [the operator guide](FIRST_BATCHES.md) includes the old-session restart and first-run steps. The launcher creates `.venv` and installs the pinned dependencies if needed. Chrome or Edge must be installed; otherwise use `.venv\Scripts\python.exe -m playwright install chromium`.

## Use the pilot

1. Open **Applicant profile → Edit applicant information** to update identity/contact, measurements and their confirmations, appearance, availability, links, biography/experience and consent preferences. Saving updates the private Markdown intake with a backup and checks the source hash to prevent stale overwrites. Changes invalidate the use of old packages for dispatch. Finish or stop browser work before editing. You may still edit the source file directly, then Refresh intake & photos; a competing edit is rejected rather than overwritten.
2. Use **Photo catalogue** to confirm actual views, lighting, editing and permission for each intended image. Intake filenames/declarations appear beside thumbnails. These declarations have deliberately not been treated as proof of matching lighting or framing. Save image facts before preparing packages.
3. Try **Basic form** on Start here. It creates a package with synthetic information and a generated local attachment. In **Review & run**, select it, approve the displayed package and run it. Watch the separate browser. The other examples demonstrate a changed form and an uncertain receipt.
4. Use **Agency directory** to see the entire modeling view of the latest research export. Form routes are listed first, email-only agencies below (sending coming soon), and manual/unresolved leads last. Agencies with both channels appear in the form section with their email details. Read the saved requirements and dates. The three browser adapters are Sutherland, M Models & Talent and CaptivateX; other directory records show that an adapter has not been added. **Inspect form** records native controls without personal entry; **Prepare package** shows profile and ranked-image suggestions for review.
5. Prepare a local package, inspect the full preview and resolve issues. Select its row and **Approve selected batch**. This approves the exact answers, files, instructions and destination. **Run selected approved batch** then fills and submits automatically. The agent must not perform these approval clicks on your behalf for live applications.
6. Use **History** and **Export progress** to review outcomes. Exported progress stays private and is separate from the research CSV snapshots.

## What is implemented

- Private intake import with original answers, prose, confirmed body measurements and separate garment sizes. Source hashes detect stale packages.
- Metadata and thumbnail catalogue for the 19 current exports. User-editable view, lighting, editing and approval tags; originals are read only.
- Detailed framing (including chest-up), subject-left/right angles, pose, expression, outfit, 0–5 stars and optional favourite rank. Rank 1 is the top pick. Search/filter/order controls help review the set. Saved preferences survive import and restart; unsaved edits stay in the current browser tab across polling and navigation. Save one image or all edited images and wait for the disk confirmation.
- All 19 current exports were visually classified. Analysis notes are stored against image hashes and displayed with each thumbnail. The classification covers visible framing/turn/pose/expression/clothing and crop cautions. Lighting origin, retouching, permission and personal ranking are not inferred. Three seated images use `near_full_body` because footwear is cut by the frame. Left/right denotes the subject's turn assuming an unmirrored image; mixed head/torso angles are noted. The private analysis manifest/report sits under `private/applications/photo-analysis/`.
- Applicant fields are editable through the UI using source-addressed fields in the same intake document. Profile edits survive polling, save atomically with rollback, maintain backups and detect concurrent source changes. UI saves do not change frozen past package answers and do not approve anything. The optional `--intake-file` argument supports isolated synthetic regression fixtures.
- Photo matching derives compatible application roles from the user's detailed tags and sorts matching approved images by personal rank, then stars. A favourite does not override a requested view, light or file limit. Ranking alone does not invalidate a previously frozen attachment; changing content facts or permission requires a new package review.
- Full modeling source directory from the research snapshot, with source evidence, verification status and requirement notes. Counters distinguish source requirement records, actually inspected forms, unique agencies drafted and confirmed live submissions; demos are excluded. This does not turn unresolved directory leads into current or approved agencies.
- Stable private links `/package/PACKAGE_ID` show frozen answers, instructions, consent choices and outcomes. New packages also preserve original attachment copies and hashes under `private/applications/packages/`; those copies are used for dispatch. Prior versions remain available when a new draft supersedes them.
- Loopback dashboard with local request tokens and Host/Origin checks; private state survives restarts.
- Three named native-form adapters with checked modeling-form scopes. Public inspection and the field editor handle text, numbers, date text, selects, radios, checkboxes and single-file image controls.
- Exact package approval hashes, image file hashes, metadata change detection, schema/policy checks, field verification before submission, duplicate agency-attempt checks and a private event log.
- Visible browser worker; one agency at a time; Pause, Resume, Stop and Take over. These wait for the current action to finish. The user can correct fields, but the final values must match the approved package before automatic submission.
- Receipt-aware dispatch. The worker watches the specific form POST during the click and stores a short private receipt, not the payload, raw response or headers. CaptivateX must acknowledge the modeling-form request. M Models must explicitly report success or a saved application; a notification failure is recorded separately from saving. Sutherland needs a completed successful POST with a compatible reply and a newly visible “Application sent!” panel. A click, a generic popup or HTTP 200 alone does not count. Confirmed attempts close their browser only after saving; uncertainty stops the batch without resending. A screenshot is best effort; its absence does not undo an explicit server acknowledgement.

## Boundaries and current gaps

Live delivery is not established by the synthetic tests. Check actual package history for attempts; a new live run requires exact package approval. The runtime checks are conservative: dynamic instruction text or field changes can return a package to review. The adapters are pilot candidates, not a universal filler for every site in the directory. Custom widgets, nested third-party forms, additional conditional steps, multiple-file slots and CAPTCHA may need a checked extension or manual work. The inspected Sutherland page includes reCAPTCHA.

The native fields are scoped to the modeling form: CaptivateX's booking and general-contact forms are excluded. No system-controlled or CAPTCHA-response fields are filled. Radio groups require explicit true/false choices; final browser validation checks the selected group. All optional text fields are explicitly cleared when omitted so unreviewed defaults are not sent.

Sutherland's JavaScript checks nonempty values even on fields without a native `required` attribute. Its parent-email rule conflicts with the under-18 label; missing it blocks approval and existing approvals at run-time, without suggesting a substitute address. Input and attachment checks run before and after the human verification pause. A recognized browser-side validation error with no observed POST returns the package to review with evidence; an ambiguous network result continues to block repeats. The worker does not solve CAPTCHA or edit approved answers in response to an error. Rehearse locally via **Agency directory → Sutherland → Practice verification locally**.

Some photo views still lack approval, actual-lighting and editing facts in Emmanuel's intake. The pilot does not classify studio photos as daylight based on appearance. Sutherland's two slots request daylight images; the owner can acknowledge the exact daylight mismatch in a prepared package with **Accept daylight photo risk**. Other validation gates remain. M Models' three-slot complete set is a conservative pilot requirement; its public page does not mark those uploads individually mandatory. Numeric suit size and a single shirt size remain unresolved if requested. The owner resized `DIE_7614.JPG`; the smaller export has been recatalogued and needs fresh photo approval. Existing exports can be used if they meet a route's constraints; if not, prepare and approve a derivative separately.

The pilot has no automatic reconciliation or resend button. A needs-review/stopped attempt may be followed by a freshly reviewed package when it is clear submission was never attempted. Submitted/uncertain attempts block another package for that agency; an operator must inspect receipts and document a deliberate resolution before any future retry feature is added. Do not edit history to force a resend.

## Private continuity

The save path uses a unique temporary file, flush/fsync and bounded retry for Windows replacement locks. A failed write restores the last persisted in-memory state, so a failed approval cannot become a phantom approval. Approval and its log entry are saved together. A state-folder lease prevents two server instances from sharing the same state even on different ports. Permanent write errors remain errors; the app does not truncate or silently overwrite the live state file.

`private/applications/state.json` holds imported facts, catalogue tags, inspections, frozen packages, approvals and events. `private/applications/thumbs/` holds previews, receipt PNGs sit beside state, and `private/applications/progress.csv` is the local progress export. Back up the entire private folder deliberately if transferring to another machine. The existing Git ignore excludes it.

Resume by reading this document and `private/applications/HANDOFF.md`, checking the actual dashboard/state and inspecting current agency instructions. Do not treat old approval as permission for a changed package. The research ledger and its generated handoff are unchanged.

## Verification

```powershell
.\.venv\Scripts\python.exe applications\verify_pilot.py
.\.venv\Scripts\python.exe applications\verify_refinements.py
.\.venv\Scripts\python.exe applications\verify_profile.py
.\.venv\Scripts\python.exe applications\verify_receipts.py
```

This creates an isolated temporary server on port 8788, opens visible local examples and uses synthetic data only. It checks request-token enforcement, approval before execution, text/select/checkbox/file entry, takeover/resume, a positive receipt, changed-field blocking, uncertain-receipt handling, duplicate prevention, stale approvals, modified attachments and interrupted-attempt recovery. It does not establish agency acceptance or live delivery. Port 8788 must be available.

The refinements regression uses a temporary state directory and port 8789. It reproduces Windows `WinError 5`, checks retry and rollback (including failed approval), rejects a second state owner, saves detailed photo edits/ranks through polling, reload, reimport and a real server restart, checks the full directory ordering/counts, and verifies package links and frozen-image stability. It never approves or dispatches a real application.

The profile regression uses port 8791 and a synthetic intake file. It verifies UI-to-source editing, normalized values, stale-edit rejection, source+state rollback on a failed save and classification that cannot alter personal rankings or permission. The real applicant intake is not modified by that test.

The receipt regression uses intercepted synthetic replies for all three adapters and an isolated loopback batch. It checks success without a visible toast, errors and misleading popups, a partial email failure, durable evidence and screenshot links, closing only a confirmed browser and halting before the next package on uncertainty.

## First live batches

Read [the first-batches guide](FIRST_BATCHES.md), also available from Start here in the dashboard. Rank and approve intended images, finish profile edits, inspect the chosen official form, prepare a fresh package, review the exact answers/files, explicitly approve only the intended rows, then Run. Start with one live application and inspect its receipt before expanding. The owner can accept Sutherland's daylight mismatch for an exact package; the face-close-up fit still needs visual review. Email sending remains deferred.
