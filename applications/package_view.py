"""Stable private links to the exact frozen application package and its outcome."""
from html import escape
import json


def render_package(p, store):
    def esc(v):
        return escape(str(v))
    rows = []
    for step in p['steps']:
        if step['action'] == 'file' and step.get('value') in store.data['assets']:
            a = p.get('asset_snapshot', {}).get(step['value'])
            if a:
                value = f'<img src="/package-image/{esc(p["id"])}/{esc(a["id"])}" alt="Frozen selected image"><br>{esc(a["name"])}<br>SHA-256: {esc(a["sha256"])}'
            else:
                a = store.data['assets'][step['value']]
                value = f'<img src="/thumb/{esc(a["id"])}" alt="Current image"><br>{esc(a["name"])}<br>Legacy package: original file copy was not frozen. Check current-file warnings.'
        else:
            value = esc(step.get('value'))
        rows.append(f'<tr><th>{esc(step["label"])}</th><td>{value}</td></tr>')
    issues = ''.join('<li>' + esc(s) + '</li>' for s in store.validate_package(p))
    receipt = p.get('receipt', {})
    facts = [('Attempt', 'attempted_at'), ('POST endpoint', 'endpoint'), ('HTTP status', 'http_status'),
             ('Content type', 'content_type'), ('Response format', 'reply_format'),
             ('Server success', 'server_success'), ('Server status', 'server_status'),
             ('Server message', 'server_message'), ('New on-page message', 'page_message'),
             ('Observation', 'observation'), ('Confirmation based on', 'basis')]
    evidence = ''.join(f'<dt>{label}</dt><dd>{esc(receipt[key])}</dd>' for label, key in facts if key in receipt)
    if (store.directory / f'{p["id"]}-receipt.png').is_file():
        screenshot = f'<a href="/receipt/{esc(p["id"])}" target="_blank">View saved screenshot</a>'
    else:
        screenshot = 'No screenshot saved.' if p['status'] in ('submitted', 'uncertain') else ''
    return f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(p['agency_name'])} · Application package</title><style>
body{{font:15px/1.6 system-ui;color:#17302c;background:#f7f8f4;max-width:950px;margin:32px auto;padding:20px}}
table{{border-collapse:collapse;width:100%;background:white}}td,th{{text-align:left;vertical-align:top;border:1px solid #d8e1dc;padding:12px;overflow-wrap:anywhere}}
img{{max-width:220px;max-height:230px}}pre{{white-space:pre-wrap;overflow-wrap:anywhere}}a{{color:#14634e}}
</style><a href="/#packages">← Dashboard</a><h1>{esc(p['agency_name'])}</h1>
<p>Package {esc(p['id'])} · {esc(p['mode'])} · <strong>{esc(p['status'])}</strong></p>
<p>Created: {esc(p['created_at'])}<br>Approved: {esc(p.get('approved_at','Not approved'))}<br>
Destination: {esc(p['url'])}<br>Content hash: {esc(store.package_hash(p))}</p>
<p>{esc(p['requirements'])}</p><p>Accepted daylight photo mismatch: {esc('; '.join(p.get('risk_acceptance', [])) or 'None')}</p><ul>{issues}</ul><table>{''.join(rows)}</table>
<h2 id="outcome">Outcome</h2><p>{esc(p.get('result') or 'No submission result recorded.')}</p>
<dl>{evidence}</dl><p>{screenshot}</p>
<h2>Instructions saved with this package</h2><pre>{esc(p['policy'])}</pre>
<details><summary>Frozen package data</summary><pre>{esc(json.dumps(p,indent=2,ensure_ascii=False))}</pre></details></html>'''
