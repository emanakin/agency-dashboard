# Emmanuel modeling applications

Emmanuel wants to apply to Toronto/GTA modeling agencies from his Windows computer and watch forms being filled in a visible browser. This is a fresh planning brief for that application phase; the research ledger remains its source of agency routes.

## In scope

- Emmanuel is the sole applicant. Applications cover modeling; the precise fashion/commercial preferences are recorded in his intake worksheet.
- Keep a private, reusable record of his approved answers, measurements, application preferences and approved photographs.
- Use the current master list to select modeling routes and recheck their official requirements before preparing applications.
- Show local application previews with the agency, destination, answers, selected images, file sizes and required consent choices. Preserve the user's existing requirement to review batches before transmission.
- Once the user approves an exact batch, fill and submit its applications automatically. Do not ask for a separate final click on each unchanged application. Pause for exceptions or changes to the approved package.
- Design a local Windows workflow with a visible browser so the user can watch progress and take over when needed.
- Add Gmail applications after the visible form pilot, using the same reviewed packages and history. This sequence was chosen by the user on December 6, 2026.

The supporting [private intake worksheet](../private/applicants/eman/MODELING_INTAKE.md) is planning input the user can fill in now. It is excluded by the project's existing private/ ignore rule. A clone of this repository will not contain the completed worksheet unless it is deliberately transferred separately.

## Proposed local design

A local review page would run on this computer and open one visible Chrome or Edge window controlled by a browser worker. The review page would show the queue, approved answers, image thumbnails, current action, pause/resume controls and outcome. This software has not been built.

The pilot would support a small set of checked agency forms, one browser and one application at a time. The local page would be available only on this computer. Pause/Stop would prevent the next action; an upload or request already sent cannot be recalled. Takeover would wait for the current action to finish before the user and worker exchange browser control.

```text
Private intake + approved photo catalogue + current agency instructions
                              |
                     Local application preview
                              |
                     User reviews exact batch
                              |
                Visible browser fills one agency form
                              |
                  Automatically submit approved package
                              |
                 Confirmation / uncertain outcome log
```

Playwright in headed mode is a proposed browser engine. Official documentation supports a visible window, slowed actions for observation, manual pauses and use of installed Chrome/Edge. Sources: [debugging](https://playwright.dev/python/docs/debug), [manual pause](https://playwright.dev/python/docs/api/class-page#page-pause), [browser channels](https://playwright.dev/python/docs/browsers).

Approval must happen before entering personal data or attaching files on the real site. Forms can transmit data while typing, moving between steps or attaching files; stopping at the final button alone does not establish a transmission boundary. Inspect conditional steps and terms with public information first; newly discovered required facts return the package to review.

**Automatic submission after batch approval is agreed.** The user chose this behavior on December 6, 2026. Approval covers the reviewed destination, answers, files and consent choices. Changed requirements or package contents require renewed review; CAPTCHA, login and uncertain outcomes use the exception path. This choice defines the future workflow and does not approve a specific live application batch.

Use reusable field mappings for known forms and a guided fallback for unfamiliar fields. The worker reads labels and validates values after entry. It uses the approved record for units, dates and sizes; missing answers become questions rather than guesses. CAPTCHA, login, unexpected consent and changed requirements require a pause for the user.

Photo selection would match approved image tags to actual requirements: framing, view, expression, clothing, lighting, editing and file constraints. It may resize/compress approved derivatives locally, preserving originals. A natural-looking studio image does not satisfy an explicit natural-daylight requirement. If no approved asset matches, record a gap and wait for a suitable image.

The local log would track each agency, applicant, package version, attempt and confirmation. Duplicate agency aliases and multiple routes must be reconciled before dispatch. If submission might have succeeded without a readable receipt, mark the outcome uncertain and require reconciliation before retrying. Receipt evidence shows what the site returned, not whether an agency reviewed or accepted the applicant.

## Proposed implementation sequence and checkpoints

Implementation starts after acceptance of this plan and a request to proceed. Intake and photo review can then proceed alongside development of the local example forms.

| Checkpoint | Deliverable | Evidence that it works |
| --- | --- | --- |
| 1. Applicant record | Turn Emmanuel's completed intake into a private structured profile, preserving original measurements, dates, units and missing facts. | Preview reproduces the approved facts; missing mandatory values block preparation, and measurements are not confused with garment labels. |
| 2. Photo catalogue | Thumbnail review of existing exports with view, lighting, expression, editing and file tags; approved derivatives and visible gaps. | Requested images can be traced to approved source files; a missing natural-light view produces a gap rather than an unsuitable substitute. |
| 3. Local pilot | Local dashboard, visible browser, example forms and one worker with Pause/Resume/Stop/Takeover. | Synthetic data exercises text, dropdowns, units, conditional steps, attachments and confirmation; the user can watch and interrupt. |
| 4. First real agency | Recheck one official modeling intake, prepare its field mapping and show a complete local package. | User approves its actual destination, answers, files and consent before external entry. The worker fills and submits visibly, then records confirmation or an uncertain outcome. |
| 5. Small batch | Support roughly three to five checked modeling form routes using the same worker and review process. | Each approved package is submitted automatically; changed forms pause; completed or uncertain attempts do not blindly repeat after a restart. |
| 6. Gmail phase | Add OAuth and email applications from the selected account after the form pilot succeeds. | Recipient, subject, message and attachments are reviewed per package; sending records a provider result and prevents duplicate dispatch. Detailed Gmail setup is planned at this phase. |

Progress and attempt records would be private local files/database records, with a handoff and review export for another agent to continue. Keep applicant answers, image contents and credentials out of public research exports. Preserve original photos and the existing research ledger; store application state separately from research facts.

## Inputs still needed and deferred work

- Emmanuel completes the [intake worksheet](../private/applicants/eman/MODELING_INTAKE.md), including measurements and permitted application uses. No additional profile facts are inferred from images.
- Visual review must establish which photographs are approved, their actual lighting/editing history and any missing digitals or video. These are application prerequisites; development of the local example pilot can begin before they are complete.
- A portfolio site is deferred until selected agencies require a portfolio link that existing approved assets cannot supply. The pilot does not depend on deploying a site.
- Gmail setup follows the form pilot by user choice. Its authentication and delivery details are settled when that phase begins.
- No further design questions are pending before whole-plan review. The dashboard, worker and checkpoint sequence above remain proposals until that review.

## Acceptance and implementation

The user accepted this plan and requested implementation on December 6, 2026: “Updated the intake sheet implement plan.” The [local application pilot](../applications/README.md) now provides the private profile import, photo catalogue, local dashboard, visible browser worker, package approval, three named native-form candidate adapters and persistent attempt history.

Local synthetic end-to-end verification has passed. Three official modeling forms have been inspected without applicant entry. Live package review, actual image approval and a real agency submission remain outstanding; implementation does not approve any live batch. Gmail remains the agreed next phase after the form pilot succeeds. See the application README and private application handoff for current operation and limitations.
