"""One browser thread. Inspection never fills fields; execution needs exact approval."""
import copy
import json
import queue
import re
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import urlparse

from core import digest, now, file_hash, INTAKE, asset_fingerprint
from receipts import submit_once, FormValidationRejected
from sutherland import REQUIRED as SUTHERLAND_REQUIRED, PARENT_EMAIL_ISSUE, VERIFICATION_WIDGET

AGENCIES = {
    'sutherland': {'name': 'Sutherland Models', 'url': 'https://www.sutherlandmodels.com/apply/',
                   'scope': 'form:has(input[name="firstname"])',
                   'requirements': 'Two fresh natural-daylight photos: smiling close-up and full length in fitted clothing. Use JPG/JPEG, PNG or GIF under 10 MB. Men 6 ft–6 ft 3 in. ' + PARENT_EMAIL_ISSUE,
                   'photo_views': ['closeup_smile', 'full_front'], 'daylight': True, 'max_bytes': 10000000},
    'm-models': {'name': 'M Models & Talent', 'url': 'https://mmodels.ca/become-a-model',
                 'scope': 'form:has(input[name="full_name"])',
                 'requirements': 'Read current page during inspection. Previously showed three image slots and accepted current nonprofessional photos. Confirm slot views and terms before preparation.',
                 'photo_views': [], 'daylight': False, 'max_bytes': 10000000},
    'captivatex': {'name': 'CaptivateX', 'url': 'https://captivatexmodel.com/#/apply',
                  'scope': 'article[data-page="apply"] form[data-subject="New model application"]',
                  'requirements': 'Modeling application with an introduction and portfolio or Instagram link. No photo uploads.',
                  'photo_views': [], 'daylight': False, 'max_bytes': 10000000},
}

SCHEMA_JS = r'''root => {
 const clean = s => (s || '').replace(/\s+/g,' ').trim();
 const els = [...root.querySelectorAll('input,select,textarea')]
   .filter(e => !['hidden','submit','button','reset','search'].includes(e.type) && !/captcha/i.test(e.name));
 return els.map((e,i) => ({index:i, tag:e.tagName.toLowerCase(), type:e.type || '',
   name:e.name || '', id:e.id || '', required:!!e.required,
   label:e.type==='file' ? (e.name||e.id) : clean([...(e.labels||[])].map(l=>l.textContent).join(' ') || e.getAttribute('aria-label') || e.placeholder || e.name || e.id),
   options:e.tagName==='SELECT' ? [...e.options].map(o=>({value:o.value,label:clean(o.textContent)})) : [],
   choice:['radio','checkbox'].includes(e.type)? e.value : '',
   accept:e.accept || '', multiple:!!e.multiple,
   disabled:!!e.disabled,
   visible:!!(e.offsetWidth || e.offsetHeight || e.getClientRects().length)
 }));
}'''
POLICY_JS = r'''() => {const b=document.body.cloneNode(true);
 b.querySelectorAll('script,style,noscript,header,footer,nav').forEach(e=>e.remove());
 return b.textContent.replace(/\s+/g,' ').trim().slice(0,35000);}'''


def signature(schema):
    return digest([{k: v for k, v in f.items() if k not in ('visible', 'review_required')} for f in schema])


def controls(page, scope='form'):
    root = page.locator(scope)
    if root.count() != 1:
        raise ValueError('Application form is missing or ambiguous; requires a checked adapter')
    return root.evaluate(SCHEMA_JS)


def locator(page, index, scope='form'):
    return page.locator(scope).locator('input:not([type=hidden]):not([type=submit]):not([type=button]):not([type=reset]):not([type=search]):not([name*="captcha"]),select,textarea:not([name*="captcha"])').nth(index)


