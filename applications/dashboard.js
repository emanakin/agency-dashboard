const token = window.APP_TOKEN;
let state = null, toastTimer, refreshing = false, mutationEpoch = 0, photoStamp = '', packageStamp = '', directoryStamp = '', profileStamp = '';
let drafts = JSON.parse(sessionStorage.getItem('photoDrafts') || '{}');
let profileDraft = JSON.parse(sessionStorage.getItem('applicantDraft') || 'null'), profileEditing = false;
const $ = s => document.querySelector(s);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const nice = v => String(v).replaceAll('_', ' ').replace(/\b\w/g, c => c.toUpperCase());
const views = {closeup_neutral:'Neutral close-up',closeup_smile:'Smiling close-up',profile_closeup:'Profile close-up',three_quarter:'Three-quarter',upper_body:'Upper body',full_front:'Full body front',full_side:'Full body side',personality:'Personality',portfolio:'Portfolio'};

function toast(text) {
  $('#toast').textContent = text; $('#toast').style.display = 'block';
  clearTimeout(toastTimer); toastTimer = setTimeout(() => $('#toast').style.display = 'none', 7500);
}
async function api(path, data) {
  mutationEpoch++;
  const r = await fetch('/api/' + path, {method:'POST', headers:{'Content-Type':'application/json','X-App-Token':token}, body:JSON.stringify(data)});
  let d;
  try { d = await r.json(); } catch { throw Error('The server could not confirm the save. Your edits remain on this page; retry after checking the server.'); }
  mutationEpoch++;
  if (!r.ok) throw Error(r.status === 403 ? 'The server session changed. Reload this page, then review and retry.' : (d.error || r.statusText));
  return d;
}
async function act(fn) { try { await fn(); await refresh(); } catch(e) { toast(e.message); } }
function go(tab) {
  document.querySelectorAll('.panel').forEach(x => x.classList.toggle('active', x.id === tab));
  document.querySelectorAll('nav button').forEach(x => x.classList.toggle('active', x.dataset.tab === tab));
  history.replaceState(null, '', '#' + tab);
}
function safeURL(url) { try { const u = new URL(url); return ['http:','https:'].includes(u.protocol) ? u.href : '#'; } catch { return '#'; } }
function choose(options, value) { return options.map(v => `<option value="${esc(v)}" ${v === value ? 'selected' : ''}>${esc(nice(v))}</option>`).join(''); }

function renderProfile() {
  const p = state.profile, stamp = JSON.stringify(p) + state.profile_stale;
  if (!p || profileEditing || stamp === profileStamp) return;
  profileStamp = stamp;
  $('#profile-content').innerHTML = (state.profile_stale ? '<div class="notice">The intake changed. Refresh before preparing applications.</div>' : '') +
    `<div class="row"><button id="edit-profile">Edit applicant information</button><small>Changes save to your private intake and require fresh package review.</small></div><div id="profile-editor"></div><h3>Introduction · refined from your wording</h3><p class="bio">${esc(p.normalized.intro)}</p><h3>Reusable facts</h3><table>` +
    Object.entries(p.normalized).filter(([k]) => k !== 'intro').map(([k,v]) => `<tr><th>${esc(nice(k))}</th><td>${esc(v || 'Missing / needs clarification')}</td></tr>`).join('') +
    '</table><details><summary>Measurements and original intake answers</summary><pre class="policy">' + esc(JSON.stringify({measurements:p.measurements, answers:p.answers, prose:p.prose}, null, 2)) + '</pre></details>';
  $('#edit-profile').onclick = openProfileEditor;
}

