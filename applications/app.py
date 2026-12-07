"""Loopback-only dashboard. Run using ../.venv/Scripts/python.exe applications/app.py."""
import argparse
import copy
import json
import secrets
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from core import Store, PRIVATE, INTAKE, file_hash, now, StateLease, favorite_order, PHOTO_FIELDS, available_views
from browser_worker import Worker, AGENCIES, guess
from directory import load_directory, export_directory
from sutherland import REQUIRED as SUTHERLAND_REQUIRED

HERE = Path(__file__).parent
DEMO_VARIANTS = ('basic', 'conditional', 'uncertain', 'verification')


def example(variant):
    return '''<!doctype html><meta charset="utf-8"><title>LOCAL EXAMPLE — no agency</title>
<style>body{font:20px system-ui;background:#eff4f2;color:#182c29;max-width:700px;margin:40px auto}label{display:block;margin:20px}input,select{font:inherit;padding:8px}button{font:inherit;padding:14px;background:#125b49;color:white}h1{font-size:32px}</style>
<h1>Local example · ''' + variant + '''</h1><p>Synthetic applicant. This page never contacts an agency.</p>
<form id="f"><label>Full name <input name="name" required></label>
<label>Email <input type="email" name="email" required></label>
<label>Height (cm) <input type="number" name="height" required></label>
<label>Units <select name="units" required><option value="">Choose</option><option value="cm">Centimetres</option></select></label>
<label><input type="checkbox" name="consent" required>Local example consent</label>
<label>Local attachment <input type="file" name="attachment" required accept="image/png"></label>
<div id="extra"></div>''' + ('''<label>Second local attachment <input type="file" name="attachment2" required accept="image/png"></label>
<div id="local-verification"><p>Practice only: this simulates a human-verification handoff.</p>
<button type="button" id="verify-local">Complete practice verification</button></div>
<button type="submit" disabled>Submit</button>''' if variant == 'verification' else '<button type="submit">Submit</button>') + '''</form><div id="receipt"></div>
<script>const variant=''' + json.dumps(variant) + ''';
if(variant==='conditional') document.querySelector('[name=consent]').addEventListener('change',()=>{
document.querySelector('#extra').innerHTML='<label>New required answer <input name="newanswer" required></label>'});
if(variant==='verification') document.querySelector('#verify-local').onclick = () => {
  f.querySelector('[type=submit]').disabled=false;
  document.querySelector('#local-verification p').textContent='Practice verified. Return to the dashboard and click Resume.';
};
f.addEventListener('submit',async e=>{e.preventDefault();const res=await fetch('/example-receipt',{
method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({variant})});
const d=await res.json(); if(variant!=='uncertain'){f.hidden=true;receipt.textContent='Local receipt: '+d.id;}});
</script>'''


