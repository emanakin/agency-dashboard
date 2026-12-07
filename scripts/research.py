"""Local, stdlib-only research ledger. No network or external submission capability."""
from __future__ import annotations

import argparse
from collections import Counter
import contextlib
import csv
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KINDS = ('sources', 'organizations', 'offices', 'contacts', 'routes', 'applicants', 'shortlists', 'searches')
REQUIRED = {
    'sources': ('url', 'title', 'source_type', 'checked_at', 'summary'),
    'organizations': ('name', 'kind', 'website', 'country', 'city', 'categories', 'verification_status', 'activity_status', 'source_ids'),
    'offices': ('organization_id', 'city', 'country', 'source_ids'),
    'contacts': ('organization_id', 'name', 'role', 'email', 'purpose', 'source_ids'),
    'routes': ('organization_id', 'category', 'channel', 'status', 'url', 'email', 'requirements', 'source_ids'),
    'applicants': ('display_name', 'profile_status'),
    'shortlists': ('applicant_id', 'organization_id', 'status', 'reason'),
    'searches': ('query', 'scope', 'performed_at', 'result', 'source_ids'),
}
FIELDS = {
    'sources': ['id','title','source_type','url','checked_at','source_updated_at','summary'],
    'organizations': ['id','name','kind','city','country','categories','verification_status','activity_status','website','source_ids','notes'],
    'offices': ['id','organization_id','label','city','province','country','address','service_area','source_ids'],
    'contacts': ['id','organization_id','name','role','email','purpose','verification_status','source_ids','notes'],
    'routes': ['id','organization_id','category','channel','status','url','email','requirements','restrictions','follow_up_policy','source_ids','notes'],
    'applicants': ['id','display_name','profile_status'],
    'shortlists': ['id','applicant_id','organization_id','status','reason','missing_facts','source_ids'],
    'searches': ['id','query','scope','performed_at','result','source_ids'],
}


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def atomically(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(content, encoding='utf-8')
    for attempt in range(10):
        try:
            os.replace(temporary, path)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.15)


def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + '\n'


@contextlib.contextmanager
def writer(root):
    directory = root / 'state'
    directory.mkdir(parents=True, exist_ok=True)
    lock = directory / '.writer.lock'
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise RuntimeError(f'Writer lock exists: {lock}. Check its PID before recovery; see OPERATIONS.md.')
    try:
        with os.fdopen(fd, 'w') as stream:
            stream.write(json_text({'pid': os.getpid(), 'started_at': now()}))
        yield
    finally:
        lock.unlink(missing_ok=True)


def connect(root):
    (root / 'data').mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(root / 'data/research.sqlite3', timeout=20)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    db.executescript((ROOT / 'schema/schema.sql').read_text(encoding='utf-8'))
    version = db.execute("SELECT value FROM metadata WHERE key='schema_version'").fetchone()[0]
    if version != '1':
        raise ValueError(f'Unsupported schema version: {version}')
    return db


def rows(db, kind):
    return [json.loads(row[0]) for row in db.execute('SELECT payload FROM records WHERE kind=? ORDER BY id', (kind,))]


def event(db, event_type, entity_id, details):
    db.execute('INSERT INTO events(occurred_at,event_type,entity_id,details) VALUES(?,?,?,?)',
               (now(), event_type, entity_id, json.dumps(details, ensure_ascii=False)))


def check_url(url):
    if not isinstance(url, str) or not re.match(r'^https?://[^\s/]+', url):
        raise ValueError(f'Invalid public URL: {url!r}')