function openProfileEditor() {
  profileEditing = true;
  if (!profileDraft) profileDraft = {source_hash:state.profile.source_hash, changes:{}};
  const groups = {};
  for (const f of state.profile.editor_fields || []) (groups[f.section] ||= []).push(f);
  $('#profile-editor').innerHTML = `<form id="applicant-editor"><div class="notice">Edit your own facts and wording. Body measurements, garment labels and shoe systems stay separate. Save before preparing updated packages.</div>${Object.entries(groups).map(([section, fields], n) => `<details ${n === 0 ? 'open' : ''}><summary><strong>${esc(section)}</strong> · ${fields.length} fields</summary>${fields.map(f => {
    const value = Object.hasOwn(profileDraft.changes,f.id) ? profileDraft.changes[f.id] : f.value;
    const type = f.label.startsWith('Date of birth') ? 'date' : (f.label.startsWith('Application email') ? 'email' : 'text');
    return `<label>${esc(f.label)}${f.kind === 'textarea' ? `<textarea aria-label="${esc(f.label)}" data-profile-field="${esc(f.id)}">${esc(value)}</textarea>` : `<input aria-label="${esc(f.label)}" type="${type}" data-profile-field="${esc(f.id)}" value="${esc(value)}">`}</label>`;
  }).join('')}</details>`).join('')}<p id="profile-dirty" class="muted">Applicant edits remain local until saved.</p><div class="row"><button type="submit">Save applicant information</button><button type="button" id="cancel-profile" class="secondary">Cancel edits</button></div></form>`;
  $('#cancel-profile').onclick = () => {
    if (Object.keys(profileDraft.changes).length && !confirm('Discard these unsaved applicant edits?')) return;
    profileDraft = null; profileEditing = false; sessionStorage.removeItem('applicantDraft'); profileStamp = ''; renderProfile();
  };
  $('#applicant-editor').onsubmit = e => {
    e.preventDefault(); act(async () => {
      const saved = await api('profile', profileDraft);
      state.profile = saved.profile; state.profile_stale = false;
      profileDraft = null; profileEditing = false; sessionStorage.removeItem('applicantDraft'); profileStamp = '';
      renderProfile(); toast('Applicant information saved. Rebuild packages that use the previous profile before approving them.');
    });
  };
}
function markDrafts() {
  sessionStorage.setItem('photoDrafts', JSON.stringify(drafts));
  const n = Object.keys(drafts).length;
  $('#dirty-note').textContent = n ? `${n} image(s) have unsaved edits. Refreshing or changing tabs will keep these edits.` : 'All photo edits saved locally.';
}
function readPhoto(card) {
  const get = name => card.querySelector(`[name="${name}"]`).value;
  return {views:[...card.querySelectorAll('[name="view"]:checked')].map(e => e.value),
    lighting:get('lighting'), editing:get('editing'), notes:get('notes'),
    approved:card.querySelector('[name="approved"]').checked,
    framing:get('framing'), angle:get('angle'), pose:get('pose'), expression:get('expression'),
    outfit:get('outfit'), rating:Number(get('rating')), favorite_rank:get('favorite_rank') || null};
}
function photoCard(asset) {
  const a = {...asset, ...(drafts[asset.id] || {})}, dirty = !!drafts[a.id];
  return `<article class="card photo ${dirty ? 'dirty' : ''}" data-asset="${a.id}">
    <img loading="lazy" src="/thumb/${a.id}" alt="${esc(a.name)}"><h3>${esc(a.name)}</h3>
    <small>${a.width} × ${a.height} · ${(a.bytes/1000000).toFixed(2)} MB</small>
    ${a.visual_analysis ? `<details><summary>Visual analysis · classified</summary><p>${esc(a.visual_analysis.description || '')}</p><ul>${(a.visual_analysis.cautions || []).map(s => `<li>${esc(s)}</li>`).join('')}</ul><small>Facing direction means the subject’s turn: own left appears toward image right, and vice versa. Lighting origin and retouching cannot be established from appearance alone.</small></details>` : ''}
    <div class="fine"><label>Stars<select name="rating">${[0,1,2,3,4,5].map(v => `<option value="${v}" ${v === (a.rating || 0) ? 'selected' : ''}>${v ? '★'.repeat(v) : 'Unrated'}</option>`).join('')}</select></label>
    <label>Favourite rank <small>1 = top pick</small><input name="favorite_rank" type="number" min="1" max="9999" value="${a.favorite_rank || ''}" placeholder="Optional"></label>
    ${Object.entries(state.photo_fields).map(([k,options]) => `<label>${nice(k)}<select name="${k}">${choose(options, a[k] || 'unknown')}</select></label>`).join('')}
    <label>Actual lighting<select name="lighting">${choose(['unknown','daylight','studio','mixed'],a.lighting)}</select></label>
    <label>Editing<select name="editing">${choose(['unknown','none','basic_colour','retouched'],a.editing)}</select></label></div>
    <label>Outfit<input name="outfit" value="${esc(a.outfit || '')}" placeholder="e.g. black T-shirt"></label>
    <details><summary>Application roles · choose matching views</summary><div class="views">${Object.entries(views).map(([k,v]) => `<label><input name="view" type="checkbox" value="${k}" ${a.views.includes(k) ? 'checked' : ''}>${v}</label>`).join('')}</div></details>
    <details><summary>Your intake declarations</summary><pre class="policy">${esc(JSON.stringify(a.declarations, null, 2))}</pre></details>
    <label>Notes<textarea name="notes">${esc(a.notes)}</textarea></label>
    <label><input name="approved" type="checkbox" ${a.approved ? 'checked' : ''}>Approved image for reviewed applications</label>
    <div class="row"><button data-save="${a.id}">Save photo edits</button><span class="save-state">${dirty ? 'Unsaved changes' : 'Saved locally'}</span></div></article>`;
}
function renderPhotos(force = false) {
  const stamp = JSON.stringify(state.assets);
  const listElement = $('#photo-list');
  // Restore saved drafts on the first render, then avoid replacing cards while editing.
  if (!force && photoStamp && (stamp === photoStamp || Object.keys(drafts).length || listElement.contains(document.activeElement))) return;
  photoStamp = stamp;
  const query = $('#photo-search').value.toLowerCase(), frame = $('#photo-framing').value, angle = $('#photo-angle').value;
  let list = Object.values(state.assets).filter(a => !a.fixture).map(a => ({...a, ...(drafts[a.id] || {})}));
  list = list.filter(a => (!frame || a.framing === frame) && (!angle || a.angle === angle) && `${a.name} ${a.outfit || ''} ${a.notes}`.toLowerCase().includes(query));
  const order = $('#photo-sort').value;
  list.sort((a,b) => (order === 'favorites' ? ((a.favorite_rank || 1000000) - (b.favorite_rank || 1000000)) : 0) ||
    (order !== 'filename' ? (b.rating || 0) - (a.rating || 0) : 0) || a.name.localeCompare(b.name));
  listElement.innerHTML = list.map(photoCard).join('') || '<div class="empty">No images match these filters.</div>';
  markDrafts();
}
async function savePhoto(id) {
  const card = document.querySelector(`[data-asset="${id}"]`);
  const values = drafts[id] || (card && readPhoto(card));
  if (!values) return;
  const button = card?.querySelector('[data-save]');
  if (button) button.disabled = true;
  try {
    const response = await api('asset', {id, values});
    state.assets[id] = response.asset;
    delete drafts[id]; markDrafts();
    if (card) card.outerHTML = photoCard(response.asset);
    toast('Photo edits saved to disk · ' + new Date(response.saved_at).toLocaleTimeString());
  } finally { if (button && button.isConnected) button.disabled = false; }
}