def guess(field, profile, agency_id=None, source=None):
    """Only direct semantic matches. Ambiguous dates, size systems, consents stay empty."""
    label = re.sub(r'[^a-z0-9]+', ' ', field['label'].lower()).strip()
    mappings = {'first name': 'first_name', 'last name': 'last_name', 'full name': 'full_name',
                'email': 'email', 'e mail': 'email', 'email address': 'email', 'phone': 'phone',
                'cell phone': 'phone', 'phone number': 'phone', 'mobile': 'phone', 'city': 'city',
                'postal code': 'postal_code', 'zip code': 'postal_code', 'instagram': 'instagram',
                'date of birth': 'dob', 'birthdate': 'dob', 'country': 'country',
                'state province': 'province', 'height cm': 'height_cm', 'chest cm': 'chest_cm',
                'waist cm': 'waist_cm', 'hips cm': 'hips_cm'}
    key = mappings.get(label.rstrip(' *'))
    value = profile.get(key, '')
    source = source or {}
    answers = source.get('answers', {})
    def answer(prefix):
        return next((v for k, v in answers.items() if k.startswith(prefix)), '')
    name = field['name']
    direct = {'firstname': 'first_name', 'lastname': 'last_name', 'full_name': 'full_name', 'email': 'email',
              'phone_number': 'phone', 'postcode': 'postal_code', 'gender': 'gender',
              'hair_color': 'hair', 'eye_color': 'eyes', 'comments': 'intro',
              'Full name': 'full_name', 'About you': 'intro'}
    if name in direct:
        value = profile.get(direct[name], '')
    if name in ('heareaboutus', 'referral_source'):
        value = answer('How you heard')
    if agency_id == 'sutherland':
        if name in ('day', 'month', 'year') and re.fullmatch(r'\d{4}-\d{2}-\d{2}', profile.get('dob', '')):
            y, m, d = profile['dob'].split('-')
            value = str(int({'day': d, 'month': m, 'year': y}[name]))
        if name == 'height':
            value = next((o['value'] for o in field['options'] if o['label'].startswith(str(int(float(profile['height_cm']))) + 'cm /')), '') if profile.get('height_cm') else ''
        if name == 'apply_as[]':
            return 'model' in field['label'].lower()
    if agency_id == 'm-models':
        if name == 'age' and profile.get('dob'):
            from datetime import date
            dob, today = date.fromisoformat(profile['dob']), date.today()
            value = str(today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day)))
        if name in ('height', 'chest', 'waist', 'hips'):
            value = profile.get({'height': 'height_cm', 'chest': 'chest_cm', 'waist': 'waist_cm', 'hips': 'hips_cm'}[name], '')
            if value:
                value += ' cm'
        if name == 'shoe_size' and profile.get('shoe_us_men'):
            value = profile['shoe_us_men'] + " US men's"
    if agency_id == 'captivatex':
        if name == 'City / Province':
            value = ', '.join(filter(None, [profile.get('city'), profile.get('province')]))
        if name == 'Portfolio link':
            value = profile.get('portfolio_url', '')
            if not value and profile.get('instagram', '').startswith('@'):
                value = 'https://www.instagram.com/' + profile['instagram'][1:] + '/'
    if field['type'] == 'date' and key != 'dob':
        value = ''
    if field['type'] == 'radio' and name == 'gender':
        return profile.get('gender', '').lower() == field['choice'].lower()
    if field['type'] in ('checkbox', 'radio', 'file'):
        return None
    if field['options']:
        match = next((o['value'] for o in field['options'] if o['label'].lower() == str(value).lower() or o['value'] == str(value)), '')
        return match
    return value


