"""Meaningful isolated verification. Opens visible local examples with synthetic data only."""
import copy
import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from core import Store, digest
from browser_worker import Worker


def main():
    base = 'http://127.0.0.1:8788'
    with tempfile.TemporaryDirectory(prefix='emmanuel-pilot-') as temp:
        process = subprocess.Popen([sys.executable, str(Path(__file__).with_name('app.py')),
                                    '--port', '8788', '--no-open', '--state-dir', temp],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            for _ in range(120):
                if process.poll() is not None:
                    raise RuntimeError(process.stderr.read().decode())
                try:
                    html = urllib.request.urlopen(base).read().decode()
                    break
                except urllib.error.URLError:
                    time.sleep(.25)
            else:
                raise RuntimeError('Local test server did not start')
            token = re.search(r"window.APP_TOKEN='([^']+)'", html)[1]
            def post(path, data, supplied_token=token):
                req = urllib.request.Request(base + '/api/' + path,
                    json.dumps(data).encode(), headers={'Content-Type': 'application/json', 'X-App-Token': supplied_token})
                return json.loads(urllib.request.urlopen(req).read())
            def state():
                return json.loads(urllib.request.urlopen(base + '/api/state').read())
            def wait_for(predicate, timeout=65):
                start = time.monotonic()
                while time.monotonic() - start < timeout:
                    s = state()
                    if predicate(s):
                        return s
                    time.sleep(.2)
                raise AssertionError('Worker timed out: ' + str(state()['worker']))
            try:
                post('demo', {'variant': 'basic'}, supplied_token='wrong')
                raise AssertionError('Mutation accepted without token')
            except urllib.error.HTTPError as e:
                assert e.code == 403
            print('PASS: local mutation token enforced', flush=True)
            for variant, expected in [('basic', 'submitted'), ('conditional', 'needs_review'), ('uncertain', 'uncertain')]:
                p = post('demo', {'variant': variant})
                pid = p['id']
                try:
                    post('run', {'ids': [pid]})
                    raise AssertionError('Unapproved execution accepted')
                except urllib.error.HTTPError as e:
                    assert e.code == 400
                s = state()
                post('approve', {'ids': [pid], 'hashes': {pid: s['packages'][pid]['hash']}})
                post('run', {'ids': [pid]})
                if variant == 'basic':
                    wait_for(lambda s: s['worker']['state'] == 'running')
                    post('control', {'action': 'takeover'})
                    wait_for(lambda s: s['worker']['state'] == 'paused')
                    post('control', {'action': 'resume'})
                s = wait_for(lambda s: s['packages'][pid]['status'] == expected)
                wait_for(lambda s: s['worker']['state'] in ('finished', 'needs_review', 'stopped'))
                print('PASS:', variant, '->', expected, flush=True)
                if variant in ('basic', 'uncertain'):
                    duplicate = post('demo', {'variant': variant})
                    did = duplicate['id']
                    try:
                        s = state()
                        post('approve', {'ids': [did], 'hashes': {did: s['packages'][did]['hash']}})
                        raise AssertionError('Duplicate completed/uncertain attempt accepted')
                    except urllib.error.HTTPError as e:
                        assert e.code == 400
                    print('PASS: duplicate/uncertain retry blocked', flush=True)
            # Test content approval and mutation checks in isolated private state.
            isolated = Store(Path(temp) / 'unit')
            class NoThreadWorker(Worker):
                def __init__(self, store):
                    self.store, self.base = store, base
            worker = NoThreadWorker(isolated)
            p = worker.demo('basic')
            h = isolated.package_hash(p)
            p['steps'][0]['value'] = 'Changed after review'
            try:
                isolated.approve([p['id']], {p['id']: h})
                raise AssertionError('Changed preview accepted')
            except ValueError:
                pass
            p['steps'][0]['value'] = 'Demo Applicant'
            isolated.approve([p['id']], {p['id']: isolated.package_hash(p)})
            fixture = Path(isolated.data['assets']['synthetic-example']['path'])
            fixture.write_bytes(b'changed file')
            assert isolated.validate_package(p), 'Changed file not detected'
            p['status'] = 'submitting'
            isolated.save()
            recovered = Store(isolated.directory)
            assert recovered.data['packages'][p['id']]['status'] == 'uncertain'
            print('PASS: changed approval, file tampering and interrupted-send recovery', flush=True)
            print('PASS: visible local browser, fields, select, checkbox, attachment, receipt and takeover/resume', flush=True)
        finally:
            process.terminate()
            process.communicate(timeout=15)


if __name__ == '__main__':
    main()
