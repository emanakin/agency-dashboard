"""Offline contract replays plus an actual three-package loopback batch. No agency traffic."""
import json
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

from app import AppServer, Handler
from browser_worker import Worker
from core import Store
from receipts import ENDPOINT, PARTIAL, FormValidationRejected, submit_once
from sutherland import PARENT_EMAIL_ISSUE, REQUIRED, answer_issues


def launch(pw):
    for channel in ('chrome', 'msedge', None):
        try:
            return pw.chromium.launch(channel=channel, headless=True)
        except Exception:
            if channel is None:
                raise


def replays():
    with sync_playwright() as pw:
        browser = launch(pw)
        context = browser.new_context(service_workers='block')
        url = 'http://127.0.0.1:18790/apply'

        def replay(agency, body, text, *, ok, code=200, before='', subject='New model application', blocked=False):
            page = context.new_page()
            page.route('**/*', lambda route: route.fulfill(status=code, content_type='application/json', body=body)
                       if route.request.method == 'POST' else route.fulfill(content_type='text/html', body='<form></form>'))
            page.goto(url)
            page.locator('form').evaluate("""(f, args) => {
                f.innerHTML = '<button>Submit</button><div class="swal2-popup"><p id="applicationSent" class="form-status swal2-html-container" role="status"></p></div><div id="errorOutput"></div>';
                const status = f.querySelector('p'); status.textContent = args.before;
                f.onsubmit = async e => { e.preventDefault();
                  if (args.blocked) {f.querySelector('#errorOutput').textContent=args.text; return;}
                  await (await fetch(args.endpoint, {
                    method: 'POST', headers: {'Content-Type':'application/json'},
                    body: JSON.stringify({subject:args.subject, fields:{test:'NOT-FOR-LOG'}})
                })).text(); status.textContent = args.text; };
            }""", {'endpoint': ENDPOINT[agency], 'text': text, 'before': before, 'subject': subject, 'blocked': blocked})
            evidence = {}
            try:
                result = submit_once(page, page.locator('button'), agency, 'form', url, evidence, timeout_ms=1000)
            except ValueError as exc:
                assert not ok and isinstance(exc, FormValidationRejected) == blocked, evidence
                result = ''
            else:
                assert ok, evidence
            finally:
                page.close()
            assert 'NOT-FOR-LOG' not in json.dumps(evidence)
            return result, evidence

        result, ev = replay('captivatex', '{"success":true,"data":{"message":"Application received."}}', '', ok=True)
        assert result == 'Application received.' and ev['http_status'] == 200 and 'page_message' not in ev
        _, ev = replay('captivatex', '{"success":false,"data":{"message":"Email could not be sent."}}',
                       'Email could not be sent.', ok=False)
        assert ev['server_success'] is False and ev['page_message'] == ev['server_message']
        _, ev = replay('captivatex', '{"success":true}', 'Thank you!', ok=False, subject='Booking enquiry')
        assert 'http_status' not in ev
        replay('captivatex', '{"success":true}', 'Could not send.', ok=False)
        replay('captivatex', '{"success":true}', 'Thank you!', ok=False, code=500)
        replay('m-models', 'not JSON', 'Your application has been submitted successfully.', ok=False)
        replay('m-models', '{"status":"error"}', 'Your application has been submitted successfully.', ok=False)
        replay('m-models', '{"status":"success"}', 'Your application has been submitted successfully.', ok=True)
        result, _ = replay('m-models', '{"status":"partial_success"}', 'Your application was saved.', ok=True)
        assert result == PARTIAL
        replay('sutherland', '', 'Application sent!', ok=True)
        replay('sutherland', '', 'Application sent!', before='Application sent!', ok=False)
        replay('sutherland', '{"success":false}', 'Application sent!', ok=False)
        replay('sutherland', '', 'Oops you forgot the following fields : parent email.', ok=False, blocked=True)
        replay('sutherland', '{"success":false}', 'Oops you forgot the following fields : parent email.', ok=False)
        browser.close()
        print('PASS: correlated POSTs, success without toast, rejection, wrong form, malformed, partial and stale receipts')


