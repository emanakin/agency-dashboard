"""Private application packages. No networking or research-ledger writes."""
import copy
import hashlib
import json
import os
import re
import tempfile
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from sutherland import answer_issues as sutherland_answer_issues, FILE_EXTENSIONS as SUTHERLAND_EXTENSIONS

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / 'private' / 'applications'
INTAKE = ROOT / 'private/applicants/eman/MODELING_INTAKE.md'
PHOTOS = ROOT.parent / 'eman/exports/web-jpeg-80'

PHOTO_VIEWS = {'closeup_neutral', 'closeup_smile', 'profile_closeup', 'three_quarter',
               'upper_body', 'full_front', 'full_side', 'personality', 'portfolio'}
PHOTO_FIELDS = {
    'framing': ['unknown', 'face_closeup', 'head_shoulders', 'chest_up', 'torso_up', 'waist_up', 'three_quarter_length', 'near_full_body', 'full_body'],
    'angle': ['unknown', 'front', 'three_quarter_left', 'three_quarter_right', 'profile_left', 'profile_right', 'back'],
    'pose': ['unknown', 'standing', 'seated', 'crouching', 'moving'],
    'expression': ['unknown', 'neutral', 'smiling', 'serious', 'other'],
}


class StateLease:
    """One server per state directory, including servers on different ports."""
    def __init__(self, directory):
        Path(directory).mkdir(parents=True, exist_ok=True)
        self.file = open(Path(directory) / '.server.lock', 'a+b')
        self.file.seek(0, 2)
        if self.file.tell() == 0:
            self.file.write(b'0')
            self.file.flush()
        self.file.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.file.close()
            raise RuntimeError('Another application server owns this state folder. Close that server before starting another.')

    def close(self):
        self.file.close()


def asset_fingerprint(asset):
    # Ranking affects future selection, not the content of an existing approved attachment.
    return digest({k: v for k, v in asset.items() if k not in ('rating', 'favorite_rank', 'updated_at')})


def favorite_order(asset):
    return (asset.get('favorite_rank') or 1000000, -asset.get('rating', 0), asset['name'])


def available_views(asset):
    """Derive application roles from user-entered facts, never from appearance guesses."""
    roles = set(asset.get('views', []))
    frame, angle, expression = asset.get('framing'), asset.get('angle'), asset.get('expression')
    close = frame in ('face_closeup', 'head_shoulders')
    if close and angle == 'front':
        if expression == 'smiling':
            roles.add('closeup_smile')
        elif expression == 'neutral':
            roles.add('closeup_neutral')
    if close and angle in ('profile_left', 'profile_right'):
        roles.add('profile_closeup')
    if frame in ('chest_up', 'torso_up', 'waist_up'):
        roles.add('upper_body')
    if frame == 'full_body' and angle == 'front':
        roles.add('full_front')
    if frame == 'full_body' and angle in ('profile_left', 'profile_right'):
        roles.add('full_side')
    if angle in ('three_quarter_left', 'three_quarter_right'):
        roles.add('three_quarter')
    return roles


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def atomic_write(path, content):
    path = Path(path)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode='wb', dir=path.parent, prefix=path.stem + '-', suffix='.tmp', delete=False) as f:
            tmp = Path(f.name)
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        for attempt in range(8):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if attempt == 7:
                    raise
                time.sleep(min(.04 * 2 ** attempt, .6))
    finally:
        if tmp and tmp.exists():
            tmp.unlink(missing_ok=True)


def blank(value):
    return not value or 'TO FILL' in str(value) or str(value).lower().startswith(('confirm which', 'supply numeric'))