class Worker:
    def __init__(self, store, base):
        self.store, self.base = store, base
        self.queue = queue.Queue()
        self.lock = threading.RLock()
        self.status = {'state': 'idle', 'action': 'Ready', 'package_id': None}
        self.paused = threading.Event()
        self.user_intervened = threading.Event()
        self.stopped = threading.Event()
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()

    def report(self, **kwargs):
        with self.lock:
            self.status.update(kwargs)

    def enqueue(self, kind, value):
        with self.lock:
            if self.status['state'] not in ('idle', 'finished', 'error', 'stopped', 'needs_review'):
                raise ValueError('Browser is busy. Finish or stop the current task.')
            self.stopped.clear()
            self.paused.clear()
            self.user_intervened.clear()
            self.report(state='queued', action=kind)
            self.queue.put((kind, value))

    def control(self, action):
        if action in ('pause', 'takeover'):
            if action == 'takeover':
                self.user_intervened.set()
            self.paused.set()
            if self.status['state'] != 'paused':
                self.report(action='Pause requested; waiting for current action to finish')
        elif action == 'resume':
            self.paused.clear()
        elif action == 'stop':
            self.stopped.set()
            self.paused.clear()
        else:
            raise ValueError('Unknown control')

    def gate(self, page=None, waiting_action=None):
        if self.stopped.is_set():
            raise InterruptedError('Stopped by user')
        waited = self.paused.is_set()
        if waited:
            self.report(state='paused', action=waiting_action or 'Paused by operator. Choose Resume or Stop.')
        while self.paused.is_set() and not self.stopped.is_set():
            if page is None:
                self.stopped.wait(.15)
            else:
                # Pump Playwright events while the operator interacts with the window.
                page.wait_for_timeout(150)
        if self.stopped.is_set():
            raise InterruptedError('Stopped by user')
        self.report(state='running')
        return waited

    def wait_for_verification(self, page, submit, widget, p):
        if submit.is_enabled():
            return
        if widget.count() != 1 or not widget.is_visible():
            raise ValueError('Submit is disabled and the form’s human verification widget is unavailable.')
        widget.scroll_into_view_if_needed()
        self.store.event('Waiting for operator to complete form verification before submission.', p['id'])
        self.paused.set()
        self.gate(page, f'{len(p["steps"])} field actions complete. Complete verification in the form, then click Resume here. Do not click the form’s Submit button.')

    def verify_answers(self, page, p, scope, baseline):
        with self.store.lock:
            problems = self.store.validate_package(p)
        if problems:
            raise ValueError('; '.join(problems))
        if signature(controls(page, scope)) != baseline:
            raise ValueError('Form changed before submission')
        for step in p['steps']:
            loc = locator(page, step['index'], scope)
            if step['action'] in ('fill', 'select') and loc.input_value() != str(step['value']):
                raise ValueError('Entered value differs from reviewed answer: ' + step['label'])
            if step['action'] == 'check' and loc.is_checked() != bool(step['value']):
                raise ValueError('Consent/choice differs from reviewed package')
            if step['action'] == 'file':
                a = self.store.data['assets'][step['value']]
                files = loc.evaluate('(el)=>[...el.files].map(f=>({name:f.name,size:f.size}))')
                if files != [{'name': Path(a['path']).name, 'size': a['bytes']}]:
                    raise ValueError('Attached file differs from reviewed package')
        invalid = page.locator(scope).locator('input:invalid,select:invalid,textarea:invalid')
        if invalid.count():
            invalid_names = invalid.evaluate_all("els => els.map(e => e.labels?.[0]?.innerText || e.name || e.id).filter(Boolean)")
            raise ValueError('Form reports missing/invalid fields: ' + (', '.join(invalid_names) or 'check required controls'))

    def launch(self, pw):
        failures = []
        for channel in ('chrome', 'msedge', None):
            try:
                return pw.chromium.launch(headless=False, channel=channel, slow_mo=180,
                                          args=['--window-size=1100,950'])
            except Exception as e:
                failures.append(str(e).splitlines()[0])
        raise RuntimeError('No browser available. Install Chrome/Edge or run playwright install chromium. ' + '; '.join(failures))

    def loop(self):
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            inspection_browser = None
            while True:
                kind, value = self.queue.get()
                try:
                    self.gate()
                    self.report(state='running', action='Opening visible browser')
                    if kind == 'inspect':
                        if inspection_browser is None or not inspection_browser.is_connected():
                            inspection_browser = self.launch(pw)
                        self.inspect(inspection_browser, value)
                    else:
                        halted = False
                        for pid in value:
                            self.gate()
                            # Own this window only. Other inspections, exceptions and
                            # the user's dashboard are not closed by a successful run.
                            browser = self.launch(pw)
                            self.user_intervened.clear()  # A takeover in a previous window is not a manual send here.
                            if not self.execute(browser, pid):
                                halted = True
                                break
                            if browser.is_connected():
                                browser.close()
                        if halted:
                            continue  # execute published the terminal state; don't overwrite a newly queued task.
                    if self.stopped.is_set():
                        self.report(state='stopped', action='Stopped; review the last package in History')
                    else:
                        self.report(state='finished', action='Task finished; review history and any exceptions')
                except InterruptedError:
                    self.report(state='stopped', action='Stopped before next action')
                except Exception as e:
                    self.store.event('Browser exception: ' + str(e)[:600])
                    self.report(state='error', action=str(e)[:600])
                finally:
                    self.queue.task_done()

    def inspect(self, browser, aid):
        agency = AGENCIES[aid]
        context = browser.new_context(service_workers='block')
        page = context.new_page()
        page.set_default_timeout(10000)
        page.goto(agency['url'], wait_until='domcontentloaded', timeout=45000)
        page.wait_for_timeout(2200)
        if aid == 'captivatex':
            page.locator(agency['scope']).wait_for(state='visible')
        schema = controls(page, agency['scope'])
        if aid == 'sutherland':
            for f in schema:
                f['review_required'] = f['name'] in SUTHERLAND_REQUIRED
        policy = page.evaluate(POLICY_JS)
        with self.store.lock:
            self.store.data['inspections'][aid] = {
                'agency_id': aid, 'url': page.url, 'checked_at': now(), 'schema': schema,
                'schema_hash': signature(schema), 'policy': policy, 'policy_hash': digest(policy),
                'requirements': agency['requirements'],
                'limitations': 'Read-only inspection. No personal data entered. Conditional steps, third-party frames, delivery and acceptance are not verified.'}
            self.store.save()
        self.store.event('Read-only public form inspection saved for ' + agency['name'])
        self.report(action='Inspection saved. Check fields, options and policy in dashboard.')
        # Keep the public page visible; next task gets an isolated context.

    def prepare(self, aid, values, file_choices, consents_reviewed=False):
        if aid not in AGENCIES:
            raise ValueError('Unknown agency')
        with self.store.lock:
            inspection = copy.deepcopy(self.store.data['inspections'].get(aid))
            if not inspection:
                raise ValueError('Inspect the public form first')
            expected_host = urlparse(AGENCIES[aid]['url']).hostname
            if urlparse(inspection['url']).hostname != expected_host:
                raise ValueError('Unexpected redirect. Review the destination before supporting this route.')
            if not inspection['schema']:
                raise ValueError('No supported native controls found; needs a checked agency adapter.')
            if not consents_reviewed:
                raise ValueError('Review current requirements, file slots, checkbox meanings and policy first')
            steps, assets = [], {}
            photo_num = 0
            for f in inspection['schema']:
                if f['disabled']:
                    continue
                idx = str(f['index'])
                value = values.get(idx)
                action = 'select' if f['tag'] == 'select' else 'fill'
                required = f['required'] and f['type'] != 'radio'
                if aid == 'sutherland' and f['name'] in SUTHERLAND_REQUIRED:
                    required = True
                if f['type'] in ('checkbox', 'radio'):
                    action = 'check'
                    if value is None:
                        raise ValueError('Choose true or false explicitly for: ' + f['label'])
                if action == 'select' and not value and f['options'] and not any(o['value'] == '' for o in f['options']):
                    raise ValueError('Choose an explicit option for: ' + f['label'])
                rule = {}
                if f['type'] == 'file':
                    action = 'file'
                    value = file_choices.get(idx)
                    views = AGENCIES[aid]['photo_views']
                    rule = {'view': views[photo_num] if photo_num < len(views) else '',
                            'daylight': AGENCIES[aid]['daylight'], 'max_bytes': AGENCIES[aid]['max_bytes']}
                    photo_num += 1
                    if value:
                        a = self.store.data['assets'][value]
                        assets[value] = asset_fingerprint(a)
                if value is not None and value != '':
                    steps.append({'index': f['index'], 'label': f['label'], 'action': action,
                                  'value': value, 'required': required, 'photo_rule': rule})
                elif required:
                    steps.append({'index': f['index'], 'label': f['label'], 'action': action,
                                  'value': None, 'required': True, 'photo_rule': rule})
                elif action in ('fill', 'select'):
                    # Clear optional controls explicitly, so browser defaults cannot add unreviewed facts.
                    steps.append({'index': f['index'], 'label': f['label'], 'action': action,
                                  'value': '', 'required': False, 'photo_rule': rule})
            p = {'id': uuid.uuid4().hex[:12], 'agency_id': aid, 'agency_name': AGENCIES[aid]['name'],
                 'url': inspection['url'], 'mode': 'live', 'status': 'prepared', 'created_at': now(),
                 'schema': inspection['schema'], 'schema_hash': inspection['schema_hash'],
                 'policy': inspection['policy'], 'policy_hash': inspection['policy_hash'],
                 'requirements': inspection['requirements'], 'profile_hash': file_hash(self.store.intake),
                 'steps': steps, 'assets': assets, 'result': ''}
            self.store.freeze_assets(p)
            superseded = []
            for prior in self.store.data['packages'].values():
                if prior['mode'] == 'live' and prior['agency_id'] == aid and prior['status'] == 'prepared':
                    prior['status'] = 'superseded'
                    prior['result'] = 'Replaced by local package ' + p['id'] + '; no submission implied.'
                    superseded.append(prior['id'])
            p['supersedes'] = superseded
            self.store.data['packages'][p['id']] = p
            self.store.save()
            return p

    def demo(self, variant):
        if variant not in ('basic', 'conditional', 'uncertain', 'verification'):
            raise ValueError('Unknown example')
        from PIL import Image
        fixture_path = self.store.directory / 'synthetic-example.png'
        if not fixture_path.exists():
            Image.new('RGB', (32, 32), (40, 110, 80)).save(fixture_path)
        fixture_id = 'synthetic-example'
        fixture = {'id': fixture_id, 'path': str(fixture_path), 'name': 'Synthetic local attachment',
                   'sha256': file_hash(fixture_path), 'bytes': fixture_path.stat().st_size,
                   'width': 32, 'height': 32, 'fixture': True, 'views': [], 'approved': False,
                   'lighting': 'unknown', 'editing': 'unknown', 'notes': '', 'declarations': []}
        self.store.data['assets'][fixture_id] = fixture
        p = {'id': uuid.uuid4().hex[:12], 'agency_id': 'demo-' + variant,
             'agency_name': 'LOCAL EXAMPLE · ' + variant, 'url': self.base + '/example/' + variant,
             'mode': 'demo', 'status': 'prepared', 'created_at': now(),
             'schema': [], 'schema_hash': '', 'policy': 'Local synthetic example only.',
             'policy_hash': '', 'profile_hash': '', 'requirements': 'Synthetic person. Local example. No agency contacted.',
             'assets': {fixture_id: asset_fingerprint(fixture)}, 'steps': [
                 {'index': 0, 'label': 'Full name', 'action': 'fill', 'value': 'Demo Applicant', 'required': True},
                 {'index': 1, 'label': 'Email', 'action': 'fill', 'value': 'demo@example.invalid', 'required': True},
                 {'index': 2, 'label': 'Height (cm)', 'action': 'fill', 'value': '188', 'required': True},
                 {'index': 3, 'label': 'Units', 'action': 'select', 'value': 'cm', 'required': True},
                 {'index': 4, 'label': 'Local example consent', 'action': 'check', 'value': True, 'required': True},
                 {'index': 5, 'label': 'Local attachment', 'action': 'file', 'value': fixture_id, 'required': True},
             ], 'result': ''}
        if variant == 'verification':
            p['steps'].append({'index': 6, 'label': 'Second local attachment', 'action': 'file',
                               'value': fixture_id, 'required': True})
        with self.store.lock:
            self.store.freeze_assets(p)
            self.store.data['packages'][p['id']] = p
            self.store.save()
        return p

    def execute(self, browser, pid):
        with self.store.lock:
            p = copy.deepcopy(self.store.data['packages'][pid])
            if p['status'] != 'approved' or p.get('approved_hash') != self.store.package_hash(p):
                raise ValueError('Package lacks current exact approval')
            problems = self.store.validate_package(p)
            if problems:
                raise ValueError('; '.join(problems))
            if any(other['id'] != pid and other['agency_id'] == p['agency_id'] and
                   other['status'] in ('running', 'submitting', 'submitted', 'uncertain')
                   for other in self.store.data['packages'].values()):
                raise ValueError('Existing completed or uncertain agency attempt blocks this package')
            self.store.data['packages'][pid]['status'] = 'running'
            self.store.save()
        self.report(package_id=pid)
        submitted = False
        prior_post = False
        page = None
        evidence = {}
        try:
            context = browser.new_context(service_workers='block', accept_downloads=False)
            page = context.new_page()
            page.set_default_timeout(8000)
            if p['mode'] == 'demo':
                context.route('**/*', lambda route: route.continue_() if route.request.url.startswith(self.base + '/') else route.abort())
            page.goto(p['url'], wait_until='domcontentloaded', timeout=45000)
            page.wait_for_timeout(1800)
            if urlparse(page.url).hostname != urlparse(p['url']).hostname:
                raise ValueError('Destination changed')
            scope = AGENCIES[p['agency_id']]['scope'] if p['mode'] == 'live' else 'form'
            captivatex = p['mode'] == 'live' and p['agency_id'] == 'captivatex'
            if captivatex:
                if page.url != AGENCIES['captivatex']['url']:
                    raise ValueError('CaptivateX application view changed. Inspect and prepare a new package.')
                page.locator(scope).wait_for(state='visible')
            baseline = p['schema_hash'] if p['mode'] == 'live' else signature(controls(page, scope))
            if signature(controls(page, scope)) != baseline:
                raise ValueError('Form fields changed; prepare a new reviewed package')
            if p['mode'] == 'live' and digest(page.evaluate(POLICY_JS)) != p['policy_hash']:
                raise ValueError('Page instructions changed; inspect and review again')
            sutherland = p['agency_id'] == 'sutherland'
            submit = (page.locator(scope).locator('button.becomeSubmit[type="submit"]') if sutherland else
                      page.locator(scope).get_by_role('button', name=re.compile(r'^(send now|submit|submit application|send application|apply|send|submit →)$', re.I)))
            if submit.count() != 1:
                raise ValueError('Final submit control is ambiguous; requires a checked adapter before data entry')

            def observe_before_submit(req):
                nonlocal prior_post
                if (req.method == 'POST' and req.frame == page.main_frame and
                        urlparse(req.url).hostname == urlparse(p['url']).hostname):
                    prior_post = True

            page.on('request', observe_before_submit)
            for step in p['steps']:
                self.gate(page)
                if signature(controls(page, scope)) != baseline:
                    raise ValueError('Conditional form changed. Inspect and review its additional requirements.')
                self.report(action='Filling ' + step['label'])
                self.store.event('Filling ' + step['label'], pid)
                loc = locator(page, step['index'], scope)
                if step['action'] == 'fill':
                    loc.fill(str(step['value']))
                elif step['action'] == 'select':
                    loc.select_option(str(step['value']))
                elif step['action'] == 'check':
                    loc.set_checked(bool(step['value']))
                elif step['action'] == 'file':
                    a = self.store.data['assets'][step['value']]
                    frozen = p.get('asset_snapshot', {}).get(step['value'], {})
                    loc.set_input_files(frozen.get('frozen_path', a['path']))
                page.wait_for_timeout(650)
            while True:
                self.gate(page)
                if prior_post:
                    raise ValueError('An unexpected form request was observed before automatic submit. Check the browser; this package will not be sent again.')
                self.verify_answers(page, p, scope, baseline)
                if submit.is_enabled():
                    if not self.gate(page):
                        break
                    continue
                if not (sutherland or p['agency_id'] == 'demo-verification'):
                    raise ValueError('Submit is disabled after validation; inspect the form for missing input or human verification.')
                widget = page.locator(scope).locator(VERIFICATION_WIDGET if sutherland else '#local-verification')
                self.wait_for_verification(page, submit, widget, p)
            if submit.count() != 1:
                raise ValueError('Final submit control is ambiguous; requires a checked adapter')
            if prior_post:
                raise ValueError('An unexpected form request was observed before automatic submit. Check the browser; this package will not be sent again.')
            page.remove_listener('request', observe_before_submit)
            with self.store.lock:
                self.store.data['packages'][pid]['status'] = 'submitting'
                self.store.save()
            self.report(action='Submitting reviewed package')
            submitted = True
            result = submit_once(page, submit, p['agency_id'], scope, p['url'], evidence)
            status = 'submitted'
        except Exception as e:
            possible_manual_send = p['mode'] == 'live' and self.user_intervened.is_set()
            may_have_sent = prior_post or possible_manual_send or (submitted and not isinstance(e, FormValidationRejected))
            status = 'uncertain' if may_have_sent else ('stopped' if isinstance(e, InterruptedError) else 'needs_review')
            result = str(e)[:1800]
        if status in ('submitted', 'uncertain') or submitted:
            try:
                page.screenshot(path=str(self.store.directory / f'{pid}-receipt.png'), timeout=4000)
                evidence['screenshot'] = True
            except Exception:
                # A closed window or screenshot failure cannot undo the server reply.
                evidence['screenshot'] = False
        with self.store.lock:
            package = self.store.data['packages'][pid]
            package.update(status=status, result=result, finished_at=now())
            if evidence:
                package['receipt'] = evidence
            self.store.data['events'].append({'time': now(), 'package_id': pid, 'message': status + ': ' + result[:400]})
            self.store.save()  # No browser close or next package before this commits.
        if status != 'submitted':
            self.report(state='stopped' if self.stopped.is_set() else 'needs_review', action='Batch halted: ' + result[:400])
        return status == 'submitted'
