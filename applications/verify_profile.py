"""Profile UI/source synchronization and classification regression, with a synthetic intake."""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from core import Store, parse_intake

FIXTURE = '''# Applicant fixture
## Identity and contact
| Field | Your answer |
| --- | --- |
| Full legal name | Demo Applicant |
| Application email | demo@example.invalid |
| Date of birth (YYYY-MM-DD; private, use only when needed) | 2000-01-02 |
| City | Original City |
## Measurements and sizes
Measurement date: **TO FILL**. Confirmed by: **TO FILL**.
| Field | Currently recorded | Confirm / replace |
| --- | --- | --- |
| Height, without shoes | 188.0 cm / 6 ft 2 in | confirm |
| Shoe size and system | US men's 9.5 | confirm |
## Experience and approved wording
**Short introduction (about 2–4 sentences):**

Original introduction.

**Additional information you want agencies to know:**

None.

## Consent and final review preferences
- Optional marketing/newsletter consent preference: no.
'''


def main():
    from playwright.sync_api import sync_playwright
    with tempfile.TemporaryDirectory(prefix='profile-editor-') as temp:
        root = Path(temp)
        intake = root / 'fixture.md'
        intake.write_text(FIXTURE, encoding='utf-8')
        store = Store(root / 'unit', intake)
        store.data['profile'] = parse_intake(intake)
        store.save()
        city = next(f['id'] for f in store.data['profile']['editor_fields'] if f['label'] == 'City')
        source_hash = store.data['profile']['source_hash']
        old = intake.read_bytes()
        replace = os.replace
        def deny_state(src, dst):
            if Path(dst) == store.path:
                raise PermissionError('Synthetic blocked state write')
            return replace(src, dst)
        with patch('core.os.replace', side_effect=deny_state), patch('core.time.sleep'):
            try:
                store.update_profile(source_hash, {city:'Must not persist'})
                raise AssertionError('Failed write was reported as a saved profile')
            except PermissionError:
                assert intake.read_bytes() == old
                assert store.data['profile']['normalized']['city'] == 'Original City'
        print('PASS: failed JSON write rolls back source intake and imported profile', flush=True)
        process = subprocess.Popen([sys.executable, str(Path(__file__).with_name('app.py')),
                                    '--port','8791','--no-open','--state-dir',str(root/'app'),
                                    '--intake-file',str(intake)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        base = 'http://127.0.0.1:8791'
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
                raise RuntimeError('Profile test server did not start')
            token = re.search(r"window.APP_TOKEN='([^']+)'",html)[1]
            def get(): return json.loads(urllib.request.urlopen(base+'/api/state').read())
            def post(path, data):
                req=urllib.request.Request(base+'/api/'+path,json.dumps(data).encode(),
                    headers={'Content-Type':'application/json','X-App-Token':token})
                return json.loads(urllib.request.urlopen(req).read())
            original = get()['profile']['source_hash']
            errors=[]
            with sync_playwright() as pw:
                browser=pw.chromium.launch(channel='chrome',headless=False)
                page=browser.new_page()
                page.on('pageerror',lambda e: errors.append(str(e)))
                page.goto(base,wait_until='networkidle')
                page.get_by_role('button',name='Applicant profile',exact=True).click()
                page.get_by_role('button',name='Edit applicant information',exact=True).click()
                page.get_by_label('City',exact=True).fill('Updated City')
                page.wait_for_timeout(3000)
                assert page.get_by_label('City',exact=True).input_value() == 'Updated City'
                page.locator('#applicant-editor summary').filter(has_text='Experience and approved wording').click()
                page.get_by_label('Short introduction (about 2–4 sentences)',exact=True).fill('A smoother synthetic introduction.')
                page.locator('#applicant-editor summary').filter(has_text='Measurements and sizes').click()
                page.get_by_label('Shoe size and system · reported measurement',exact=True).fill("US men's 10")
                with page.expect_response(lambda r:r.url.endswith('/api/profile')) as response:
                    page.get_by_role('button',name='Save applicant information',exact=True).click()
                assert response.value.status == 200
                page.reload(wait_until='networkidle')
                page.get_by_role('button',name='Edit applicant information',exact=True).click()
                assert page.get_by_label('City',exact=True).input_value() == 'Updated City'
                s=get()
                assert s['profile']['normalized']['shoe_us_men']=='10'
                assert s['profile']['normalized']['intro']=='A smoother synthetic introduction.'
                assert 'Updated City' in intake.read_text()
                assert 'Original City' not in intake.read_text()
                try:
                    post('profile',{'source_hash':original,'changes':{city:'Stale edit'}})
                    raise AssertionError('Stale profile edit accepted')
                except urllib.error.HTTPError as e:
                    assert e.code == 400
                assert get()['profile']['normalized']['city']=='Updated City'
                print('PASS: UI edits survive polling/reload, update source and normalized answers; stale edits rejected',flush=True)
                a=next(a for a in s['assets'].values() if not a.get('fixture'))
                values={k:a[k] for k in ('views','lighting','editing','approved','notes')}
                values.update(rating=4,favorite_rank=2,notes='Personal note',approved=True)
                post('asset',{'id':a['id'],'values':values})
                post('classify',{'id':a['id'],'classification':{'framing':'chest_up','angle':'front','pose':'standing','expression':'neutral',
                    'outfit':'Test outfit','views':['upper_body'],'visual_analysis':{'reviewed_sha256':a['sha256'],'description':'Synthetic test classification','cautions':[]}}})
                a=get()['assets'][a['id']]
                assert (a['rating'],a['favorite_rank'],a['approved'],a['notes'])==(4,2,True,'Personal note')
                assert a['framing']=='chest_up'
                try:
                    post('classify',{'id':a['id'],'classification':{'rating':1}})
                    raise AssertionError('Classifier changed personal rank')
                except urllib.error.HTTPError as e:
                    assert e.code==400
                assert not errors,errors
                assert not get()['packages']
                print('PASS: classification preserves personal rankings, notes and approval; no dispatch or JS errors',flush=True)
                browser.close()
        finally:
            process.terminate()
            process.communicate(timeout=15)


if __name__ == '__main__':
    main()