function renderDirectory(force = false) {
  const dir = state.directory, stamp = JSON.stringify(dir), q = $('#agency-search').value.toLowerCase();
  if (!force && stamp === directoryStamp) return;
  directoryStamp = stamp;
  $('#directory-note').textContent = `${dir.counts.total} source records · snapshot ${dir.snapshot_id}. ${dir.note}`;
  const groups = {forms:'Form submissions', email:'Email submissions · coming soon', other:'Manual routes & unresolved leads'};
  $('#agency-list').innerHTML = Object.entries(groups).map(([group,title]) => {
    const rows = dir.organizations.filter(o => o.group === group && `${o.name} ${o.city} ${o.categories.join(' ')}`.toLowerCase().includes(q));
    return `<section class="agency-group"><h3>${title} <span class="badge">${rows.length}</span></h3>${group === 'email' ? '<p class="muted">Agencies with both form and email routes appear above; their recorded email routes are included in the details.</p>' : ''}<div class="agency-grid">` + rows.map(o => `
      <article class="card agency-card"><h3>${esc(o.name)}</h3><p class="muted">${esc(o.city)} · ${esc(({official_verified:'Official site checked',needs_review:'Needs review',directory_only:'Directory lead'})[o.verification_status] || nice(o.verification_status))}</p>
      <div class="row"><span class="badge ${o.requirements_loaded ? '' : 'warn'}">${o.requirements_loaded ? 'Requirements recorded' : 'Requirements unresolved'}</span>
      ${o.form_inspected ? '<span class="badge">Form inspected</span>' : ''}${o.sent ? '<span class="badge">Sent · receipt saved</span>' : ''}</div>
      <p><a href="${esc(safeURL(o.website))}" target="_blank" rel="noreferrer">Agency / discovery source ↗</a></p>
      <details><summary>Requirements & submission routes (${o.routes.length})</summary>
      ${o.routes.map(r => `<div class="route"><strong>${esc(nice(r.channel))} · ${esc(r.status)}</strong>${r.channel === 'email' ? '<span class="badge warn">Email coming soon</span>' : ''}
      <p>${esc(r.requirements)}</p><small>${esc(r.email || '')}</small>
      <p><a href="${esc(safeURL(r.url))}" target="_blank" rel="noreferrer">Recorded route ↗</a></p>
      ${r.evidence.map(s => `<small><a href="${esc(safeURL(s.url))}" target="_blank" rel="noreferrer">${esc(s.title)}</a> · checked ${esc(s.checked_at)}</small><br>`).join('')}</div>`).join('') || '<p>No modeling submission route verified.</p>'}
      </details><p class="toolbar-note">${esc(o.notes || '')}</p>
      ${o.adapter_id ? `<div class="row"><button data-inspect="${o.adapter_id}">Inspect form</button><button class="secondary" data-edit="${o.adapter_id}">Prepare package</button>${o.adapter_id === 'sutherland' ? '<button class="secondary" data-demo="verification">Practice verification locally</button>' : ''}</div>` : `<small>${group === 'email' ? 'Sending will be added after the form pilot.' : 'Browser adapter has not been added for this source record.'}</small>`}
      ${o.packages.length ? '<p><strong>Application packages</strong><br>' + o.packages.map(p => `<a class="package-link" href="/package/${p.id}" target="_blank">${p.id} · ${esc(p.status)}</a>`).join('') + '</p>' : '<p class="muted">No package drafted yet.</p>'}</article>`).join('') + '</div></section>';
  }).join('');
}