def validate_records(all_records):
    indexes = {kind: {r['id']: r for r in all_records[kind]} for kind in KINDS}
    for kind in KINDS:
        for record in all_records[kind]:
            if not re.fullmatch(r'[a-z0-9][a-z0-9._-]{1,119}', record.get('id', '')):
                raise ValueError(f'Invalid stable ID: {record.get("id")}')
            missing = [field for field in REQUIRED[kind] if field not in record]
            if missing:
                raise ValueError(f'{kind}/{record["id"]}: missing {missing}')
            if kind in ('sources', 'organizations'):
                check_url(record['url'] if kind == 'sources' else record['website'])
            if 'source_ids' in record:
                if not isinstance(record['source_ids'], list) or (kind not in ('shortlists','searches') and not record['source_ids']):
                    raise ValueError(f'{record["id"]}: evidence list required')
                if any(source not in indexes['sources'] for source in record['source_ids']):
                    raise ValueError(f'{record["id"]}: unknown source reference')
            if 'organization_id' in record and record['organization_id'] not in indexes['organizations']:
                raise ValueError(f'{record["id"]}: unknown organization')
            if kind == 'sources':
                if record['source_type'] not in ('official', 'industry_directory', 'search'):
                    raise ValueError('Unknown source type')
                datetime.fromisoformat(record['checked_at'].replace('Z', '+00:00'))
            if kind == 'organizations':
                if record['country'] != 'CA' or not isinstance(record['categories'], list):
                    raise ValueError('Current scope is Canada; categories must be a list')
                if record['verification_status'] not in ('official_verified','directory_only','needs_review'):
                    raise ValueError('Invalid organization verification status')
                if record['verification_status'] == 'official_verified' and not any(indexes['sources'][s]['source_type'] == 'official' for s in record['source_ids']):
                    raise ValueError('Official organization verification needs official evidence')
            if kind == 'routes':
                if record['status'] not in ('open','closed','no_unsolicited','referral_only','unknown'):
                    raise ValueError('Unknown submission status')
                if record['channel'] not in ('email','form','manual','unknown'):
                    raise ValueError('Unknown submission channel')
                if record['url']:
                    check_url(record['url'])
                if record['channel'] == 'email' and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', record['email']):
                    raise ValueError('Email route requires a published address')
                if record['channel'] == 'form' and not record['url']:
                    raise ValueError('Form route requires a URL')
                if record['status'] == 'open' and not any(indexes['sources'][s]['source_type'] == 'official' for s in record['source_ids']):
                    raise ValueError('Open route requires official evidence')
            if kind == 'shortlists':
                if record['applicant_id'] not in indexes['applicants']:
                    raise ValueError('Unknown applicant')
                if indexes['applicants'][record['applicant_id']]['profile_status'] != 'ready' and record['status'] != 'needs_profile':
                    raise ValueError('Unprofiled applicants cannot have assessed fit')
    return indexes


def ingest(db, path):
    raw = path.read_bytes()
    batch = json.loads(raw.decode('utf-8-sig'))
    if batch.get('schema_version') != 1:
        raise ValueError('Batch schema_version must be 1')
    batch_id = batch['batch_id']
    checksum = hashlib.sha256(raw).hexdigest()
    existing = db.execute('SELECT sha256 FROM batches WHERE id=?', (batch_id,)).fetchone()
    if existing:
        if existing[0] != checksum:
            raise ValueError('Imported batch changed. Create a NEW correction batch instead.')
        return {'batch_id': batch_id, 'already_imported': True}
    unknown = set(batch) - set(KINDS) - {'schema_version','batch_id','summary','jobs'}
    if unknown:
        raise ValueError(f'Unknown batch sections: {unknown}')
    combined = {}
    for kind in KINDS:
        incoming = batch.get(kind, [])
        if not isinstance(incoming, list) or len({r['id'] for r in incoming}) != len(incoming):
            raise ValueError(f'{kind}: list with unique IDs required')
        existing_records = {r['id']: r for r in rows(db, kind)}
        if kind == 'sources':
            for record in incoming:
                if record['id'] in existing_records and record != existing_records[record['id']]:
                    raise ValueError('Source observations are immutable; add a new dated source ID')
        existing_records.update({r['id']: r for r in incoming})
        combined[kind] = list(existing_records.values())
    validate_records(combined)
    with db:
        for kind in KINDS:
            for record in batch.get(kind, []):
                db.execute('INSERT INTO records(kind,id,organization_id,payload,updated_at) VALUES(?,?,?,?,?) '
                           'ON CONFLICT(kind,id) DO UPDATE SET organization_id=excluded.organization_id,payload=excluded.payload,updated_at=excluded.updated_at',
                           (kind, record['id'], record.get('organization_id'), json.dumps(record, ensure_ascii=False), now()))
                event(db, 'record_upsert', record['id'], {'kind':kind,'batch_id':batch_id})
        for job in batch.get('jobs', []):
            db.execute('INSERT INTO jobs(id,kind,priority,scope,instruction,updated_at) VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING',
                       (job['id'],job['kind'],job.get('priority',50),job['scope'],job['instruction'],now()))
        db.execute('INSERT INTO batches VALUES(?,?,?,?,?)', (batch_id,checksum,str(path.resolve()),now(),batch.get('summary','')))
        event(db, 'batch_imported', batch_id, {'sha256':checksum})
    return {'batch_id':batch_id,'imported':{k:len(batch.get(k,[])) for k in KINDS}}


