"""Regression checks for Windows replacement, catalogue persistence and the full directory.

Uses an isolated state folder. No real package is approved or sent.
"""
import ctypes
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from core import Store, StateLease, asset_fingerprint


def replacement_check(root):
    store = Store(root)
    store.data['marker'] = 'original'
    store.save()
    if os.name == 'nt':
        from ctypes import wintypes
        api = ctypes.windll.kernel32
        api.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                   wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        api.CreateFileW.restype = wintypes.HANDLE
        api.CloseHandle.argtypes = [wintypes.HANDLE]
        def lock_file():
            h = api.CreateFileW(str(store.path), 0x80000000, 3, None, 3, 0x80, None)
            if h == wintypes.HANDLE(-1).value:
                raise ctypes.WinError()
            return h
        handle = lock_file()
        probe = Path(root) / 'probe.tmp'
        probe.write_bytes(store.path.read_bytes())
        try:
            os.replace(probe, store.path)
            raise AssertionError('Expected Windows replacement denial')
        except PermissionError as e:
            print('REPRODUCED: locked JSON replacement', getattr(e, 'winerror', None), flush=True)
        timer = threading.Timer(.20, lambda: api.CloseHandle(handle))
        timer.start()
        store.data['marker'] = 'retry saved'
        store.save()
        timer.join()
        assert json.loads(store.path.read_text())['marker'] == 'retry saved'
        handle = lock_file()
        try:
            store.data['marker'] = 'must roll back'
            try:
                store.save()
                raise AssertionError('A permanently blocked write appeared successful')
            except PermissionError:
                assert store.data['marker'] == 'retry saved'
                assert json.loads(store.path.read_text())['marker'] == 'retry saved'
        finally:
            api.CloseHandle(handle)
        print('PASS: Windows lock retry, failed-write rollback and readable state', flush=True)
    lease = StateLease(root)
    try:
        try:
            StateLease(root)
            raise AssertionError('Second server state lease acquired')
        except RuntimeError:
            pass
    finally:
        lease.close()
    print('PASS: second state-directory owner rejected', flush=True)
    from unittest.mock import patch
    from browser_worker import Worker
    class LocalWorker(Worker):
        def __init__(self, store):
            self.store, self.base = store, 'http://127.0.0.1:8789'
    p = LocalWorker(store).demo('basic')
    with patch('core.os.replace', side_effect=PermissionError('locked for approval test')), patch('core.time.sleep'):
        try:
            store.approve([p['id']], {p['id']: store.package_hash(p)})
            raise AssertionError('Failed approval write appeared successful')
        except PermissionError:
            assert store.data['packages'][p['id']]['status'] == 'prepared'
            assert 'approved_hash' not in store.data['packages'][p['id']]
            disk = json.loads(store.path.read_text())
            assert disk['packages'][p['id']]['status'] == 'prepared'
    print('PASS: failed approval leaves neither memory nor disk approved', flush=True)