function editorOpen(id, previousId = null) {
  const i = state.inspections[id];
  if (!i) { toast('Inspect the public modeling form first, then wait for the task to finish.'); return; }
  const previous = previousId ? state.packages[previousId] : null;
  go('agencies');
  $('#form-editor').innerHTML = `<div class="card"><h2>${esc(state.agencies[id].name)} · ${previous ? 'new version' : 'current form mapping'}</h2>
    <p>Checked ${esc(i.checked_at)}. ${esc(i.limitations)}</p><div class="notice">Review current answers and file slots. The highest-ranked approved image matching a known requirement is suggested first. A favourite cannot override lighting, view or file rules.</div>
    ${id === 'sutherland' ? `<p class="issue">${esc(state.agencies[id].requirements)}</p>` : ''}
    <details><summary>Page instructions and policy</summary><div class="policy">${esc(i.policy)}</div></details>
    <form id="mapping">${i.schema.filter(f => !f.disabled).map(f => {
      const old = previous?.steps.find(s => s.index === f.index);
      let value = i.suggested[String(f.index)];
      if (old && (value === '' || value === null || ['Main interest'].includes(f.name))) value = old.value;
      const label = esc(f.label || f.name || f.id || 'Unlabelled control') + (f.required || f.review_required ? ' *' : '');
      let control;
      if (f.type === 'file') {
        const matches = i.photo_matches?.[String(f.index)] || [];
        const selected = matches[0] || old?.value || '';
        const assets = Object.values(state.assets).filter(a => !a.fixture).sort((a,b) => ((a.favorite_rank || 1000000)-(b.favorite_rank || 1000000)) || (b.rating || 0)-(a.rating || 0) || a.name.localeCompare(b.name));
        control = `<select data-file="${f.index}"><option value="">Choose a matching image</option>${assets.map(a => `<option value="${a.id}" ${selected === a.id ? 'selected' : ''}>${esc(a.name)}${a.favorite_rank ? ' · favourite #' + a.favorite_rank : ''}${matches.includes(a.id) ? ' · matches requirements' : ''}${a.approved ? ' · approved' : ' · needs approval'}</option>`).join('')}</select><small>${matches.length ? matches.length + ' approved matching image(s), ordered by your favourites.' : 'No automatic match. Review the actual slot and select an appropriate approved image.'}</small>`;
      } else if (['checkbox','radio'].includes(f.type)) {
        control = `<select data-value="${f.index}" data-bool><option value="">Choose explicitly</option><option value="true" ${value === true ? 'selected' : ''}>true · ${esc(f.choice)}</option><option value="false" ${value === false ? 'selected' : ''}>false · ${esc(f.choice)}</option></select>`;
      } else if (f.options.length) {
        control = `<select data-value="${f.index}"><option value="">Choose</option>${f.options.map(o => `<option value="${esc(o.value)}" ${o.value === value ? 'selected' : ''}>${esc(o.label)}</option>`).join('')}</select>`;
      } else if (f.tag === 'textarea') {
        control = `<textarea data-value="${f.index}">${esc(value || '')}</textarea>`;
      } else control = `<input data-value="${f.index}" value="${esc(value || '')}" placeholder="${esc(f.type)}">`;
      return `<label>${label} <small>[${esc(f.type)} · ${esc(f.name || f.id)}${f.visible ? '' : ' · currently hidden'}]</small>${control}</label>`;
    }).join('')}<label><input id="policy-reviewed" type="checkbox">I checked the current instructions, file-slot meanings, required consent and proposed answers.</label><button type="submit">Prepare local package preview</button></form></div>`;
  $('#mapping').onsubmit = e => {
    e.preventDefault(); act(async () => {
      const values = {}, files = {};
      $('#mapping').querySelectorAll('[data-value]').forEach(e => values[e.dataset.value] = e.hasAttribute('data-bool') ? (e.value === '' ? null : e.value === 'true') : e.value);
      $('#mapping').querySelectorAll('[data-file]').forEach(e => files[e.dataset.file] = e.value || null);
      await api('prepare', {agency_id:id, values, files, policy_reviewed:$('#policy-reviewed').checked});
      go('packages'); toast('New package saved locally. It has not been approved or dispatched.');
    });
  };
  $('#form-editor').scrollIntoView({behavior:'smooth'});
}

