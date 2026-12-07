"""Read-only modeling view of the complete research export; no contact inference."""
import json
from pathlib import Path
from urllib.parse import urlparse

from core import ROOT
from browser_worker import AGENCIES

MODEL_CATEGORIES = {'fashion', 'commercial_modeling', 'modeling', 'fashion_modeling'}


def load_directory(state):
    pointer = json.loads((ROOT / 'exports/LATEST.json').read_text('utf-8-sig'))
    snapshot = (ROOT / pointer['directory']).resolve()
    if not snapshot.is_relative_to((ROOT / 'exports/snapshots').resolve()):
        raise ValueError('Unexpected research snapshot path')
    records = json.loads((snapshot / 'records.json').read_text('utf-8-sig'))
    sources = {s['id']: s for s in records['sources']}
    rows = []
    for org in records['organizations']:
        if not set(org.get('categories', [])) & MODEL_CATEGORIES:
            continue
        routes = [dict(r) for r in records['routes'] if r['organization_id'] == org['id']
                  and r.get('category') in MODEL_CATEGORIES]
        for r in routes:
            r['evidence'] = [{'title': sources[s].get('title', s), 'url': sources[s]['url'],
                              'checked_at': sources[s]['checked_at']}
                             for s in r.get('source_ids', []) if s in sources]
        host = urlparse(org.get('website', '')).hostname or ''
        adapter = next((aid for aid, a in AGENCIES.items()
                        if (urlparse(a['url']).hostname or '').removeprefix('www.') == host.removeprefix('www.')), None)
        channels = {r.get('channel') for r in routes}
        group = 'forms' if 'form' in channels else ('email' if 'email' in channels else 'other')
        linked = [p for p in state['packages'].values() if p['mode'] == 'live'
                  and p['agency_id'] in {org['id'], adapter}]
        rows.append({**org, 'routes': routes, 'group': group, 'adapter_id': adapter,
                     'requirements_loaded': any(r.get('requirements', '').strip() and r.get('source_ids')
                                                and r['channel'] != 'unknown' for r in routes),
                     'form_inspected': bool(adapter and adapter in state['inspections']),
                     'packages': [{'id': p['id'], 'status': p['status'], 'created_at': p['created_at'],
                                   'url': p['url'], 'result': p.get('result', '')} for p in linked],
                     'drafted': bool(linked), 'sent': any(p['status'] == 'submitted' for p in linked),
                     'uncertain': any(p['status'] == 'uncertain' for p in linked)})
    rows.sort(key=lambda o: ({'forms': 0, 'email': 1, 'other': 2}[o['group']], o['name'].casefold()))
    counts = {'total': len(rows), 'requirements_loaded': sum(o['requirements_loaded'] for o in rows),
              'forms_inspected': sum(o['form_inspected'] for o in rows),
              'drafted': len({p['agency_id'] for p in state['packages'].values() if p['mode'] == 'live'}),
              'sent': len({p['agency_id'] for p in state['packages'].values() if p['mode'] == 'live' and p['status'] == 'submitted'}),
              'uncertain': sum(o['uncertain'] for o in rows),
              **{g: sum(o['group'] == g for o in rows) for g in ('forms', 'email', 'other')}}
    return {'snapshot_id': pointer['snapshot_id'], 'snapshot_at': pointer['created_at'],
            'organizations': rows, 'counts': counts,
            'note': 'All modeling-category records in the saved master list, including unresolved, out-of-GTA and possible duplicate leads. Source requirements are historical evidence, not proof of current acceptance or a working automation adapter. Email dispatch is coming after the form pilot.'}


def export_directory(directory, base):
    import csv
    import io
    output = io.StringIO(newline='')
    writer = csv.writer(output)
    writer.writerow(['source_record', 'agency', 'city', 'group', 'verification', 'requirements_recorded',
                     'form_inspected', 'drafted', 'sent_confirmed', 'package_links', 'routes', 'snapshot'])
    for o in directory['organizations']:
        row = [o['id'], o['name'], o['city'], o['group'], o['verification_status'], o['requirements_loaded'],
               o['form_inspected'], o['drafted'], o['sent'],
               ' '.join(base + '/package/' + p['id'] for p in o['packages']),
               json.dumps(o['routes'], ensure_ascii=False), directory['snapshot_id']]
        writer.writerow(["'" + str(v) if str(v).lstrip().startswith(('=', '+', '-', '@')) else v for v in row])
    return ('\ufeff' + output.getvalue()).encode('utf-8')
