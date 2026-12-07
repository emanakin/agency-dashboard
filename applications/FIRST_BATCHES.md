# Emmanuel: ranking photos and running the first batches

Use the local dashboard at http://127.0.0.1:8787. Nothing is dispatched by classification, ranking, profile edits or preparing a package. A real application needs your explicit approval of its exact package and your selection of Run.

## Start without an AI model

Open Windows PowerShell. No Cursor session, model, API key or Gmail login is needed. Run these two lines:

    cd C:\Users\19053\Pictures\headshot-portfolio\agency-research
    .\Start-Applications.ps1

Keep that terminal open. Open http://127.0.0.1:8787 in your browser if it does not open itself. If Windows blocks the PowerShell script and the project environment already exists, run `.\.venv\Scripts\python.exe applications\app.py` from the same directory.

After a code update, a dashboard that is already running still uses the old worker. Before restarting, read or save any message still visible in an uncertain agency window; do not click Submit again. Once the worker is no longer queued, running or paused, press Ctrl+C in the dashboard's original PowerShell window, then launch it again and reload the dashboard tab. If the old session started it without a visible terminal, run `Get-NetTCPConnection -LocalPort 8787 -State Listen | Select-Object OwningProcess`. In Task Manager → Details, match that PID and verify its command line runs this project's `applications\app.py` before ending that process. Do not end every Python or Chrome process. A second port does not give a second server access to the same state.

For a no-send rehearsal, use Start here → Basic form, then the approval and Run buttons under Review & run. If that local example already has a submitted receipt in History, the duplicate guard also applies to the demo; use its package link to see the receipt, or run `.\.venv\Scripts\python.exe applications\verify_receipts.py` for a fresh isolated rehearsal.

To practice the Sutherland verification handoff, search for Sutherland in **Agency directory** and choose **Practice verification locally**. Approve and run the synthetic package. After the worker fills its test fields and both attachments, click **Complete practice verification** in the practice browser, then **Resume** on the dashboard. No agency receives the practice data.

## 1. Review the classified catalogue and rank your favourites

All 19 existing exports have been visually reviewed for framing, facing direction, pose, expression and outfit. The classifications describe what is visible; they do not establish actual daylight, makeup/retouching history, image permissions or applicant eligibility. Open each image's Visual analysis notes for crop and pose cautions.

Left/right means the direction Emmanuel turns in an unmirrored photo: own left normally appears toward image right and own right toward image left. Head/torso differences are noted. If the exports were mirrored, swap left and right.

Give favourites a rank (1 is your top pick); stars are optional. Keep several favourites for different uses: a neutral front portrait, a smiling front portrait, upper-body, full front, left/right side and personality/portfolio. A single favourite cannot fill every agency's slots. Click Save photo edits or Save all photo edits and wait for confirmation.

Mark Approved image only for images you permit the application packages to use. This is separate from approving an agency package. Confirm lighting and editing from your knowledge of the shoot. The analysis leaves those facts unknown when they cannot be established.

Useful anchors in this set:

- DIE_7589: neutral front chest-up portrait; DIE_7675: smiling front chest-up portrait. Both are broader than a strict face close-up as exported.
- DIE_7764: the straight-on standing full-body view with shoes visible.
- DIE_7773 and DIE_7775: opposite standing side views with shoes visible.
- DIE_7810 / 7812 / 7816: seated commercial poses, with part of the footwear cut off. They are not tagged as strict full-body digitals.
- DIE_7666 / 7874: expressive smiling personality options. Ranking is yours.

## 2. Finish applicant information in the UI

Open Applicant profile → Edit applicant information. The editor covers identity/contact, both measurement columns, appearance, availability/goals, social links, biography/experience and consent preferences. Measurement date and confirmation metadata can also be edited. Save applicant information when finished.

Body measurements and garment labels remain separate; supply a single shirt size or numeric suit size only when you know it. Unknown values must stay unknown. Saving updates the same private intake document, keeps a backup and invalidates the use of older profile versions for dispatch. If the source changed elsewhere, the app rejects the stale edit instead of overwriting it. Stop/finish a browser task before editing the applicant.

## 3. Prepare a fresh small batch

Use Agency directory, search a supported agency, and choose Inspect form. This opens the official page visibly without entering applicant data. Wait for completion, then choose Prepare package. Other rows in the 92-record directory are research records; they need a browser adapter before automatic filling is available.

For each intended application:

1. Read the current instructions and route status. Confirm that submissions are open and the form is the modeling intake.
2. Check each suggested answer, units, date, photo slot and required consent. Review the actual files, not just their names.
3. The app suggests your highest-ranked approved image when a supported slot has explicit matching rules. For unspecified slots, choose a suitable image from the ranked list yourself.
4. Click Prepare local package preview. Under Review & run, inspect the answers and selected images. The permanent package link shows the frozen version and copies of its attachments.
5. Resolve every blocking issue. If profile facts or image classifications changed since an earlier draft, use Prepare updated version. Keep old versions for history; do not reuse old approval for changed material.

## 4. First run: one application, then a second small batch

Start with one supported form whose requirements you can satisfy, so you can watch the complete live flow before selecting more. This guide describes the three pilot routes; it is not an endorsement or a guarantee of representation.

- CaptivateX currently invites an introduction and portfolio/social link. Its pilot form uses your information and a portfolio link, without photo-upload slots. The current local preview uses https://www.emmanuelakinlosotu.com/portfolio. Check the live page and the exact link before approval. Official source: https://captivatexmodel.com/ (checked December 7, 2026).
- M Models & Talent currently asks for recent photos and says they need not be professional; the page has three upload slots. This pilot conservatively expects all three. After your first confirmed live receipt, it is a candidate for the next small batch if you approve the selected photos and current instructions. Official source: https://mmodels.ca/become-a-model (checked December 6, 2026).
- Sutherland explicitly requests fresh natural-daylight photos: a smiling face close-up and a full-length image. The current selected exports have not been confirmed as daylight, and the smiling portrait is wider than a tight face crop. You can choose **Accept daylight photo risk** on the exact prepared package to proceed despite the light mismatch. The agency may reject the photos. That choice does not waive photo permission, file size, missing answers, changed files or any other blocker. Official source: https://www.sutherlandmodels.com/apply/ (checked December 7, 2026).

Sutherland's form label says Parent Email is for applicants under 18, but its submission script rejects the field when blank for any age. The dashboard now flags that contradiction before approval, including on old packages. Do not copy the applicant's email into it just to pass validation. For an eligible package with truthful answers, the worker fills and checks fields first, then puts the human verification in view if Submit is disabled. Complete it yourself and use **Resume** on the dashboard; don't click the site's Submit button. Resume rechecks the approved answers and attachments before it can click.

For the selected package(s), check only the intended rows → Approve selected batch → read and accept the exact approval confirmation → Run selected approved batch. Approval is saved separately from Run. After Run, the worker submits the unchanged approved package automatically; it does not ask for another final click on each agency.

Watch the real browser and progress strip. Pause/Take over waits for the current action to finish. CAPTCHA, changed fields/terms, missing facts, altered values or unclear delivery stop or pause the flow. Never use the console or edit state files to bypass a block.

## 5. Check outcomes before the next batch

Open Review & run → View outcome evidence, or History → package ID → Outcome. For new attempts this shows the matching POST endpoint and HTTP status if observed, the server's status/message when available, any new on-page message, the reason it counted (or didn't) and a private screenshot when available. Export progress gives you a CSV with the status, result and a link back to each package. Screenshots and history stay in `private/applications/`.

- **submitted:** The site acknowledged the form; this does not mean an agent read it, accepted the applicant or received a notification email. The worker saves the result, closes only that application's browser, then opens the next selected approved package. If M Models explicitly reports a saved application but failed notification, the result says so; do not resend it.
- **uncertain:** The form might have been sent. Read the evidence and inspect the window if still open; check any confirmation you received separately. The batch halts, the window stays available, and no retry is queued. A click, a 200 response alone, an old success banner or a missing email is not proof of delivery or non-delivery.
- **needs_review / stopped:** Read the last action. If submission was never attempted, correct the issue and review a fresh package. Later packages that were never started keep their approval; select only the remaining intended rows for the next run. Resume is for a paused worker, not a way to retry an uncertain submission.

When Sutherland displays a recognized browser-side missing-field or verification error and the worker observes no POST, the result is **needs_review** with the form's message and available screenshot. Use **Prepare updated version**, then review and approve any corrections yourself. Once a request may have been sent, don't retry automatically or treat a failed receipt check as proof of non-delivery.

Older attempts only show evidence the earlier worker actually saved. Turning on better capture cannot recover a historical HTTP response. Submitted and uncertain attempts block another package for that agency. The sent counter includes confirmed live agency submissions, never local examples.

For a second batch, select only new supported agencies, prepare fresh packages with your latest profile/ranks and repeat exact batch review. Email routes remain coming soon; they cannot be sent from this form pilot. Adding additional form adapters is separate from merely loading the complete directory.