function renderPackages() {
  const list = Object.values(state.packages).reverse().filter(p => $('#show-previous').checked || p.status !== 'superseded'), stamp = JSON.stringify(list);
  if (stamp === packageStamp) return;
  packageStamp = stamp;
  const checked = new Set([...document.querySelectorAll('[data-package]:checked')].map(e => e.dataset.package));
  $('#package-list').innerHTML = list.map(p => `<article class="card package" id="pkg-${p.id}"><div class="row between">
    <label><input type="checkbox" data-package="${p.id}" ${checked.has(p.id) && ['prepared','approved'].includes(p.status) ? 'checked' : ''} ${['prepared','approved'].includes(p.status) ? '' : 'disabled'}><strong>${esc(p.agency_name)}</strong></label>
    <span class="badge ${['needs_review','uncertain','stopped'].includes(p.status) ? 'warn' : ''}">${esc(p.status)}</span></div>
    <small>${esc(p.mode)} · ${esc(p.created_at)}</small><p><a href="/package/${p.id}" target="_blank">Open exact package ${p.id} ↗</a></p>
    <p><strong>Destination:</strong> ${esc(p.url)}</p><p>${esc(p.requirements)}</p>${p.issues.map(s => `<div class="issue">• ${esc(s)}</div>`).join('')}
    ${p.risk_acceptance?.length ? `<div class="notice"><strong>Accepted photo mismatch:</strong> ${p.risk_acceptance.map(esc).join('; ')}. The agency may reject these images. This acceptance applies only to this exact package.</div>` : ''}
    <div class="answers"><table><tr><th>Field</th><th>Exact answer / attachment</th></tr>${p.steps.map(s => {
      const a = p.asset_snapshot?.[s.value] || state.assets[s.value];
      return `<tr><th>${esc(s.label)}</th><td>${s.action === 'file' && a ? `<img src="${p.asset_snapshot?.[s.value] ? '/package-image/' + p.id + '/' + s.value : '/thumb/' + s.value}" alt="Selected image"><br>${esc(a.name)}<br><small>${esc(JSON.stringify(s.photo_rule || {}))}</small>` : esc(s.value === null ? 'MISSING' : s.value)}</td></tr>`;
    }).join('')}</table></div><details><summary>Reviewed instructions</summary><div class="policy">${esc(p.policy)}</div></details>
    ${p.result ? `<div class="notice">${esc(p.result)} ${p.receipt || ['submitted','uncertain'].includes(p.status) ? `<a href="/package/${p.id}#outcome" target="_blank">View outcome evidence ↗</a>` : ''}</div>` : ''}
    <div class="row">${p.mode === 'live' && ['prepared','needs_review','stopped'].includes(p.status) ? `<button class="secondary" data-rebuild="${p.id}">Prepare updated version</button>` : ''}
    ${p.mode === 'live' && p.status === 'prepared' && p.issues.some(s => s.startsWith('Daylight required:')) ? `<button class="secondary" data-photo-risk="${p.id}">Accept daylight photo risk</button>` : ''}
    ${p.status === 'approved' ? `<button class="secondary" data-revoke="${p.id}">Revoke pending approval</button>` : ''}</div>
    <small>Package content hash: ${esc(p.hash)}</small></article>`).join('') || '<div class="card empty">Prepare a package or create a local example to begin.</div>';
}