def status(db):
    return {'schema_version':1,'as_of':now(), 'counts':{k:len(rows(db,k)) for k in KINDS},
            'organization_verification':dict(Counter(r['verification_status'] for r in rows(db,'organizations'))),
            'route_status':dict(Counter(r['status'] for r in rows(db,'routes'))),
            'route_channels':dict(Counter(r['channel'] for r in rows(db,'routes'))),
            'batches':db.execute('SELECT count(*) FROM batches').fetchone()[0],
            'jobs':{r[0]:r[1] for r in db.execute('SELECT status,count(*) FROM jobs GROUP BY status')},
            'next_jobs':[dict(r) for r in db.execute("SELECT id,kind,scope,status,instruction FROM jobs WHERE status='pending' OR (status='in_progress' AND lease_until<?) ORDER BY priority,id LIMIT 8",(now(),))],
            'blocked_jobs':[dict(r) for r in db.execute("SELECT id,scope,result FROM jobs WHERE status='blocked' ORDER BY priority,id")],
            'application_automation_enabled':False}


def safe_cell(value):
    if value is None:
        return ''
    if isinstance(value, (list,dict)):
        value = json.dumps(value, ensure_ascii=False)
    if isinstance(value, str) and value.lstrip().startswith(('=','+','-','@','\t','\r')):
        return "'" + value
    return value


def export_snapshot(db, root):
    state = status(db)
    content = {kind:rows(db,kind) for kind in KINDS}
    content['jobs'] = [dict(r) for r in db.execute('SELECT * FROM jobs ORDER BY priority,id')]
    fingerprint = hashlib.sha256(json.dumps(content,sort_keys=True).encode()).hexdigest()[:10]
    snapshot_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + fingerprint
    folder = root / 'exports/snapshots' / snapshot_id
    folder.mkdir(parents=True,exist_ok=True)
    files = []
    for kind, data in content.items():
        headers = FIELDS.get(kind, list(data[0]) if data else ['id','status'])
        target = folder / f'{kind}.csv'
        with target.open('w',encoding='utf-8-sig',newline='') as stream:
            writer_csv = csv.DictWriter(stream,fieldnames=headers,extrasaction='ignore')
            writer_csv.writeheader()
            writer_csv.writerows({k:safe_cell(v) for k,v in record.items()} for record in data)
        files.append({'path':target.name,'rows':len(data),'sha256':hashlib.sha256(target.read_bytes()).hexdigest()})
    # Complete JSON data supports richer future workbooks and recovery without SQLite tooling.
    atomically(folder/'records.json',json_text(content))
    atomically(folder/'status.json',json_text(state))
    manifest={'schema_version':1,'snapshot_id':snapshot_id,'created_at':now(),'directory':str(folder.relative_to(root)).replace('\\','/'),'files':files,'counts':state['counts']}
    atomically(folder/'manifest.json',json_text(manifest))
    # This pointer is the commit marker: readers ignore incomplete unreferenced snapshots.
    atomically(root/'exports/LATEST.json',json_text(manifest))
    return manifest


def checkpoint(db, root, summary, next_action):
    (root/'state').mkdir(parents=True,exist_ok=True)
    manifest=export_snapshot(db,root)
    state=status(db)
    value={'schema_version':1,'saved_at':now(),'summary':summary,'next_action':next_action,'export':manifest['directory'],'status':state}
    with (root/'state/checkpoints.jsonl').open('a',encoding='utf-8') as stream:
        stream.write(json.dumps(value,ensure_ascii=False)+'\n')
        stream.flush()
        os.fsync(stream.fileno())
    atomically(root/'state/checkpoint.json',json_text(value))
    upcoming='\n'.join(f'- `{j["id"]}` — {j["scope"]}: {j["instruction"]}' for j in state['next_jobs']) or '- No pending jobs.'
    blocked='\n'.join(f'- `{j["id"]}`: {j["result"]}' for j in state['blocked_jobs']) or '- None recorded.'
    handoff=f'''# Current handoff\n\nSaved: {value['saved_at']} (UTC). User timezone: America/Toronto.\n\n{summary}\n\n## Next action\n\n{next_action}\n\n## Saved state\n\n- Database: `data/research.sqlite3`\n- Immutable input batches: `data/batches/`\n- Latest complete export: `{manifest['directory']}`\n- Counts: {json.dumps(state['counts'])}\n- Job states: {json.dumps(state['jobs'])}\n- Application automation: disabled. No agency contact is authorized.\n\n## Next queued tasks\n\n{upcoming}\n\n## Blockers\n\n{blocked}\n\nRead `START_HERE.md`, `AGENTS.md`, and `docs/OPERATIONS.md` before continuing. Claim a small task, ingest evidence, finish only completed scope, then checkpoint again.\n'''
    atomically(root/'state/HANDOFF.md',handoff)
    with db:
        event(db,'checkpoint',manifest['snapshot_id'],{'summary':summary,'next_action':next_action})
    return value


