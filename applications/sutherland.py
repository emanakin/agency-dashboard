"""Published Sutherland form rules shared by package review and the browser."""
from datetime import date
import re

REQUIRED = frozenset({
    'firstname', 'lastname', 'day', 'month', 'year', 'gender', 'height',
    'phone', 'city', 'postcode', 'email', 'parentemail', 'image_1', 'image_2',
})
PARENT_EMAIL_ISSUE = (
    'Sutherland’s form script requires Parent email even though its label says under 18 only. '
    'If this field does not apply, do not substitute another address; use a different verified route '
    'or wait for the agency to correct the form.'
)
VERIFICATION_WIDGET = '.g-recaptcha'
FILE_EXTENSIONS = {'.gif', '.png', '.jpg', '.jpeg'}


def answer_issues(package):
    schema = {f['index']: f for f in package['schema']}
    fields = {f['name']: f for f in schema.values() if not f.get('disabled')}
    values = {schema[s['index']]['name']: s['value'] for s in package['steps'] if s['index'] in schema}
    issues = []
    for name in sorted(REQUIRED):
        if not str(values.get(name) or '').strip():
            issues.append(PARENT_EMAIL_ISSUE if name == 'parentemail' else 'Missing answer: ' + fields.get(name, {}).get('label', name))
    for name in ('email', 'parentemail'):
        value = str(values.get(name) or '').strip()
        if value and not re.fullmatch(r"[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?", value, re.ASCII):
            issues.append('Invalid email format: ' + fields.get(name, {}).get('label', name))
    if all(values.get(key) for key in ('year', 'month', 'day')):
        try:
            born = date(*(int(values[key]) for key in ('year', 'month', 'day')))
            if born >= date.today():
                raise ValueError
        except (ValueError, TypeError):
            issues.append('Enter a valid date of birth.')
    for name in ('height', 'gender'):
        value = values.get(name)
        if value and value not in {o['value'] for o in fields.get(name, {}).get('options', [])}:
            issues.append('Select a current option: ' + fields.get(name, {}).get('label', name))
    return issues