def main():
    from playwright.sync_api import sync_playwright
    with tempfile.TemporaryDirectory(prefix='model-refinements-') as temp:
        replacement_check(Path(temp) / 'replacement')
        state_dir = Path(temp) / 'app'
        process = subprocess.Popen([sys.executable, str(Path(__file__).with_name('app.py')),
                                    '--port', '8789', '--no-open', '--state-dir', str(state_dir)],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        base = 'http://127.0.0.1:8789'
        try:
            for _ in range(150):
                if process.poll() is not None:
                    raise RuntimeError(process.stderr.read().decode())
                try:
                    html = urllib.request.urlopen(base).read().decode()
                    break
                except urllib.error.URLError:
                    time.sleep(.2)
            else:
                raise RuntimeError('Test server did not start')
            token = re.search(r"window.APP_TOKEN='([^']+)'", html)[1]
            def get(): return json.loads(urllib.request.urlopen(base + '/api/state').read())
            def post(path, data):
                req = urllib.request.Request(base + '/api/' + path, json.dumps(data).encode(),
                    headers={'Content-Type':'application/json', 'X-App-Token':token})
                return json.loads(urllib.request.urlopen(req).read())
            errors = []
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel='chrome', headless=False)
                page = browser.new_page(viewport={'width':1440,'height':1000})
                page.on('pageerror', lambda e: errors.append(str(e)))
                page.goto(base, wait_until='networkidle')
                page.get_by_role('button',name='Photo catalogue',exact=True).click()
                card = page.locator('[data-asset]').first
                aid = card.get_attribute('data-asset')
                card.locator('[name=framing]').select_option('chest_up')
                card.locator('[name=angle]').select_option('profile_left')
                card.locator('[name=rating]').select_option('5')
                card.locator('[name=favorite_rank]').fill('1')
                card.locator('[name=notes]').fill('Private regression note')
                page.wait_for_timeout(3200)
                assert card.locator('[name=notes]').input_value() == 'Private regression note'
                assert card.locator('[name=angle]').input_value() == 'profile_left'
                with page.expect_response(lambda r: r.url.endswith('/api/asset')) as saved:
                    card.get_by_role('button',name='Save photo edits').click()
                assert saved.value.status == 200
                page.reload(wait_until='networkidle')
                card = page.locator(f'[data-asset="{aid}"]')
                assert card.locator('[name=framing]').input_value() == 'chest_up'
                assert card.locator('[name=angle]').input_value() == 'profile_left'
                assert card.locator('[name=favorite_rank]').input_value() == '1'
                with page.expect_response(lambda r: r.url.endswith('/api/import')):
                    page.get_by_role('button',name='Refresh intake & photos',exact=True).click()
                page.wait_for_timeout(500)
                disk = json.loads((state_dir / 'state.json').read_text())
                a = disk['assets'][aid]
                assert (a['framing'],a['angle'],a['rating'],a['favorite_rank']) == ('chest_up','profile_left',5,1)
                fingerprint = asset_fingerprint(a)
                a['rating'], a['favorite_rank'] = 1, 55
                assert fingerprint == asset_fingerprint(a), 'Ranking alone changed a frozen attachment fingerprint'
                print('PASS: edits survive polling, save, page reload and full reimport; rank persists', flush=True)
                page.get_by_role('button',name='Agency directory',exact=True).click()
                page.wait_for_selector('.agency-card')
                s = get()
                assert page.locator('.agency-card').count() == s['directory']['counts']['total']
                headings = page.locator('.agency-group > h3').all_text_contents()
                assert headings[0].startswith('Form submissions') and headings[1].startswith('Email submissions')
                assert len(s['directory']['organizations']) > 3
                print('PASS: complete source directory, forms before email and honest stage counts', flush=True)
                p = post('demo', {'variant':'conditional'})
                frozen = p['asset_snapshot']['synthetic-example']
                image_url = base + '/package-image/' + p['id'] + '/synthetic-example'
                before = urllib.request.urlopen(image_url).read()
                Path(s['assets'].get('synthetic-example',{}).get('path',state_dir/'synthetic-example.png')).write_bytes(b'changed source')
                assert urllib.request.urlopen(image_url).read() == before
                assert hashlib.sha256(before).hexdigest() == frozen['sha256']
                assert p['id'].encode() in urllib.request.urlopen(base + '/package/' + p['id']).read()
                try:
                    post('run',{'ids':[p['id']]})
                    raise AssertionError('Unapproved run accepted')
                except urllib.error.HTTPError as e:
                    assert e.code == 400
                assert all(x['status'] != 'submitted' for x in get()['packages'].values())
                assert not errors, errors
                print('PASS: package permalink, frozen attachment and explicit dispatch gate; no JavaScript errors', flush=True)
                browser.close()
            process.terminate()
            process.communicate(timeout=15)
            process = subprocess.Popen([sys.executable, str(Path(__file__).with_name('app.py')),
                                        '--port', '8789', '--no-open', '--state-dir', str(state_dir)],
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            for _ in range(150):
                if process.poll() is not None:
                    raise RuntimeError(process.stderr.read().decode())
                try:
                    restarted = get()
                    break
                except urllib.error.URLError:
                    time.sleep(.2)
            else:
                raise AssertionError('Restart failed')
            a = restarted['assets'][aid]
            assert (a['framing'], a['angle'], a['rating'], a['favorite_rank']) == ('chest_up', 'profile_left', 5, 1)
            print('PASS: catalogue facts and personal rank survive a real server restart', flush=True)
        finally:
            process.terminate()
            process.communicate(timeout=15)


if __name__ == '__main__':
    main()