async function refresh() {
  if (refreshing) return;
  refreshing = true;
  try {
    const epoch = mutationEpoch;
    const r = await fetch('/api/state'); if (!r.ok) throw Error('Dashboard unavailable');
    const next = await r.json();
    if (epoch !== mutationEpoch) return; // A pre-save poll must not overwrite a newer save acknowledgement.
    state = next;
    $('#worker-state').textContent = state.worker.state;
    $('#worker-action').textContent = state.worker.action;
    const c = state.directory.counts, assets = Object.values(state.assets).filter(a => !a.fixture);
    $('#metrics').innerHTML = [[c.total,'Modeling source records'],[c.requirements_loaded,'Requirements recorded'],[c.forms_inspected,'Forms inspected'],[c.drafted,'Agencies drafted'],[c.sent,'Agencies sent · confirmed'],[assets.length,'Images catalogued']].map(([n,t]) => `<div class="metric"><strong>${n}</strong><small>${t}</small></div>`).join('');
    if (!$('#photo-framing').dataset.ready) {
      for (const key of ['framing','angle']) {
        const el = $('#photo-' + key); el.innerHTML += choose(state.photo_fields[key], ''); el.dataset.ready = '1';
      }
    }
    renderProfile(); renderPhotos(); renderDirectory(); renderPackages();
    $('#history-list').innerHTML = state.events.slice().reverse().map(e => `<div><span class="muted">${esc(e.time)}</span> ${e.package_id ? `<a href="/package/${e.package_id}" target="_blank">${esc(e.package_id)}</a>` : ''} ${esc(e.message)}</div>`).join('') || 'No attempts yet.';
    markDrafts();
  } finally { refreshing = false; }
}