def claim(db, owner, minutes, job_id=None):
    db.execute('BEGIN IMMEDIATE')
    try:
        sql="SELECT * FROM jobs WHERE (status='pending' OR (status='in_progress' AND lease_until<?))"
        parameters=[now()]
        if job_id:
            sql+=' AND id=?'
            parameters.append(job_id)
        job=db.execute(sql+' ORDER BY priority,id LIMIT 1',parameters).fetchone()
        if not job:
            db.commit()
            return None
        lease=(datetime.now(timezone.utc)+timedelta(minutes=minutes)).isoformat(timespec='seconds')
        db.execute("UPDATE jobs SET status='in_progress',owner=?,lease_until=?,attempts=attempts+1,updated_at=? WHERE id=?",(owner,lease,now(),job['id']))
        event(db,'job_claimed',job['id'],{'owner':owner,'lease_until':lease})
        db.commit()
        return dict(db.execute('SELECT * FROM jobs WHERE id=?',(job['id'],)).fetchone())
    except Exception:
        db.rollback()
        raise


def finish(db, job_id, owner, result, blocked=False):
    with db:
        job=db.execute('SELECT * FROM jobs WHERE id=?',(job_id,)).fetchone()
        if not job or job['status']!='in_progress' or job['owner']!=owner or job['lease_until'] < now():
            raise ValueError('An unexpired owned lease is required; claim again before finishing')
        db.execute('UPDATE jobs SET status=?,result=?,owner=NULL,lease_until=NULL,updated_at=? WHERE id=?',('blocked' if blocked else 'done',result,now(),job_id))
        event(db,'job_finished',job_id,{'owner':owner,'blocked':blocked,'result':result})


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=ROOT,help='Isolated project data root, mainly for tests')
    commands=parser.add_subparsers(dest='command',required=True)
    for name in ('init','status','validate','export','backup'):
        commands.add_parser(name)
    sub=commands.add_parser('ingest');sub.add_argument('batch',type=Path)
    sub=commands.add_parser('claim');sub.add_argument('--owner',required=True);sub.add_argument('--id');sub.add_argument('--minutes',type=int,default=45)
    sub=commands.add_parser('finish');sub.add_argument('--id',required=True);sub.add_argument('--owner',required=True);sub.add_argument('--result',required=True);sub.add_argument('--blocked',action='store_true')
    sub=commands.add_parser('release');sub.add_argument('--owner',required=True)
    sub=commands.add_parser('requeue');sub.add_argument('--id',required=True);sub.add_argument('--reason',required=True)
    sub=commands.add_parser('checkpoint');sub.add_argument('--summary',required=True);sub.add_argument('--next-action',required=True)
    args=parser.parse_args(argv)
    root=args.root.resolve()
    with writer(root), contextlib.closing(connect(root)) as db:
        if args.command in ('init','status'):
            result=status(db)
        elif args.command=='ingest':
            result=ingest(db,args.batch)
        elif args.command=='validate':
            validate_records({kind:rows(db,kind) for kind in KINDS})
            integrity=db.execute('PRAGMA integrity_check').fetchone()[0]
            if integrity!='ok':raise ValueError(integrity)
            result={'valid':True,'counts':status(db)['counts']}
        elif args.command=='claim':
            if not 1<=args.minutes<=240:raise ValueError('Lease minutes must be between 1 and 240')
            result=claim(db,args.owner,args.minutes,args.id)
        elif args.command=='finish':
            finish(db,args.id,args.owner,args.result,args.blocked);result={'finished':args.id,'blocked':args.blocked}
        elif args.command=='release':
            with db:
                cursor=db.execute("UPDATE jobs SET status='pending',owner=NULL,lease_until=NULL,updated_at=? WHERE status='in_progress' AND owner=?",(now(),args.owner))
                result={'released':cursor.rowcount}
                event(db,'leases_released',args.owner,result)
        elif args.command=='export':result=export_snapshot(db,root)
        elif args.command=='requeue':
            with db:
                cursor=db.execute("UPDATE jobs SET status='pending',owner=NULL,lease_until=NULL,result=?,updated_at=? WHERE id=? AND status='blocked'",('Requeued: '+args.reason,now(),args.id))
                if cursor.rowcount!=1:raise ValueError('Only a blocked job can be requeued; use a new job for a completed-scope refresh')
                event(db,'job_requeued',args.id,{'reason':args.reason})
                result={'requeued':args.id}
        elif args.command=='checkpoint':result=checkpoint(db,root,args.summary,args.next_action)
        elif args.command=='backup':
            target=root/'backups'/('research-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.sqlite3')
            target.parent.mkdir(parents=True,exist_ok=True)
            with contextlib.closing(sqlite3.connect(target)) as backup_db:db.backup(backup_db)
            result={'backup':str(target)}
    print(json_text(result),end='')


if __name__=='__main__':
    try:main()
    except (ValueError,RuntimeError,OSError,sqlite3.Error,KeyError,TypeError) as error:
        print(f'ERROR: {error}',file=sys.stderr)
        sys.exit(1)