def parse_intake(path=INTAKE):
    """Preserve user's words and confirmation columns; never infer identities from images."""
    path = Path(path)
    text = path.read_text(encoding='utf-8-sig')
    sections, heading, rows = {}, '', []
    for line in text.splitlines():
        if line.startswith('## '):
            heading = line[3:]
            sections[heading] = []
        if line.startswith('|'):
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            if len(cells) >= 2 and not re.fullmatch(r'[- :]+', cells[0]):
                if cells[0] not in ('Field', 'Requested view'):
                    sections.setdefault(heading, []).append(cells)
                    rows.append(cells)
    answers = {}
    for cells in rows:
        if cells[0] in [x[0] for x in sections.get('Photos for selection', [])]:
            continue
        answers[cells[0]] = cells[1] if not blank(cells[1]) else ''
    measurements = {}
    for cells in sections.get('Measurements and sizes', []):
        if len(cells) >= 3:
            confirmed = cells[2].lower() == 'confirm'
            value = cells[1] if confirmed else ('' if blank(cells[2]) else cells[2])
            measurements[cells[0]] = {'reported': cells[1], 'value': value, 'confirmed': confirmed}
    prose = {}
    for match in re.finditer(r'\*\*([^\n]+):\*\*\s*\n(.*?)(?=\n\*\*|\n## |\Z)', text, re.S):
        value = match[2].strip()
        prose[match[1]] = '' if blank(value) else value
    def a(prefix):
        return next((v for k, v in answers.items() if k.startswith(prefix)), '')
    def metric(prefix):
        val = next((v['value'] for k, v in measurements.items() if k.startswith(prefix)), '')
        m = re.match(r'([\d.]+)\s*cm', val)
        return m[1] if m else ''
    full = a('Full legal name').split()
    normalized = {
        'first_name': full[0] if full else '', 'last_name': full[-1] if len(full) > 1 else '',
        'full_name': a('Full legal name'), 'email': a('Application email'), 'phone': a('Phone with'),
        'dob': a('Date of birth'), 'city': a('City'), 'province': a('Province'),
        'country': a('Country of residence'), 'postal_code': a('Postal code'),
        'address': a('Street address'), 'gender': a('Gender /'), 'hair': a('Current hair colour'),
        'eyes': a('Eye colour'), 'instagram': a('Instagram'),
        'portfolio_url': a('Existing public portfolio URL'),
        'height_cm': metric('Height'), 'chest_cm': metric('Chest'),
        'waist_cm': metric('Natural waist'), 'hips_cm': metric('Hips /'),
        'shoe_us_men': '',
        'intro': prose.get('Short introduction (about 2–4 sentences)', ''),
        'experience': prose.get('Modeling experience, paid work, runway, campaigns, publications and dates', ''),
    }
    shoe = measurements.get('Shoe size and system', {}).get('value', '')
    match = re.fullmatch(r"US men(?:'s)?\s+(\d+(?:\.\d+)?)", shoe, re.I)
    if match:
        normalized['shoe_us_men'] = match[1]
    return {'source_hash': file_hash(path), 'imported_at': now(), 'answers': answers,
            'measurements': measurements, 'prose': prose, 'normalized': normalized,
            'missing': [k for k, v in normalized.items() if not v], 'editor_fields': intake_fields(text)}


