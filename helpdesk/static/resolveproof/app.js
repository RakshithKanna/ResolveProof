'use strict';

const $ = id => document.getElementById(id);
const state = { token: null, user: null, page: 'tickets', busy: false, ticketOffset: 0, notificationOffset: 0, unread: false };
const PAGE_SIZE = 50;
const titles = { tickets: 'Incident tickets', notifications: 'Notifications', admin: 'Administration' };
const statusText = s => String(s ?? 'Not set').replaceAll('_', ' ');
const when = v => v ? String(v).replace('T', ' ') : '—';
const isEngineer = () => state.user?.role === 'engineer';
const isAdmin = () => state.user?.role === 'admin';
const isEmployee = () => state.user?.role === 'employee';

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = String(text);
  if (className) node.className = className;
  return node;
}
function append(parent, ...children) { parent.append(...children.filter(Boolean)); return parent; }
function box(className, ...children) { return append(el('div', null, className), ...children); }
function panel(title, ...children) { return append(el('section', null, 'panel stack'), el('h2', title), ...children); }
function button(text, action, primary = false) {
  const b = el('button', text, primary ? 'primary' : 'secondary');
  b.type = 'button';
  b.addEventListener('click', () => run(action));
  return b;
}
function formButton(text) { const b = el('button', text, 'primary'); b.type = 'submit'; return b; }
function form(action, ...children) {
  const f = append(el('form'), ...children);
  f.addEventListener('submit', event => { event.preventDefault(); run(action); });
  return f;
}
function label(name, field) { return append(el('label', name), field); }
function input(type = 'text', options = {}) { const n = el('input'); n.type = type; Object.assign(n, options); return n; }
function textarea(options = {}) { const n = el('textarea'); Object.assign(n, options); return n; }
function select(options, placeholder) {
  const s = el('select'); s.required = true;
  if (placeholder) { const p = el('option', placeholder); p.value = ''; p.disabled = true; p.selected = true; s.append(p); }
  for (const [value, name] of options) { const o = el('option', name); o.value = String(value); s.append(o); }
  return s;
}
function status(value) {
  const good = ['PASSED','COLLECTED','VERIFIED_RESOLVED','MANUALLY_RESOLVED'];
  const bad = ['FAILED','ERROR','VERIFICATION_FAILED'];
  const warn = ['INCONCLUSIVE','EVIDENCE_REQUIRED','PENDING_MANUAL_VERIFICATION'];
  return el('span', statusText(value), `status ${good.includes(value) ? 'good' : bad.includes(value) ? 'bad' : warn.includes(value) ? 'warn' : 'info'}`);
}
function fact(name, value) { return box('fact', el('small', name), el('strong', value ?? '—')); }
function details(title, value) { return append(el('details'), el('summary', title), el('pre', JSON.stringify(value, null, 2))); }
function empty(text) { return el('p', text, 'empty'); }
function pageLimit(items) { return items.length === 100 ? el('p', 'Showing the first 100 records. Full history is available through the API.', 'small') : null; }
function message(text = '', kind = '') {
  const target = state.user ? $('workspace-message') : $('login-message');
  target.textContent = text; target.className = `message ${kind}`;
}
function resetSession() {
  state.token = null; state.user = null; state.page = 'tickets'; state.ticketOffset = 0; state.notificationOffset = 0; state.unread = false;
  $('workspace').hidden = true; $('login-view').hidden = false; $('page').replaceChildren(); $('user-label').textContent = '';
  $('password').value = ''; $('workspace-message').textContent = ''; $('login-message').textContent = '';
}
async function run(action) {
  if (state.busy) return;
  state.busy = true;
  $('workspace').setAttribute('aria-busy', 'true'); $('login-form').setAttribute('aria-busy', 'true');
  $('logout').disabled = true;
  message('Working…', 'busy-note');
  try { await action(); const m = state.user ? $('workspace-message') : $('login-message'); if (m.textContent === 'Working…') message(); }
  catch (error) { message(error instanceof Error ? error.message : 'Operation failed.', 'error'); }
  finally { state.busy = false; $('logout').disabled = false; $('workspace').removeAttribute('aria-busy'); $('login-form').removeAttribute('aria-busy'); }
}
async function api(path, { method = 'GET', body, auth = true } = {}) {
  const headers = { Accept: 'application/json' };
  if (auth) {
    if (!state.token) throw new Error('Sign in first.');
    headers.Authorization = `Bearer ${state.token}`;
  }
  const opts = { method, headers, credentials: 'omit', cache: 'no-store', redirect: 'error' };
  if (body !== undefined) { headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
  let response;
  try { response = await fetch(path, opts); } catch { throw new Error('Cannot reach ResolveProof. Check that the server is running.'); }
  let data;
  try { data = await response.json(); } catch { throw new Error(`Invalid server response (HTTP ${response.status}).`); }
  if (!response.ok) {
    if (response.status === 401 && auth) { resetSession(); throw new Error('Your session expired. Sign in again.'); }
    const detail = data?.detail;
    const text = typeof detail === 'string' ? detail : Array.isArray(detail) ? detail.map(x => `${(x.loc || []).slice(1).join('.')}: ${x.msg || 'Invalid input'}`).join('\n') : `Request failed (HTTP ${response.status}).`;
    throw new Error(text);
  }
  return data;
}
function activate(page) {
  state.page = page; $('page-title').textContent = titles[page];
  document.querySelectorAll('[data-page]').forEach(b => { const active = b.dataset.page === page; b.classList.toggle('active', active); if (active) b.setAttribute('aria-current','page'); else b.removeAttribute('aria-current'); });
}
async function openPage(page) {
  if (page === 'admin' && !isAdmin()) throw new Error('Administrator access required.');
  if (page === 'tickets') return showTickets();
  if (page === 'notifications') return showNotifications();
  if (page === 'admin') return showAdmin();
}
$('login-form').addEventListener('submit', event => {
  event.preventDefault();
  run(async () => {
    const username = $('username').value.trim();
    const password = $('password').value;
    $('password').value = '';
    const login = await api('/auth/login', { method: 'POST', body: { username, password }, auth: false });
    if (typeof login.access_token !== 'string' || !login.access_token) throw new Error('Authentication response was invalid.');
    state.token = login.access_token;
    try { state.user = await api('/auth/me'); } catch (e) { resetSession(); throw e; }
    if (!['employee','engineer','admin'].includes(state.user.role)) { resetSession(); throw new Error('Unsupported user role.'); }
    $('login-view').hidden = true; $('workspace').hidden = false;
    $('role-label').textContent = `${state.user.role.toUpperCase()} WORKSPACE`;
    $('user-label').textContent = state.user.full_name || state.user.username;
    $('admin-nav').hidden = !isAdmin(); $('login-message').textContent = '';
    await showTickets();
    message('Signed in successfully.', 'success');
  });
});
$('logout').addEventListener('click', () => { if (!state.busy) resetSession(); });
document.querySelectorAll('[data-page]').forEach(b => b.addEventListener('click', () => run(() => openPage(b.dataset.page))));

function pagination(offset, items, change) {
  const prev = button('Previous', () => change(Math.max(0, offset - PAGE_SIZE))); prev.disabled = offset === 0;
  const next = button('Next', () => change(offset + PAGE_SIZE)); next.disabled = items.length < PAGE_SIZE;
  return box('toolbar', prev, el('span', `Page ${Math.floor(offset / PAGE_SIZE) + 1}`, 'small'), next);
}
function createTicketForm(assets) {
  if (!assets.length) return panel('Report an incident', empty('No active applications are registered. Contact an administrator.'));
  const title = input('text', { required: true, maxLength: 100 });
  const description = textarea({ required: true, maxLength: 2000 });
  const asset = select(assets.map(a => [a.asset_id, a.asset_name]), 'Choose application');
  const fields = box('stack');
  const guidance = el('p', 'Choose an application to see its resources.', 'small');
  guidance.setAttribute('role', 'status');
  const submit = formButton('Submit incident');
  submit.disabled = true;
  let requestId = 0;
  let resource, operation;

  asset.addEventListener('change', async () => {
    const current = ++requestId;
    fields.replaceChildren();
    operation = null;
    submit.disabled = true;
    guidance.textContent = 'Loading resources…';
    let resources = [];
    try {
      resources = await api(`/assets/${asset.value}/resources`);
      if (current !== requestId) return;
      guidance.textContent = resources.length
        ? 'If the resource or action is missing, choose “Other” and describe what you tried.'
        : 'No resources are listed. You can still describe the issue below.';
    } catch (error) {
      if (current !== requestId) return;
      if (!state.user) { message(error.message, 'error'); return; }
      guidance.textContent = 'Resources could not be loaded. You can still report the issue.';
      fields.append(button('Retry loading resources', () => asset.dispatchEvent(new Event('change'))));
    }
    resource = select([
      ...resources.map(r => [r.resource_key, r.display_name]),
      ['UNKNOWN', 'I’m not sure'],
      ['UNSUPPORTED', 'Other resource or action']
    ], 'Choose a resource');
    const actions = box('stack');
    fields.append(label('Affected resource', resource), actions);
    resource.addEventListener('change', () => {
      actions.replaceChildren();
      const selected = resources.find(r => r.resource_key === resource.value);
      operation = null;
      if (selected) {
        operation = select(selected.operations.map(code => [code, operationLabel(code)]), 'Choose an action');
        actions.append(label('Affected operation', operation));
      }
    });
    submit.disabled = false;
  });

  return panel('Report an incident', form(async () => {
    if (submit.disabled) return;
    const incident_scope = operation
      ? { kind: 'RESOURCE', resource_key: resource.value, operation: operation.value }
      : { kind: resource.value };
    const created = await api('/tickets', {
      method: 'POST',
      body: { title: title.value, description: description.value, asset_id: Number(asset.value), incident_scope }
    });
    await showTicket(created.ticket_id);
    message(`Ticket #${created.ticket_id} created.`, 'success');
  }, label('Affected application', asset), guidance, fields, label('Incident title', title),
  label('Description and symptoms', description), submit));
}
function operationLabel(code) {
  return code === 'READ' ? 'Read / view' : statusText(code);
}
function reportedScope(scope) {
  if (!scope) return fact('Reported scope', 'Not recorded');
  if (scope.kind === 'UNKNOWN') return fact('Reported scope', 'Reporter was unsure');
  if (scope.kind === 'UNSUPPORTED') return fact('Reported scope', 'Other resource or action');
  const name = scope.resource_key.replaceAll('_', ' ');
  return box('facts', fact('Affected resource', name[0].toUpperCase() + name.slice(1)),
    fact('Affected operation', operationLabel(scope.operation)));
}
async function showTickets(offset = state.ticketOffset) {
  activate('tickets');
  const tickets = await api(`/tickets?limit=${PAGE_SIZE}&offset=${offset}`);
  const assets = await api('/assets');
  const assetNames = new Map(assets.map(a => [a.asset_id, a.asset_name]));
  state.ticketOffset = offset;
  const count = (s) => tickets.filter(t => s.includes(t.status)).length;
  const metrics = box('metrics', ...[
    ['Visible on this page', tickets.length], ['Assigned / investigating', count(['ASSIGNED','INVESTIGATING'])], ['Awaiting verification', count(['PENDING_VERIFICATION','EVIDENCE_REQUIRED','VERIFICATION_FAILED'])], ['Verified resolved', count(['VERIFIED_RESOLVED'])]
  ].map(([name,n]) => box('metric', el('small',name,'muted'),el('strong',n))));
  const list = box('ticket-list');
  for (const t of tickets) {
    const b = button('', () => showTicket(t.ticket_id)); b.className = 'ticket-row';
    b.append(box('ticket-label', el('strong', `#${t.ticket_id} · ${t.title}`), el('small', `${assetNames.get(t.asset_id) || `Asset #${t.asset_id}`} · ${when(t.created_at)}`)), status(t.status)); list.append(b);
  }
  if (!tickets.length) list.append(empty('No tickets on this page.'));
  const listPanel = panel(isEngineer() ? 'Assigned incidents' : isEmployee() ? 'My incidents' : 'All incidents', box('toolbar', el('p','Select a ticket to inspect its current state.','small'), button('Refresh', () => showTickets())), list, pagination(offset,tickets,showTickets));
  const queue = isEmployee()
    ? box('employee-grid', listPanel, createTicketForm(assets.filter(a => a.is_active)))
    : listPanel;
  $('page').replaceChildren(metrics, queue);
}

function recordList(title, records, render) {
  return panel(title, ...(records.length ? records.map(render) : [empty('No records yet.')]), pageLimit(records));
}
function diagnosticCard(record) {
  return box('record', box('row', el('strong',`${record.test_name} · #${record.diagnostic_id}`), status(record.status)), el('p',when(record.collected_at),'small'), record.error_message ? el('p',record.error_message,'danger') : null, details('Observed evidence',record.observed_result), details('Diagnostic context',record.parameters_snapshot));
}
function actionCard(action) {
  return box('record', el('strong',`Action #${action.action_id} · Engineer #${action.engineer_id}`), el('p',action.action_description,'description'),el('small',when(action.created_at),'muted'));
}
function auditCard(event) {
  return box('record', el('strong',statusText(event.event_type)),el('p',event.event_description),el('small',`${event.actor_type === 'SYSTEM' ? 'System' : `User #${event.actor_id}`} · ${when(event.created_at)}`,'muted'),details('Event details',event.event_details ?? {}));
}
async function showTicket(id) {
  const t = await api(`/tickets/${id}`);
  const assets = await api('/assets');
  const asset = assets.find(a => a.asset_id === t.asset_id);
  const heading = panel(`#${t.ticket_id} · ${t.title}`, box('toolbar',status(t.status),button('Refresh ticket',()=>showTicket(id))), el('p',t.description,'description'), box('facts',fact('Application',asset?.asset_name || `Asset #${t.asset_id}`),fact('Reported by',`User #${t.reported_by}`),fact('Assigned engineer',t.assigned_engineer_id ? `Engineer #${t.assigned_engineer_id}` : 'Unassigned'),fact('Created',when(t.created_at)),fact('Updated',when(t.updated_at)),fact('Suggested category ID',t.suggested_category_id),fact('Confirmed contract ID',t.confirmed_contract_version_id)));
  heading.append(reportedScope(t.incident_scope));
  activate('tickets');
  const back = box('toolbar',button('← Back to tickets',()=>showTickets()));
  if (isEmployee()) {
    $('page').replaceChildren(back,heading,panel('Incident progress',el('p',employeeProgress(t.status)),el('p','Technical evidence is restricted to authorized engineers and administrators.','small')));
    return;
  }
  const [categories, contracts, investigation, diagnostics, actions, attempts, audits] = await Promise.all([
    api('/incident-categories'), api('/contracts'), api(`/tickets/${id}/investigation`), api(`/tickets/${id}/diagnostics?limit=100`), api(`/tickets/${id}/corrective-actions?limit=100`), api(`/tickets/${id}/verification?limit=100`), api(`/tickets/${id}/audit?limit=100`)
  ]);
  const category = categories.find(c => c.category_id === (t.confirmed_category_id ?? t.suggested_category_id));
  const provisional = contracts.find(c => c.contract_version_id === t.provisional_contract_version_id);
  const confirmed = contracts.find(c => c.contract_version_id === t.confirmed_contract_version_id);
  heading.append(box('facts',fact('Category', category?.category_name || category?.category_code || 'Undetermined'),fact('Provisional contract',provisional ? `${provisional.contract_code} v${provisional.version_number}` : 'Not selected'),fact('Confirmed contract',confirmed ? `${confirmed.contract_code} v${confirmed.version_number}` : 'Not confirmed')));
  const operations = panel('Available workflow actions');
  const refresh = async (text) => { await showTicket(id); message(text,'success'); };
  const canDiagnose = ['ASSIGNED','INVESTIGATING'].includes(t.status);
  if (isAdmin() && t.status === 'OPEN' && !t.assigned_engineer_id) operations.append(button('Run initial classification',async()=>{ await api(`/tickets/${id}/classify`,{method:'POST'}); await refresh('Initial classification completed.'); },true));
  if (canDiagnose) {
    operations.append(box('record stack',el('h3','Collect diagnostics'),el('p','Access diagnostics use the reporter\u2019s administrator-verified application identity.','small'),form(async()=>{
      await api(`/tickets/${id}/diagnostics`,{method:'POST',body:{}}); await refresh('Diagnostic evidence recorded.');
    },formButton('Run diagnostics'))));
  }
  if (isEngineer() && t.status === 'ASSIGNED') operations.append(button('Start investigation',async()=>{await api(`/tickets/${id}/investigation/start`,{method:'POST'});await refresh('Investigation started.');},true));
  if (isEngineer() && t.status === 'INVESTIGATING' && !t.confirmed_contract_version_id) {
    const profiles = await api('/investigation/profiles');
    operations.append(confirmationForm(id,t,category,contracts,diagnostics,profiles,refresh));
  }
  if (isEngineer() && ['INVESTIGATING','VERIFICATION_FAILED','EVIDENCE_REQUIRED'].includes(t.status) && t.confirmed_contract_version_id) {
    const description = textarea({required:true,minLength:10,maxLength:2000});
    operations.append(box('record stack',el('h3','Record corrective action'),el('p','Perform the actual repair in Company Lab first. Recording a repair is not proof of recovery.','small'),form(async()=>{await api(`/tickets/${id}/corrective-actions`,{method:'POST',body:{action_description:description.value}});await refresh('Corrective action recorded. Ticket ready for verification.');},label('What was changed?',description),formButton('Submit repair for verification'))));
  }
  if (isEngineer() && ['PENDING_VERIFICATION','EVIDENCE_REQUIRED'].includes(t.status)) operations.append(box('record stack',el('h3','Automated verification'),el('p','The engine tests functional recovery and security. This may take several seconds if a target is unavailable.','small'),button(t.status === 'EVIDENCE_REQUIRED' ? 'Retry verification' : 'Run verification',async()=>{const report=await api(`/tickets/${id}/verification`,{method:'POST'}); await showTicket(id); const target=$('verification-detail'); if(target)target.replaceChildren(verificationReport(report)); message(`Verification outcome: ${report.attempt.outcome}.`,'success');},true)));
  if (operations.children.length === 1) operations.append(empty('No workflow action is available for your role and this ticket status.'));
  const inv = panel('Investigation',box('facts',fact('Root cause',investigation.root_cause || 'Not confirmed'),fact('Confirmed contract ID',investigation.confirmed_contract_version_id)),details('Bound recovery parameters',investigation.ticket_parameters ?? {}));
  const ver = recordList('Verification attempts',attempts,a=>box('record',box('row',el('strong',`Attempt #${a.attempt_number}`),status(a.outcome)),el('p',a.decision_reason || 'Verification pending.'),el('small',when(a.completed_at || a.started_at),'muted'),box('toolbar',button('View verification report',async()=>{const report=await api(`/tickets/${id}/verification/${a.attempt_id}`);$('verification-detail').replaceChildren(verificationReport(report));}))));
  const reportTarget=box('stack');reportTarget.id='verification-detail';ver.append(reportTarget);
  $('page').replaceChildren(back,heading,operations,inv,ver,recordList('Diagnostic evidence',diagnostics,diagnosticCard),recordList('Corrective action history',actions,actionCard),recordList('Audit history',audits,auditCard));
}
function employeeProgress(s) {
  const descriptions={OPEN:'Your incident is open and awaiting classification or assignment.',ASSIGNED:'An engineer has been assigned.',INVESTIGATING:'Your engineer is investigating the incident.',PENDING_VERIFICATION:'A corrective action has been submitted for automated verification.',VERIFICATION_FAILED:'Verification rejected the repair. Further corrective action is required.',EVIDENCE_REQUIRED:'Additional evidence is needed before the repair can be accepted.',VERIFIED_RESOLVED:'The repair passed all required verification checks.',PENDING_MANUAL_VERIFICATION:'The incident is awaiting manual verification.',MANUALLY_RESOLVED:'The incident was manually resolved.'};
  return descriptions[s] || statusText(s);
}
function confirmationForm(id,t,category,contracts,diagnostics,profiles,refresh) {
  if (t.incident_scope?.kind !== 'RESOURCE') {
    return box('record', el('strong','Automatic verification unavailable'),
      el('p','This report lacks a supported resource and operation. Ask the employee for a scoped report before attempting automated closure.'));
  }
  const root = textarea({required:true,minLength:10,maxLength:1000});
  const candidates = Object.entries(profiles).filter(([,p])=>p.category_code===category?.category_code);
  if (!candidates.length) return box('record',empty('No supported recovery profile for this category.'));
  const profile = select(candidates.map(([k,p])=>[k,p.name || k]));
  const contract = select([]); const evidence = select([]); const desc=el('p','','small');
  const submit=formButton('Confirm investigation');
  function refill() {
    const p = profiles[profile.value];
    const compatible = contracts.filter(c=>c.asset_id===t.asset_id && c.category_id===t.suggested_category_id && c.contract_code===p.contract_code && (!t.provisional_contract_version_id || c.contract_version_id===t.provisional_contract_version_id));
    const latest = t.provisional_contract_version_id ? compatible : compatible.sort((a,b)=>b.version_number-a.version_number).slice(0,1);
    const matching=diagnostics.filter(d=>d.parameters_snapshot.scope_revision===t.incident_scope.revision && d.test_function===p.required_evidence && (p.category_code!=='ACCESS_PERMISSION' || (d.status==='COLLECTED')));
    contract.replaceChildren(...select(latest.map(c=>[c.contract_version_id,`${c.contract_code} v${c.version_number}`]),'Select contract').childNodes);
    evidence.replaceChildren(...select(matching.map(d=>[d.diagnostic_id,`#${d.diagnostic_id} · ${d.test_name} · ${d.status}`]),'Select evidence').childNodes);
    desc.textContent=(!latest.length || !matching.length) ? 'A compatible contract and matching diagnostic evidence are required.' : 'Expected recovery values are bound by the backend from the selected profile.';
    submit.disabled=!latest.length || !matching.length;
  }
  profile.addEventListener('change',refill); refill();
  return box('record stack',el('h3','Confirm investigation'),form(async()=>{
    await api(`/tickets/${id}/investigation/confirm`,{method:'POST',body:{root_cause:root.value,contract_version_id:Number(contract.value),diagnostic_id:Number(evidence.value),profile_key:profile.value}});await refresh('Investigation confirmed and recovery requirements bound.');
  },label('Root cause',root),label('Approved recovery profile',profile),label('Contract version',contract),label('Supporting diagnostic record',evidence),desc,submit));
}
function verificationReport(report) {
  const a=report.attempt;const results=report.results;
  const proof = a.parameters_snapshot?._investigation?.binding;
  const coverage = proof ? box('facts', fact('Resource',proof.resource_key), fact('Operation',proof.operation),
    fact('Target account',a.parameters_snapshot.authorized_account_alias), fact('Mapping', '#' + proof.mapping_id),
    fact('Scope revision',proof.scope_revision)) : el('p','Historical attempt without incident coverage.','small');
  return box('record stack',coverage,box('row',el('h3',`Verification attempt #${a.attempt_number}`),status(a.outcome)),el('p',a.decision_reason || 'Verification in progress.'),el('p',`${results.filter(r=>r.status==='PASSED').length} passed · ${results.filter(r=>r.status==='FAILED').length} failed · ${results.filter(r=>r.status==='INCONCLUSIVE').length} inconclusive`,'verification-summary'),...results.map(r=>box('record',box('row',el('strong',r.test_name),status(r.status)),el('small',`${r.test_type} · ${r.is_mandatory?'Mandatory':'Optional'}`,'muted'),r.error_message?el('p',r.error_message,'danger'):null,box('columns',box('stack',el('strong','Expected'),el('pre',JSON.stringify(r.expected_result,null,2))),box('stack',el('strong','Observed'),el('pre',JSON.stringify(r.actual_result,null,2)))))),details('Attempt parameter snapshot',a.parameters_snapshot));
}
async function showNotifications(offset=state.notificationOffset) {
  activate('notifications');
  const items=await api(`/notifications?unread_only=${state.unread}&limit=${PAGE_SIZE}&offset=${offset}`);state.notificationOffset=offset;
  const filter=input('checkbox',{checked:state.unread});filter.addEventListener('change',()=>run(async()=>{state.unread=filter.checked;await showNotifications(0);}));
  const section=panel('Your notifications',box('toolbar',label('Unread only',filter),button('Refresh',()=>showNotifications())),...items.map(n=>box('record',box('row',el('strong',`Ticket #${n.ticket_id}`),el('small',n.is_read?'Read':'Unread','muted')),el('p',n.message),el('small',when(n.created_at),'muted'),box('toolbar',button('Open ticket',()=>showTicket(n.ticket_id)),!n.is_read?button('Mark as read',async()=>{await api(`/notifications/${n.notification_id}/read`,{method:'PATCH'});await showNotifications(offset);message('Notification marked as read.','success');}):null))),!items.length?empty('No notifications on this page.'):null,pagination(offset,items,showNotifications));
  $('page').replaceChildren(section);
}

const CHECKS = {
  access_policy:'Access policy', resource_access_allowed:'Required resource access', forbidden_resource_denied:'Prohibited resource denied', anonymous_resource_denied:'Anonymous access denied', application_health:'Application availability', resource_content_matches:'Resource content matches', other_account_denied:'Other account denied', database_query:'Database query', database_security:'Database security'
};
const REQUIRED = {
  ACCESS_PERMISSION:['access_policy','resource_access_allowed','forbidden_resource_denied'],
  APPLICATION_FAILURE:['application_health','resource_content_matches','other_account_denied','anonymous_resource_denied'],
  DATABASE_CONNECTIVITY:['database_query','database_security','resource_content_matches','other_account_denied','anonymous_resource_denied']
};
function identityPanel(assets) {
  const content = box('stack');
  async function load(offset = 0) {
    const [employees, rows] = await Promise.all([
      api('/identity-mappings/employees'),
      api(`/identity-mappings?limit=${PAGE_SIZE}&offset=${offset}`)
    ]);
    const employee = select(employees.map(e => [e.user_id, `${e.full_name} (${e.username})`]), 'Choose employee');
    const asset = select(assets.filter(a => a.is_active).map(a => [a.asset_id, a.asset_name]), 'Choose application');
    const target = input('number', {required:true, min:1, max:2147483647, step:1});
    const pair = () => ({employee_id: Number(employee.value), asset_id: Number(asset.value)});
    const check = button('Check current mapping', async () => {
      if (!employee.reportValidity() || !asset.reportValidity()) return;
      const row = await api(`/identity-mappings/resolve?${new URLSearchParams(pair())}`);
      message(`Verified mapping #${row.mapping_id} to ${row.target_username} (target #${row.target_user_id}).`, 'success');
    });
    const create = form(async () => {
      const row = await api('/identity-mappings', {
        method:'POST', body:{...pair(), target_user_id:Number(target.value)}
      });
      message(`Created mapping #${row.mapping_id} for ${row.target_username}.`, 'success');
      await load();
    }, label('Helpdesk employee', employee), label('Application', asset), check,
    label('Target user ID', target), formButton('Validate and create mapping'));
    const history = rows.map(row => {
      const name = assets.find(a => a.asset_id === row.asset_id)?.asset_name || `Asset #${row.asset_id}`;
      const entry = box('record stack',
        el('strong', `#${row.mapping_id} · ${name} · ${row.target_username}`),
        el('p', `Employee #${row.employee_id} → Target #${row.target_user_id}`),
        el('small', `Created by #${row.created_by} · ${when(row.created_at)}`));
      if (row.deactivated_at) {
        entry.append(el('small', `Deactivated by #${row.deactivated_by} · ${when(row.deactivated_at)}`));
      } else {
        entry.append(button('Deactivate mapping', async () => {
          if (!window.confirm(`Deactivate mapping #${row.mapping_id} for ${row.target_username} in ${name}?`)) return;
          await api(`/identity-mappings/${row.mapping_id}/deactivate`, {method:'POST'});
          message('Mapping deactivated. History retained.', 'success');
          await load(offset);
        }));
      }
      return entry;
    });
    content.replaceChildren(create, el('h3', 'Mapping history'),
      ...(history.length ? history : [empty('No mappings on this page.')]),
      pagination(offset, rows, load));
  }
  return panel('Employee identity mappings',
    el('p', 'Use the target application’s user ID. Company Lab requires a matching username. Check a mapping to verify it against the current account.', 'small'),
    button('Manage employee identities', () => load()), content);
}
async function showAdmin() {
  if (!isAdmin()) throw new Error('Administrator access required.');
  activate('admin');
  const [assets,categories,engineers,contracts] = await Promise.all([api('/assets'),api('/incident-categories'),api('/engineers'),api('/contracts')]);
  const categoryName = id => categories.find(c=>c.category_id===id)?.category_name || `Category #${id}`;
  const assetName = id => assets.find(a=>a.asset_id===id)?.asset_name || `Asset #${id}`;
  const assetLabel=input('text',{required:true,maxLength:80});
  const description=textarea({maxLength:200});
  const url=input('text',{value:assets[0]?.base_url || 'http://127.0.0.1:8001',readOnly:true});
  const assetsPanel=panel('Application assets',...assets.map(a=>box('record',box('row',el('strong',`${a.asset_name} · #${a.asset_id}`),el('small',a.is_active?'Active':'Inactive','muted')),el('p',a.base_url),el('small',a.description || 'No description','muted'))),!assets.length?empty('No registered assets.'):null,append(el('details'),el('summary','Register application'),form(async()=>{await api('/assets',{method:'POST',body:{asset_name:assetLabel.value,base_url:url.value,description:description.value || null}});await showAdmin();message('Application registered.','success');},label('Application name',assetLabel),label('Approved local base URL',url),label('Description',description),formButton('Register asset'))));
  const engineersPanel=panel('Engineer specializations',...engineers.map(e=>{
    const selected=new Set((e.specializations || []).map(s=>s.category_id));
    const fields=categories.map(c=>({id:c.category_id,field:input('checkbox',{checked:selected.has(c.category_id)}),name:c.category_name}));
    return box('record stack',el('strong',`${e.full_name || e.username} · #${e.user_id}`),el('small',e.username,'muted'),form(async()=>{await api(`/engineers/${e.user_id}/specializations`,{method:'PUT',body:{category_ids:fields.filter(f=>f.field.checked).map(f=>f.id)}});await showAdmin();message('Engineer specializations updated.','success');},box('check-list',...fields.map(f=>label(f.name,f.field))),formButton('Save specializations')));
  }),!engineers.length?empty('No active engineers.'):null);
  const contractsPanel=panel('Approved resolution contracts',...contracts.map(c=>box('record',box('row',el('strong',`${c.contract_code} · v${c.version_number}`),el('small',`#${c.contract_version_id}`,'muted')),el('p',c.contract_name),el('small',`${categoryName(c.category_id)} · ${assetName(c.asset_id)}`,'muted'),details('Contract definition',c.contract_definition))),!contracts.length?empty('No contracts registered.'):null);
  const activeAssets=assets.filter(a=>a.is_active);
  const supported=categories.filter(c=>REQUIRED[c.category_code]);
  if (activeAssets.length && supported.length) {
    const category=select(supported.map(c=>[c.category_id,c.category_name]));
    const asset=select(activeAssets.map(a=>[a.asset_id,a.asset_name]));
    const code=input('text',{required:true,maxLength:50,pattern:'[A-Z][A-Z0-9_]*'});
    const name=input('text',{required:true,maxLength:100});
    const version=input('number',{required:true,min:1,max:2147483647,step:1,value:1});
    const checkList=box('check-list');let fields=[];
    function fillChecks(){
      const cat=supported.find(c=>c.category_id===Number(category.value));
      const required=REQUIRED[cat.category_code];
      fields=Object.entries(CHECKS).map(([key,name])=>({key,name,field:input('checkbox',{checked:required.includes(key),disabled:required.includes(key)})}));
      checkList.replaceChildren(...fields.map(f=>label(`${f.name}${required.includes(f.key)?' (required)':''}`,f.field)));
    }
    category.addEventListener('change',fillChecks);fillChecks();
    contractsPanel.append(append(el('details'),el('summary','Register a contract version'),form(async()=>{
      await api('/contracts',{method:'POST',body:{contract_code:code.value,version_number:Number(version.value),contract_name:name.value,category_id:Number(category.value),asset_id:Number(asset.value),checks:fields.filter(f=>f.field.checked).map(f=>f.key)}});
      await showAdmin();message('Contract version registered.','success');
    },el('p','Existing contract versions are immutable. Use the next version number for a new version of an existing contract family. The backend validates the required checks.','small'),label('Category',category),label('Application',asset),label('Contract code (uppercase)',code),label('Contract name',name),label('Version number',version),checkList,formButton('Approve contract version'))));
  }
  $('page').replaceChildren(el('p','Manage registered assets, engineer specializations and immutable contracts. Ticket audit and verification history are available from Incident tickets.','muted'),box('columns',assetsPanel,engineersPanel),identityPanel(assets),contractsPanel);
}