document.addEventListener('input', e => {
  if (e.target.matches('[data-profile-field]')) {
    profileDraft.changes[e.target.dataset.profileField] = e.target.value;
    sessionStorage.setItem('applicantDraft', JSON.stringify(profileDraft));
    $('#profile-dirty').textContent = 'Unsaved applicant changes. Save before preparing a package.';
  }
  const card = e.target.closest('[data-asset]');
  if (card) {
    drafts[card.dataset.asset] = readPhoto(card); card.classList.add('dirty');
    card.querySelector('.save-state').textContent = 'Unsaved changes'; markDrafts();
  }
});
document.addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  if (b.dataset.tab) go(b.dataset.tab);
  if (b.dataset.go) go(b.dataset.go);
  if (b.dataset.control) act(() => api('control', {action:b.dataset.control}));
  if (b.dataset.demo) act(async () => { await api('demo', {variant:b.dataset.demo}); go('packages'); });
  if (b.dataset.inspect) act(() => api('inspect', {agency_id:b.dataset.inspect}));
  if (b.dataset.edit) editorOpen(b.dataset.edit);
  if (b.dataset.rebuild) editorOpen(state.packages[b.dataset.rebuild].agency_id, b.dataset.rebuild);
  if (b.dataset.save) act(() => savePhoto(b.dataset.save));
  if (b.dataset.revoke) act(() => api('revoke', {id:b.dataset.revoke}));
  if (b.dataset.photoRisk) act(async () => {
    const p = state.packages[b.dataset.photoRisk];
    const warnings = p.issues.filter(s => s.startsWith('Daylight required:'));
    if (!confirm(`Accept that ${p.agency_name} requests daylight photos, while this exact package uses images whose daylight status is unconfirmed or different?\n\n${warnings.join('\n')}\n\nThe agency may reject them. Other blocking issues still need resolution. Nothing will be sent until you separately approve and run the package.`)) return;
    await api('accept-photo-risk', {id:p.id, hash:p.hash});
    toast('Daylight mismatch accepted for this package. Review all remaining issues before approval.');
  });
});
$('#import').onclick = () => act(async () => { await api('import', {}); toast('Intake and catalogue refreshed. Saved photo preferences are retained; changed packages require a new review.'); });
$('#save-all').onclick = () => act(async () => { for (const id of Object.keys(drafts)) await savePhoto(id); renderPhotos(true); });
$('#photo-search').oninput = () => renderPhotos(true);
for (const id of ['photo-framing','photo-angle','photo-sort']) $('#' + id).onchange = () => renderPhotos(true);
$('#agency-search').oninput = () => renderDirectory(true);
$('#show-previous').onchange = () => { packageStamp = ''; renderPackages(); };
const selected = () => [...document.querySelectorAll('[data-package]:checked:not(:disabled)')].map(e => e.dataset.package);
$('#approve').onclick = () => act(async () => {
  const ids = selected(); if (!ids.length) throw Error('Select packages to approve');
  if (!confirm(`Explicitly approve the displayed answers, destination, images and consent for ${ids.length} package(s)? This approval allows those exact packages to be submitted when you press Run.`)) return;
  await api('approve', {ids, hashes:Object.fromEntries(ids.map(id => [id,state.packages[id].hash]))});
  toast('Exact batch approval saved. Nothing is dispatched until you choose Run.');
});
$('#run').onclick = () => act(async () => {
  const ids = selected();
  if (ids.some(id => state.packages[id].mode === 'live') &&
      !confirm('This is a live run. The selected live packages will be submitted to the agencies, not rehearsed. Continue?')) return;
  await api('run', {ids});
});
go(['overview','profile','photos','agencies','packages','history'].includes(location.hash.slice(1)) ? location.hash.slice(1) : 'overview');
refresh().catch(e => toast(e.message));
setInterval(() => refresh().catch(() => $('#worker-action').textContent = 'Server disconnected. Your unsaved photo edits remain in this tab.'), 2500);