def intake_fields(text):
    """Source-addressed fields let the UI edit all applicant facts without duplicating storage."""
    result, section = [], ''
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.startswith('## '):
            section = line[3:]
        if section == 'Photos for selection':
            continue
        if line.startswith('|'):
            cells = [v.strip() for v in line.strip().strip('|').split('|')]
            if len(cells) not in (2, 3) or cells[0] == 'Field' or re.fullmatch(r'[- :]+', cells[0]):
                continue
            for col in range(1, len(cells)):
                result.append({'id': f'table:{index}:{col}', 'label': cells[0] + (' · reported measurement' if col == 1 and len(cells) == 3 else ' · confirmation / replacement' if col == 2 else ''),
                               'section': section, 'kind': 'text', 'value': cells[col]})
    for m in re.finditer(r'\*\*([^\n]+):\*\*\s*\n(.*?)(?=\n\*\*|\n## |\Z)', text, re.S):
        result.append({'id': 'prose:' + m[1], 'label': m[1], 'section': 'Experience and approved wording',
                       'kind': 'textarea', 'value': m[2].strip()})
    inline = [('measurement_date', 'Measurement date'), ('confirmed_by', 'Confirmed by'),
              ('photo_folder', 'Confirm this folder'), ('other_photo_folders', 'Add other approved source folders'),
              ('photos_taken_on', 'Photos taken on'), ('current_appearance', 'Photos still match current appearance'),
              ('resize_permission', 'Permission to make local resized/compressed copies for required limits'),
              ('crop_constraints', 'Cropping constraints or excluded images'),
              ('image_rights', 'Ownership/photographer permission to use these images for applications')]
    for key, label in inline:
        m = re.search(re.escape(label) + r': \*\*(.*?)\*\*', text)
        if m:
            result.append({'id': 'inline:' + key, 'label': label,
                           'section': 'Measurements and sizes' if key in ('measurement_date', 'confirmed_by') else 'Photo dates and permissions',
                           'kind': 'text', 'value': m[1]})
    # Consent preferences are applicant choices too; preserve surrounding Markdown wording.
    for index, line in enumerate(lines):
        if line.startswith('- ') and ': ' in line:
            key, value = line[2:].split(': ', 1)
            if 'Consent and final review preferences' in text[:text.find(line)]:
                result.append({'id': f'bullet:{index}', 'label': key, 'section': 'Consent and final review preferences', 'kind': 'textarea', 'value': value})
    return result