def batch():
    with tempfile.TemporaryDirectory() as temp, AppServer(('127.0.0.1', 0), Handler) as server:
        store = server.store = Store(Path(temp))
        server.host_header = f'127.0.0.1:{server.server_port}'
        server.base = 'http://' + server.host_header
        threading.Thread(target=server.serve_forever, daemon=True).start()
        opened, closed_after_commit = [], []

        class WatchedWorker(Worker):
            def launch(self, pw):
                browser = launch(pw)
                opened.append(browser)
                browser.on('disconnected', lambda _: closed_after_commit.append([
                    p['status'] for p in json.loads(store.path.read_text('utf-8'))['packages'].values()
                ]))
                return browser

            def gate(self, page=None, waiting_action=None):
                if waiting_action and page.url.endswith('/verification'):
                    assert page.locator('[name=attachment]').evaluate('(e) => e.files.length') == 1
                    assert page.locator('[name=attachment2]').evaluate('(e) => e.files.length') == 1
                    if len([e for e in store.data['events'] if e['message'].startswith('Waiting for operator')]) == 2:
                        page.locator('#verify-local').click()
                return super().gate(page, waiting_action)

        worker = server.worker = WatchedWorker(store, server.base)
        ids = [worker.demo(variant)['id'] for variant in ('verification', 'uncertain', 'conditional')]
        store.approve(ids, {pid: store.package_hash(store.data['packages'][pid]) for pid in ids})
        worker.enqueue('run', ids)
        try:
            for attempt in (1, 2):
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    waits = [e for e in store.data['events'] if e['message'].startswith('Waiting for operator')]
                    if len(waits) == attempt and worker.status['state'] == 'paused':
                        break
                    time.sleep(.1)
                assert worker.status['state'] == 'paused' and len(waits) == attempt, worker.status
                assert '7 field actions complete' in worker.status['action'], worker.status
                assert not store.data.get('demo_receipts')
                worker.control('resume')
            deadline = time.monotonic() + 70
            while worker.status['state'] not in ('needs_review', 'finished', 'error') and time.monotonic() < deadline:
                time.sleep(.1)
            packages = json.loads(store.path.read_text('utf-8'))['packages']
            assert [packages[pid]['status'] for pid in ids] == ['submitted', 'uncertain', 'approved'], worker.status
            assert len(opened) == 2 and closed_after_commit == [['submitted', 'approved', 'approved']]
            for pid in ids[:2]:
                assert packages[pid]['receipt']['http_status'] == 200 and packages[pid]['receipt']['screenshot']
                with urllib.request.urlopen(f'{server.base}/package/{pid}') as page:
                    assert f'/receipt/{pid}'.encode() in page.read()
                with urllib.request.urlopen(f'{server.base}/receipt/{pid}') as image:
                    assert image.read(8) == b'\x89PNG\r\n\x1a\n'
            print('PASS: filled both files before verification, early Resume waited again, human step allowed one send')
            print('PASS: saved receipt before close, advanced once, retained uncertain evidence/window, left next approval unused')
        finally:
            server.shutdown()


if __name__ == '__main__':
    answers = {'year': '2000', 'month': '2', 'day': '29', 'email': 'practice@example.invalid',
               'parentemail': '', 'gender': 'test', 'height': 'test'}
    schema = [{'index': i, 'name': name, 'label': name, 'options': [{'value': 'test'}]} for i, name in enumerate(sorted(REQUIRED))]
    package = {'schema': schema, 'steps': [{'index': field['index'], 'value': answers.get(field['name'], 'test')} for field in schema]}
    assert answer_issues(package) == [PARENT_EMAIL_ISSUE]
    for step, field in zip(package['steps'], schema):
        if field['name'] == 'parentemail':
            step['value'] = 'authorized@example.invalid'
    assert not answer_issues(package)
    print('PASS: legacy package preflight detects the parent-email mismatch before browser entry', flush=True)
    replays()
    batch()
