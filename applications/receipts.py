"""First-party submission receipts. Never log request bodies, headers or whole replies."""
import json
import re
from time import monotonic
from urllib.parse import urljoin

from playwright.sync_api import Error as BrowserError, TimeoutError as BrowserTimeout

from core import now


ENDPOINT = {
    'captivatex': '/wp-admin/admin-ajax.php?action=cxp_email',
    'm-models': 'process-form.php',  # Same relative URL as the form's AJAX handler.
    'sutherland': '/server/upload.php',
}
PARTIAL = 'Application saved; the site reports a notification email problem.'
NEGATIVE = re.compile(r'\b(error|fail(?:ed|ure)?|invalid|could not|unable|unsuccessful|not (?:sent|received|submitted)|try again)\b', re.I)
SUTHERLAND_CLIENT_REJECTION = re.compile(
    r'^(?:Oops you forgot the following fields\s*:|Upload Image [12] or invalid file format!|Please check the captcha\.)', re.I)


class FormValidationRejected(ValueError):
    """A known browser-side validator stopped the form before a POST was observed."""


def _text(value):
    return ' '.join(value.split())[:600] if isinstance(value, str) else ''


def _visible(locator):
    # Read text + visibility together: a transient toast can vanish between two calls.
    return locator.evaluate_all("""els => els.filter(e => e.getClientRects().length &&
        getComputedStyle(e).visibility !== 'hidden').map(e => e.innerText.trim())
        .filter(Boolean).join(' ').slice(0,600)""")