class Store:
    def __init__(self, directory=PRIVATE, intake_path=INTAKE):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory / 'state.json'
        self.intake = Path(intake_path)
        self.lock = threading.RLock()
        self.data = json.loads(self.path.read_text('utf-8')) if self.path.exists() else {
            'version': 1, 'assets': {}, 'packages': {}, 'events': [], 'inspections': {}, 'runs': []}
        self._persisted = copy.deepcopy(self.data)
        for asset in self.data['assets'].values():
            for key in PHOTO_FIELDS:
                asset.setdefault(key, 'unknown')
            asset.setdefault('outfit', '')
            asset.setdefault('rating', 0)
            asset.setdefault('favorite_rank', None)
        # A previous in-flight request may already have reached a site.
        for p in self.data['packages'].values():
            if p.get('status') in ('running', 'submitting'):
                p['status'] = 'uncertain'
                p['result'] = 'Previous process ended during this attempt. Reconcile before another attempt.'
        self.save()

    def save(self):
        with self.lock:
            tmp = None
            try:
                self.data['saved_at'] = now()
                self.data['revision'] = self.data.get('revision', 0) + 1
                # Close/fsync the unique file before Windows atomic replacement.
                with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.directory,
                                                 prefix='state-', suffix='.tmp', delete=False) as f:
                    tmp = Path(f.name)
                    json.dump(self.data, f, indent=2, ensure_ascii=False)
                    f.flush()
                    os.fsync(f.fileno())
                for attempt in range(8):
                    try:
                        os.replace(tmp, self.path)
                        break
                    except PermissionError:
                        if attempt == 7:
                            raise
                        time.sleep(min(.04 * 2 ** attempt, .6))
                self._persisted = copy.deepcopy(self.data)
            except Exception:
                # Failed writes must never leave phantom approvals or photo edits in memory.
                self.data = copy.deepcopy(self._persisted)
                raise
            finally:
                if tmp is not None and tmp.exists():
                    try:
                        tmp.unlink()
                    except OSError:
                        pass

    def event(self, message, package_id=None):
        with self.lock:
            self.data['events'].append({'time': now(), 'message': message, 'package_id': package_id})
            self.data['events'] = self.data['events'][-1500:]
            self.save()

    def catalogue(self):
        from PIL import Image, ImageOps
        intake = self.intake.read_text('utf-8-sig')
        declared = {}
        for line in intake.splitlines():
            if not line.startswith('|'):
                continue
            c = [x.strip() for x in line.strip().strip('|').split('|')]
            if len(c) != 5:
                continue
            for name in re.findall(r'DIE_\d+\.JPG', c[1], re.I):
                declared.setdefault(name.lower(), []).append({'view': c[0], 'lighting': c[2], 'editing': c[3], 'approval': c[4]})
        thumbdir = self.directory / 'thumbs'
        thumbdir.mkdir(exist_ok=True)
        with self.lock:
            for path in sorted(PHOTOS.rglob('*')):
                if path.suffix.lower() not in ('.jpg', '.jpeg', '.png'):
                    continue
                relative = path.relative_to(PHOTOS).as_posix()
                asset_id = hashlib.sha256(relative.encode()).hexdigest()[:16]
                sha = file_hash(path)
                old = self.data['assets'].get(asset_id)
                with Image.open(path) as im:
                    im = ImageOps.exif_transpose(im)
                    width, height = im.size
                    im.thumbnail((420, 420))
                    im.convert('RGB').save(thumbdir / f'{asset_id}.jpg', quality=82)
                declarations = declared.get(path.name.lower(), [])
                asset = {'id': asset_id, 'path': str(path.resolve()), 'name': relative, 'sha256': sha,
                         'bytes': path.stat().st_size, 'width': width, 'height': height,
                         'declarations': declarations, 'views': [], 'lighting': 'unknown',
                         'editing': 'unknown', 'approved': False, 'notes': '', 'outfit': '',
                         'rating': 0, 'favorite_rank': None, **{k: 'unknown' for k in PHOTO_FIELDS}}
                if old and old.get('sha256') == sha:
                    for key in ('views', 'lighting', 'editing', 'approved', 'notes', 'outfit', 'rating', 'favorite_rank', *PHOTO_FIELDS):
                        asset[key] = old.get(key, asset[key])
                    if 'visual_analysis' in old:
                        asset['visual_analysis'] = old['visual_analysis']
                self.data['assets'][asset_id] = asset
            self.data['profile'] = parse_intake(self.intake)
            self.save()

    def update_profile(self, expected_hash, changes):
        """Keep the Markdown intake as the only applicant source, with conflict/rollback protection."""
        with self.lock:
            if any(p['mode'] == 'live' and p['status'] in ('running', 'submitting') for p in self.data['packages'].values()):
                raise ValueError('Finish or stop the live browser task before changing applicant information')
            old = self.intake.read_bytes()
            if hashlib.sha256(old).hexdigest() != expected_hash:
                raise ValueError('The intake changed since this editor opened. Refresh the intake before editing again; your edits remain in this tab.')
            text = old.decode('utf-8-sig')
            definitions = {f['id']: f for f in intake_fields(text)}
            if not isinstance(changes, dict) or not set(changes) <= set(definitions):
                raise ValueError('Unknown applicant field; refresh the editor')
            if any(not isinstance(v, str) or len(v) > 12000 for v in changes.values()):
                raise ValueError('Applicant answers must be text with at most 12,000 characters each')
            lines = text.splitlines()
            for fid, value in changes.items():
                if fid.startswith('table:'):
                    _, index, col = fid.split(':')
                    if '\n' in value or '|' in value:
                        raise ValueError('Use a single line without a pipe character for table values')
                    label = definitions[fid]['label']
                    if label.startswith('Date of birth') and not blank(value):
                        from datetime import date
                        birth = date.fromisoformat(value)
                        if birth > date.today():
                            raise ValueError('Birth date cannot be in the future')
                    if label.startswith('Application email') and value and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', value):
                        raise ValueError('Enter a valid application email')
                    cells = [v.strip() for v in lines[int(index)].strip().strip('|').split('|')]
                    cells[int(col)] = value.strip()
                    lines[int(index)] = '| ' + ' | '.join(cells) + ' |'
                elif fid.startswith('bullet:'):
                    if '\n' in value:
                        raise ValueError('Keep each consent preference on one line')
                    index = int(fid.split(':')[1])
                    prefix = lines[index].split(': ', 1)[0]
                    lines[index] = prefix + ': ' + value
            updated = '\n'.join(lines) + '\n'
            for fid, value in changes.items():
                if fid.startswith('prose:'):
                    label = fid[len('prose:'):]
                    pattern = r'(\*\*' + re.escape(label) + r':\*\*\s*\n)(.*?)(?=\n\*\*|\n## |\Z)'
                    updated, count = re.subn(pattern, lambda m: m[1] + value.strip() + '\n', updated, flags=re.S)
                    if count != 1:
                        raise ValueError('Could not locate prose answer; refresh the editor')
                elif fid.startswith('inline:'):
                    label = definitions[fid]['label']
                    if '\n' in value or '**' in value:
                        raise ValueError('Use a single plain-text line for measurement metadata')
                    updated = re.sub(re.escape(label) + r': \*\*(.*?)\*\*', lambda m: label + ': **' + value + '**', updated)
            backup = self.directory / 'profile-backups'
            backup.mkdir(exist_ok=True)
            atomic_write(backup / (expected_hash + '.md'), old)
            if file_hash(self.intake) != expected_hash:
                raise ValueError('The source file changed during this save. Refresh before trying again.')
            atomic_write(self.intake, updated.encode('utf-8'))
            try:
                self.data['profile'] = parse_intake(self.intake)
                for p in self.data['packages'].values():
                    if p['mode'] == 'live' and p['status'] == 'approved':
                        p['status'] = 'needs_review'
                        p.pop('approved_hash', None)
                        p['result'] = 'Applicant information changed. Prepare and approve a fresh package.'
                self.data['events'].append({'time': now(), 'message': 'Applicant information saved through dashboard; existing packages require current-profile review.', 'package_id': None})
                self.save()
            except Exception:
                atomic_write(self.intake, old)
                raise
            return self.data['profile']

    def asset_update(self, asset_id, values):
        with self.lock:
            asset = self.data['assets'][asset_id]
            views = values.get('views', [])
            if not isinstance(views, list) or not set(views) <= PHOTO_VIEWS:
                raise ValueError('Unknown photo view')
            if values.get('lighting') not in ('unknown', 'daylight', 'studio', 'mixed'):
                raise ValueError('Choose actual lighting')
            if values.get('editing') not in ('unknown', 'none', 'basic_colour', 'retouched'):
                raise ValueError('Choose editing history')
            for key, options in PHOTO_FIELDS.items():
                if values.get(key, 'unknown') not in options:
                    raise ValueError('Unknown photo ' + key)
            rating = int(values.get('rating', asset.get('rating', 0)))
            rank = values.get('favorite_rank', asset.get('favorite_rank'))
            rank = int(rank) if rank not in (None, '') else None
            if not 0 <= rating <= 5 or (rank is not None and not 1 <= rank <= 9999):
                raise ValueError('Stars must be 0–5; favourite rank must be 1–9999 or empty')
            asset.update({k: values[k] for k in ('views', 'lighting', 'editing', 'approved', 'notes')})
            asset.update({k: values.get(k, asset.get(k, 'unknown')) for k in PHOTO_FIELDS})
            asset.update(rating=rating, favorite_rank=rank, outfit=str(values.get('outfit', asset.get('outfit', '')))[:120])
            if 'visual_analysis' in values:
                analysis = values['visual_analysis']
                if not isinstance(analysis, dict) or analysis.get('reviewed_sha256') != asset['sha256']:
                    raise ValueError('Visual analysis must refer to the current image bytes')
                asset['visual_analysis'] = analysis
            self.save()

    def classify_asset(self, asset_id, classification):
        allowed = {'framing', 'angle', 'pose', 'expression', 'outfit', 'views', 'visual_analysis'}
        if not isinstance(classification, dict) or not set(classification) <= allowed:
            raise ValueError('Classification may only update visible photo categories and analysis')
        with self.lock:
            asset = self.data['assets'][asset_id]
            if file_hash(asset['path']) != asset['sha256']:
                raise ValueError('Image bytes changed. Refresh and visually review the current image first.')
            values = {k: asset[k] for k in ('views', 'lighting', 'editing', 'approved', 'notes')}
            values.update(classification)
            self.asset_update(asset_id, values)

    def package_hash(self, p):
        content = {k: p[k] for k in ('agency_id', 'agency_name', 'url', 'mode', 'steps', 'schema',
                                    'schema_hash', 'policy', 'policy_hash', 'profile_hash', 'requirements', 'assets')}
        if 'risk_acceptance' in p:
            content['risk_acceptance'] = p['risk_acceptance']
        if 'asset_snapshot' in p:
            content['asset_snapshot'] = p['asset_snapshot']
        return digest(content)

    def freeze_assets(self, p):
        import shutil
        p['asset_snapshot'] = {}
        for aid in p['assets']:
            a = self.data['assets'][aid]
            target = self.directory / 'packages' / p['id'] / aid / Path(a['path']).name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(a['path'], target)
            if file_hash(target) != a['sha256']:
                raise ValueError('Image changed while preparing the package')
            p['asset_snapshot'][aid] = {k: a[k] for k in ('id', 'name', 'sha256', 'bytes')}
            p['asset_snapshot'][aid]['frozen_path'] = str(target)

    def validate_package(self, p):
        issues = []
        if p['mode'] == 'live' and file_hash(self.intake) != p['profile_hash']:
            issues.append('Intake changed. Prepare a new package.')
        for step in p['steps']:
            if step.get('required') and (step.get('value') is None or step.get('value') == ''):
                issues.append(f"Missing answer: {step['label']}")
            if step.get('required') and step.get('action') == 'check' and step.get('value') is not True:
                issues.append(f"Required choice not accepted: {step['label']}")
            if step.get('action') == 'file' and step.get('value'):
                asset = self.data['assets'].get(step['value'])
                req = step.get('photo_rule', {})
                if not asset:
                    issues.append('Unknown asset')
                    continue
                if not Path(asset['path']).is_file() or file_hash(asset['path']) != asset['sha256']:
                    issues.append(f"Photo changed/missing: {asset['name']}")
                if p['mode'] == 'live':
                    if asset.get('fixture'):
                        issues.append('Synthetic attachments cannot be used in live applications')
                    if not asset['approved']:
                        issues.append(f"Photo needs approval: {asset['name']}")
                    if req.get('view') and req['view'] not in available_views(asset):
                        issues.append(f"Wrong photo view: {step['label']}")
                    if req.get('daylight') and asset['lighting'] != 'daylight':
                        warning = f"Daylight required: {step['label']} ({asset['name']})"
                        if warning not in p.get('risk_acceptance', []):
                            issues.append(warning)
                    if req.get('unedited') and asset['editing'] != 'none':
                        issues.append(f"Unedited photo required: {step['label']}")
                    if asset['bytes'] >= req.get('max_bytes', 1000000000):
                        issues.append(f"Photo too large: {step['label']}")
                    extensions = SUTHERLAND_EXTENSIONS if p['agency_id'] == 'sutherland' else ('.jpg', '.jpeg', '.png', '.gif', '.bmp')
                    if Path(asset['path']).suffix.lower() not in extensions:
                        issues.append(f"Unsupported photo format: {step['label']}")
        if p['mode'] == 'live':
            if p['agency_id'] == 'sutherland':
                issues.extend(sutherland_answer_issues(p))
                model_choice = next((s for s in p['steps'] if s['label'] == 'Apply as a model'), None)
                creator_choice = next((s for s in p['steps'] if s['label'] == 'Apply as a creator'), None)
                if not model_choice or model_choice['value'] is not True or (creator_choice and creator_choice['value'] is True):
                    issues.append('Select the modeling division only for this pilot.')
            count = len([s for s in p['steps'] if s['action'] == 'file' and s.get('value')])
            required_count = {'sutherland': 2, 'm-models': 3}.get(p['agency_id'], 0)
            if count < required_count:
                issues.append(f'Pilot requires a complete photo set ({required_count} slots).')
        for asset_id, expected in p['assets'].items():
            a = self.data['assets'].get(asset_id)
            if not a or (asset_fingerprint(a) != expected and digest(a) != expected):
                issues.append('Photo facts/approval changed since this preview. Prepare a new package.')
        for snapshot in p.get('asset_snapshot', {}).values():
            path = Path(snapshot['frozen_path'])
            if not path.is_file() or file_hash(path) != snapshot['sha256']:
                issues.append('Frozen attachment is missing or changed. Prepare a new package.')
        return sorted(set(issues))

    def accept_photo_risk(self, package_id, expected_hash):
        """Acknowledge exact daylight mismatches; retain all other validation gates."""
        with self.lock:
            p = self.data['packages'][package_id]
            if p['mode'] != 'live' or p['status'] != 'prepared' or self.package_hash(p) != expected_hash:
                raise ValueError('Review the current prepared package before accepting photo risk')
            warnings = []
            for step in p['steps']:
                if step['action'] == 'file' and step.get('value') and step.get('photo_rule', {}).get('daylight'):
                    a = self.data['assets'][step['value']]
                    if a['lighting'] != 'daylight':
                        warnings.append(f"Daylight required: {step['label']} ({a['name']})")
            if not warnings:
                raise ValueError('No daylight mismatch in this package')
            p['risk_acceptance'] = warnings
            p['risk_accepted_at'] = now()
            self.data['events'].append({'time': now(), 'message': 'Applicant accepted daylight photo mismatch for local package review.', 'package_id': package_id})
            self.save()
            return warnings

    def approve(self, ids, hashes):
        with self.lock:
            if not ids or len(ids) != len(set(ids)):
                raise ValueError('Select a nonempty batch with unique packages')
            packages = [self.data['packages'][i] for i in ids]
            agencies = [p['agency_id'] for p in packages]
            if len(agencies) != len(set(agencies)):
                raise ValueError('Only one package per agency per batch')
            for p in packages:
                if p['status'] not in ('prepared', 'approved'):
                    raise ValueError('Package is not available for approval')
                if hashes.get(p['id']) != self.package_hash(p):
                    raise ValueError('Preview changed. Review it again.')
                problems = self.validate_package(p)
                if problems:
                    raise ValueError('; '.join(problems))
                if any(other['id'] != p['id'] and other['agency_id'] == p['agency_id'] and
                       other['status'] in ('running', 'submitting', 'submitted', 'uncertain')
                       for other in self.data['packages'].values()):
                    raise ValueError('Existing completed or uncertain agency attempt needs reconciliation')
            for p in packages:
                p.update(status='approved', approved_hash=self.package_hash(p), approved_at=now())
            self.data['events'].append({'time': now(), 'message': f'Approved batch of {len(ids)} exact package(s).', 'package_id': None})
            self.save()

    def export(self, base='http://127.0.0.1:8787'):
        import csv
        out = self.directory / 'progress.csv'
        with self.lock, out.open('w', encoding='utf-8-sig', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['package', 'agency', 'mode', 'status', 'created', 'result', 'package_link', 'approved_at', 'finished_at'])
            for p in self.data['packages'].values():
                vals = [p['id'], p['agency_name'], p['mode'], p['status'], p['created_at'], p.get('result', ''),
                        base + '/package/' + p['id'], p.get('approved_at', ''), p.get('finished_at', '')]
                writer.writerow(["'" + str(v) if str(v).lstrip().startswith(('=', '+', '-', '@')) else v for v in vals])
        return out