class AppServer(ThreadingHTTPServer):
    daemon_threads = True


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Do not log applicant fields or bearer tokens.

    @property
    def app(self):
        return self.server

    def send(self, body, kind='application/json', status=200):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(status)
        self.send_header('Content-Type', kind + ('; charset=utf-8' if not kind.startswith('image/') else ''))
        self.send_header('Content-Length', str(len(body)))
        if kind == 'text/csv':
            filename = 'modeling-directory.csv' if self.path == '/directory.csv' else 'application-progress.csv'
            self.send_header('Content-Disposition', f'attachment; filename="{filename}"')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.end_headers()
        self.wfile.write(body)

    def boundary(self, mutation=False):
        if self.headers.get('Host') != self.app.host_header:
            self.send({'error': 'Invalid host'}, status=403)
            return False
        origin = self.headers.get('Origin')
        if origin and origin != self.app.base:
            self.send({'error': 'Invalid origin'}, status=403)
            return False
        if mutation and self.headers.get('X-App-Token') != self.app.token:
            self.send({'error': 'Local dashboard token required'}, status=403)
            return False
        return True

    def do_GET(self):
        if not self.boundary():
            return
        path = urlparse(self.path).path
        try:
            if path == '/':
                html = (HERE / 'dashboard.html').read_text('utf-8').replace('__APP_TOKEN__', self.app.token)
                self.send(html, 'text/html')
            elif path == '/dashboard.js':
                self.send((HERE / 'dashboard.js').read_text('utf-8'), 'text/javascript')
            elif path == '/batch-guide':
                import html
                blocks = []
                for line in (HERE / 'FIRST_BATCHES.md').read_text('utf-8').splitlines():
                    if not line.strip():
                        continue
                    safe = html.escape(line)
                    tag = 'h1' if line.startswith('# ') else 'h2' if line.startswith('## ') else 'p'
                    safe = safe.removeprefix('# ').removeprefix('## ') if tag != 'p' else safe
                    blocks.append(f'<{tag}>{safe}</{tag}>')
                self.send('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>First application batches</title><style>body{font:16px/1.65 system-ui;max-width:900px;margin:32px auto;padding:20px;color:#17302c;background:#f7f8f4}h2{margin-top:32px}p{white-space:pre-wrap}a{color:#14634e}</style><a href="/">← Dashboard</a>' + ''.join(blocks), 'text/html')
            elif path == '/api/state':
                with self.app.store.lock:
                    data = copy.deepcopy(self.app.store.data)
                    for p in data['packages'].values():
                        p['hash'] = self.app.store.package_hash(p)
                        p['issues'] = self.app.store.validate_package(p)
                    data['agencies'] = AGENCIES
                    data['directory'] = load_directory(data)
                    data['photo_fields'] = PHOTO_FIELDS
                    data['worker'] = dict(self.app.worker.status)
                    data['profile_stale'] = file_hash(self.app.store.intake) != data.get('profile', {}).get('source_hash')
                    for aid, i in data['inspections'].items():
                        if aid == 'sutherland':
                            for field in i['schema']:
                                field['review_required'] = field['name'] in SUTHERLAND_REQUIRED
                        i['suggested'] = {str(f['index']): guess(f, data['profile']['normalized'], aid, data['profile']) for f in i['schema']}
                        i['photo_matches'] = {}
                        files = [f for f in i['schema'] if f['type'] == 'file']
                        for n, f in enumerate(files):
                            agency = AGENCIES[aid]
                            view = agency['photo_views'][n] if n < len(agency['photo_views']) else None
                            i['photo_matches'][str(f['index'])] = [a['id'] for a in sorted(data['assets'].values(), key=favorite_order)
                                if view and a['approved'] and view in available_views(a) and not a.get('fixture')
                                and (not agency['daylight'] or a['lighting'] == 'daylight')
                                and a['bytes'] < agency['max_bytes']]
                self.send(data)
            elif path.startswith('/package/'):
                from package_view import render_package
                pid = path.rsplit('/', 1)[-1]
                with self.app.store.lock:
                    p = copy.deepcopy(self.app.store.data['packages'][pid])
                    self.send(render_package(p, self.app.store), 'text/html')
            elif path.startswith('/receipt/'):
                pid = path.removeprefix('/receipt/')
                # Only serve a known package's own fixed-name evidence image.
                if pid not in self.app.store.data['packages']:
                    self.send({'error': 'Unknown package'}, status=404)
                    return
                image = self.app.store.directory / f'{pid}-receipt.png'
                if not image.is_file():
                    self.send({'error': 'No saved screenshot for this attempt'}, status=404)
                    return
                self.send(image.read_bytes(), 'image/png')
            elif path.startswith('/package-image/'):
                import mimetypes
                _, _, pid, aid = path.split('/')
                with self.app.store.lock:
                    snapshot = self.app.store.data['packages'][pid]['asset_snapshot'][aid]
                    data = Path(snapshot['frozen_path']).read_bytes()
                    kind = mimetypes.guess_type(snapshot['frozen_path'])[0] or 'application/octet-stream'
                self.send(data, kind)
            elif path.startswith('/thumb/'):
                aid = path.split('/')[-1]
                if aid not in self.app.store.data['assets']:
                    raise ValueError('Unknown asset')
                asset = self.app.store.data['assets'][aid]
                if asset.get('fixture'):
                    self.send(Path(asset['path']).read_bytes(), 'image/png')
                else:
                    self.send((self.app.store.directory / 'thumbs' / f'{aid}.jpg').read_bytes(), 'image/jpeg')
            elif path.startswith('/example/'):
                variant = path.rsplit('/', 1)[-1]
                if variant not in DEMO_VARIANTS:
                    raise ValueError('Unknown example')
                self.send(example(variant), 'text/html')
            elif path == '/progress.csv':
                self.send(self.app.store.export(self.app.base).read_bytes(), 'text/csv')
            elif path == '/directory.csv':
                with self.app.store.lock:
                    self.send(export_directory(load_directory(self.app.store.data), self.app.base), 'text/csv')
            else:
                self.send({'error': 'Not found'}, status=404)
        except (ValueError, KeyError, OSError) as e:
            self.send({'error': str(e)}, status=400)

    def do_POST(self):
        if not self.boundary(mutation=self.path != '/example-receipt'):
            return
        try:
            n = int(self.headers.get('Content-Length', '0'))
            if not 0 <= n <= 2_000_000:
                raise ValueError('Request too large')
            d = json.loads(self.rfile.read(n) or b'{}')
            store, worker = self.app.store, self.app.worker
            if self.path == '/example-receipt':
                import uuid
                receipt = {'id': uuid.uuid4().hex[:10], 'time': now(), 'variant': d['variant']}
                with store.lock:
                    store.data.setdefault('demo_receipts', []).append(receipt)
                    store.save()
                result = receipt
            elif self.path == '/api/import':
                store.catalogue()
                result = {'ok': True}
            elif self.path == '/api/asset':
                store.asset_update(d['id'], d['values'])
                result = {'ok': True, 'saved_at': store.data['saved_at'], 'asset': store.data['assets'][d['id']]}
            elif self.path == '/api/classify':
                store.classify_asset(d['id'], d['classification'])
                result = {'ok': True, 'saved_at': store.data['saved_at'], 'asset': store.data['assets'][d['id']]}
            elif self.path == '/api/profile':
                if worker.status['state'] in ('queued', 'running', 'paused'):
                    raise ValueError('Stop or finish the current browser task before editing applicant information')
                profile = store.update_profile(d['source_hash'], d['changes'])
                result = {'ok': True, 'profile': profile, 'saved_at': store.data['saved_at']}
            elif self.path == '/api/demo':
                result = worker.demo(d['variant'])
            elif self.path == '/api/inspect':
                if d['agency_id'] not in AGENCIES:
                    raise ValueError('Unknown agency')
                worker.enqueue('inspect', d['agency_id'])
                result = {'ok': True}
            elif self.path == '/api/prepare':
                result = worker.prepare(d['agency_id'], d['values'], d['files'], d.get('policy_reviewed', False))
            elif self.path == '/api/revoke':
                with store.lock:
                    p = store.data['packages'][d['id']]
                    if p['status'] != 'approved':
                        raise ValueError('Only pending approved packages can be revoked')
                    p['status'] = 'prepared'
                    p.pop('approved_hash', None)
                    p.pop('approved_at', None)
                    store.save()
                result = {'ok': True}
            elif self.path == '/api/approve':
                store.approve(d['ids'], d['hashes'])
                result = {'ok': True}
            elif self.path == '/api/accept-photo-risk':
                result = {'accepted': store.accept_photo_risk(d['id'], d['hash'])}
            elif self.path == '/api/run':
                ids = d['ids']
                with store.lock:
                    if not ids or len(ids) != len(set(ids)):
                        raise ValueError('Select unique approved packages')
                    for pid in ids:
                        p = store.data['packages'][pid]
                        if p['status'] != 'approved' or p.get('approved_hash') != store.package_hash(p):
                            raise ValueError('Only exact approved packages can run')
                    if len({store.data['packages'][p]['agency_id'] for p in ids}) != len(ids):
                        raise ValueError('Duplicate agency in batch')
                worker.enqueue('run', ids)
                result = {'ok': True}
            elif self.path == '/api/control':
                worker.control(d['action'])
                result = {'ok': True}
            else:
                self.send({'error': 'Not found'}, status=404)
                return
            self.send(result)
        except (ValueError, KeyError, TypeError, OSError) as e:
            self.send({'error': str(e)}, status=400)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8787)
    parser.add_argument('--no-open', action='store_true')
    parser.add_argument('--state-dir', type=Path, default=PRIVATE, help='Use an isolated private state root for local verification')
    parser.add_argument('--intake-file', type=Path, default=INTAKE, help='Applicant Markdown source; separate fixture for verification')
    args = parser.parse_args()
    # Bind before touching state so a second launch cannot recover another live worker's attempts.
    server = AppServer(('127.0.0.1', args.port), Handler)
    server.host_header = f'127.0.0.1:{args.port}'
    server.base = 'http://' + server.host_header
    server.token = secrets.token_urlsafe(32)
    server.state_lease = StateLease(args.state_dir)
    server.store = Store(args.state_dir, args.intake_file)
    server.store.catalogue()
    server.worker = Worker(server.store, server.base)
    print('Emmanuel modeling dashboard: ' + server.base, flush=True)
    print('Private local state: ' + str(PRIVATE), flush=True)
    if not args.no_open:
        webbrowser.open(server.base)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.worker.control('stop')
    finally:
        server.server_close()
        server.state_lease.close()


if __name__ == '__main__':
    main()