def submit_once(page, button, agency, scope, url, evidence, timeout_ms=15000):
    """Return a positive acknowledgement or raise; retain observed facts in either case."""
    endpoint = urljoin(url, ENDPOINT.get(agency, '/example-receipt'))
    root = page.locator(scope)
    if agency == 'captivatex':
        status = root.locator('.form-status[role="status"]')
    elif agency == 'sutherland':
        status = root.locator('#applicationSent, #errorOutput')
    elif agency == 'm-models':
        status = page.locator('.swal2-popup .swal2-html-container')
    else:
        status = page.locator('#receipt')
    baseline = _text(_visible(status))
    evidence.update(attempted_at=now(), endpoint=endpoint, method='POST')
    requests = set()
    any_post = False
    completed = []

    def started(req):
        nonlocal any_post
        if req.method != 'POST' or req.frame != page.main_frame:
            return
        any_post = True
        if req.url != endpoint:
            return
        # CaptivateX sends three different forms to the same endpoint.
        if agency == 'captivatex':
            try:
                body = req.post_data_json
            except (TypeError, ValueError):
                return
            if not isinstance(body, dict) or body.get('subject') != 'New model application':
                return
        requests.add(req)

    def headers(res):
        if res.request in requests:
            evidence['http_status'] = res.status
            evidence['content_type'] = res.headers.get('content-type', '').partition(';')[0][:100]

    def finished(req):
        if req in requests:
            completed.append(req)

    page.on('request', started)
    page.on('response', headers)
    page.on('requestfinished', finished)
    raw = None
    try:
        # Header arrival is not body completion. A known synchronous Sutherland
        # validator can stop early, but never classify a request as locally rejected.
        button.click(timeout=timeout_ms)
        deadline = monotonic() + timeout_ms / 1000
        while not completed and monotonic() < deadline:
            if agency == 'sutherland' and not any_post:
                error = _text(_visible(root.locator('#errorOutput')))
                if error != baseline and SUTHERLAND_CLIENT_REJECTION.match(error) and not any_post:
                    evidence.update(page_message=error, observation='Known browser validation rejected the form; no POST observed.')
                    raise FormValidationRejected('Form validation: ' + error + ' Review and approve a corrected package before trying again.')
            page.wait_for_timeout(100)
        response = completed[0].response() if completed else None
        if response is None:
            evidence['observation'] = 'Timed out waiting for the application POST to finish.'
        else:
            evidence['http_status'] = response.status
            raw = response.body()
    except BrowserTimeout:
        evidence['observation'] = 'Timed out waiting for the application POST to finish.'
    except BrowserError:
        evidence['observation'] = 'Browser could not complete the application POST observation.'
    finally:
        page.remove_listener('request', started)
        page.remove_listener('response', headers)
        page.remove_listener('requestfinished', finished)

    payload = {}
    short_reply = ''
    if raw is not None:
        evidence['reply_format'] = 'empty' if not raw else 'non-JSON'
    if raw:
        try:
            obj = json.loads(raw)
            evidence['reply_format'] = 'JSON object' if isinstance(obj, dict) else 'JSON (not an object)'
            if isinstance(obj, dict):
                payload = obj
            elif isinstance(obj, (int, float, str)):
                short_reply = _text(str(obj))
        except (ValueError, UnicodeError):
            if evidence.get('content_type') == 'text/plain' and len(raw) <= 600 and b'<' not in raw:
                short_reply = _text(raw.decode('utf-8', 'replace'))
    data = payload.get('data')
    message = (_text(data.get('message') if isinstance(data, dict) else data)
               or _text(payload.get('message')) or _text(payload.get('error')) or short_reply)
    for key in ('success', 'status'):
        value = payload.get(key)
        if isinstance(value, (str, bool)):
            evidence['server_' + key] = _text(value) if isinstance(value, str) else value
    if message:
        evidence['server_message'] = message
    http_ok = raw is not None and 200 <= evidence.get('http_status', 0) < 300
    server_status = str(evidence.get('server_status', '')).casefold()
    partial = server_status == 'partial_success'
    receipt_id = _text(payload.get('id'))
    admin_mail = payload.get('email_status')
    server_positive = server_status == 'success' or payload.get('success') is True
    if agency == 'm-models' and server_positive and isinstance(admin_mail, dict) and admin_mail.get('admin') is False:
        partial = True
    # The M Models success callback can display a success dialog for *any* HTTP 200.
    # Never promote malformed JSON or a negative response based on that dialog alone.
    explicit = (
        (agency == 'captivatex' and payload.get('success') is True) or
        (agency == 'm-models' and (server_positive or partial))
    )
    deadline = monotonic() + min(timeout_ms, 4000) / 1000
    while True:
        try:
            current = _text(_visible(status))
        except BrowserError:
            fresh = ''
            evidence['observation'] = 'Page status was unavailable after the click.'
            break
        fresh = current if current != baseline and not current.startswith('Sending your enquiry') else ''
        if fresh or monotonic() >= deadline or (not http_ok and not requests):
            break
        try:
            page.wait_for_timeout(100)
        except BrowserError:
            break
    if fresh:
        evidence['page_message'] = fresh
    # A previously visible acknowledgement never corroborates this attempt.
    negative = (payload.get('success') is False or payload.get('error') or
                server_status in ('error', 'failed', 'failure') or NEGATIVE.search(fresh) or
                (not partial and NEGATIVE.search(message)))
    if http_ok and not negative:
        if explicit:
            evidence['basis'] = 'Application endpoint explicitly acknowledged the POST'
            return PARTIAL if partial else (message or fresh or 'Application endpoint confirmed success.')
        if agency == 'sutherland' and fresh.casefold() == 'application sent!':
            # Sutherland's page displays this panel from its AJAX success callback.
            # Don't corroborate a proxy/login page or an explicit backend error.
            if raw.strip().lower() in (b'', b'ok', b'success', b'application sent!') or server_positive:
                evidence['basis'] = 'Completed form POST and newly visible Sutherland acknowledgement'
                return fresh
        if agency.startswith('demo-') and receipt_id and fresh == 'Local receipt: ' + receipt_id:
            evidence['basis'] = 'Matching local receipt ID in response and on page'
            return fresh
    if not http_ok:
        reason = evidence.get('observation') or 'The application POST did not return a successful HTTP response.'
    elif negative:
        reason = 'The server or form reported a problem.'
    else:
        reason = 'The response and page did not meet this form’s receipt checks.'
    if message or fresh:
        reason += ' Reported message: ' + (message or fresh)
    code = evidence.get('http_status', 'not observed')
    raise ValueError(f'Unconfirmed (POST HTTP {code}): {reason}')
