'use strict';

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

const ICONS = {
  overview: '<path d="M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z"/>',
  jobs: '<path d="M9 7V5h6v2M5 7h14v12H5zM9 12h6M9 16h4"/>',
  applications: '<path d="M7 3h8l4 4v14H7zM15 3v4h4M10 12l2 2 4-4"/>',
  outreach: '<path d="M4 6h16v12H4zM4 7l8 6 8-6"/>',
  companies: '<path d="M5 21V4h9v17M14 9h5v12M8 8h3M8 12h3M8 16h3M17 13h1M17 17h1"/>',
  ai: '<path d="M12 3l1.7 4.8L18 10l-4.3 2.2L12 17l-1.7-4.8L6 10l4.3-2.2zM19 15l.9 2.1L22 18l-2.1.9L19 21l-.9-2.1L16 18l2.1-.9z"/>',
  profile: '<path d="M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM5 21a7 7 0 0 1 14 0"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
  refresh: '<path d="M20 6v5h-5M4 18v-5h5M18.5 9A7 7 0 0 0 6.2 6.2L4 8.5M5.5 15A7 7 0 0 0 17.8 17.8L20 15.5"/>',
  arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  check: '<path d="M20 6L9 17l-5-5"/>',
  alert: '<path d="M12 3l9 17H3zM12 9v5M12 17h.01"/>',
  send: '<path d="M22 2L11 13M22 2l-7 20-4-9-9-4z"/>',
  mail: '<path d="M4 6h16v12H4zM4 7l8 6 8-6"/>',
  external: '<path d="M14 4h6v6M20 4l-9 9M19 14v5H5V5h5"/>',
  spark: '<path d="M12 3l1.7 4.8L18 10l-4.3 2.2L12 17l-1.7-4.8L6 10l4.3-2.2zM19 15l.9 2.1L22 18l-2.1.9L19 21l-.9-2.1L16 18l2.1-.9z"/>',
  file: '<path d="M7 3h8l4 4v14H7zM15 3v4h4M9 12h6M9 16h4"/>',
  download: '<path d="M12 3v12M7 10l5 5 5-5M5 20h14"/>',
  close: '<path d="M6 6l12 12M18 6L6 18"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  upload: '<path d="M12 16V4M7 9l5-5 5 5M5 20h14"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  target: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
  users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
  shield: '<path d="M12 3l8 4v5c0 5-3.5 8-8 9-4.5-1-8-4-8-9V7z"/><path d="M9 12l2 2 4-4"/>',
  link: '<path d="M10 13a5 5 0 0 0 7.5.5l2-2a5 5 0 0 0-7-7l-1 1M14 11a5 5 0 0 0-7.5-.5l-2 2a5 5 0 0 0 7 7l1-1"/>',
  calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/>',
  play: '<path d="M8 5l11 7-11 7z"/>',
  building: '<path d="M5 21V4h9v17M14 9h5v12M8 8h3M8 12h3M8 16h3M17 13h1M17 17h1"/>',
  chevron: '<path d="M9 6l6 6-6 6"/>',
  briefcase: '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5h6v2M3 12h18M10 12v2h4v-2"/>'
};

const ROUTE_META = {
  overview: ['Workspace', 'Overview'],
  jobs: ['Discover', 'Jobs'],
  applications: ['Pipeline', 'Applications'],
  outreach: ['Pipeline', 'Outreach'],
  companies: ['Network', 'Companies'],
  ai: ['Copilot', 'AI Studio'],
  profile: ['Settings', 'Profile']
};

const STATUS_LABELS = {
  draft: 'Draft',
  sent: 'Sent',
  failed: 'Failed',
  skipped: 'Skipped',
  ready: 'Ready',
  applied: 'Applied',
  interview: 'Interview',
  offer: 'Offer',
  rejected: 'Rejected',
  archived: 'Archived'
};

const state = {
  route: 'overview',
  dashboard: null,
  ai: null,
  jobFilters: { role: 'sde', min_score: '0.375', q: '', source: '', remote: '', min_stipend: '0' },
  jobOffset: 0,
  jobTotal: 0,
  outreachStatus: '',
  companyTab: 'companies',
  companyFilters: { q: '', city: '', source: '' },
  contactFilters: { search: '', risk: '' }
};

function icon(name, cls = '') {
  return `<svg class="${cls}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[name] || ICONS.spark}</svg>`;
}

function esc(value) {
  return String(value ?? '').replace(/[&<>"']/g, char => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[char]));
}

function attr(value) {
  return esc(value).replace(/`/g, '&#96;');
}

function safeUrl(value) {
  const raw = String(value ?? '').trim();
  if (!raw) return '';
  try {
    const url = new URL(raw, location.origin);
    return url.protocol === 'http:' || url.protocol === 'https:' ? url.href : '';
  } catch {
    return '';
  }
}

function initials(name) {
  return String(name || 'JA').split(/\s+/).filter(Boolean).slice(0, 2).map(part => part[0]).join('').toUpperCase();
}

function fmtNumber(value) {
  return Number(value || 0).toLocaleString('en-IN');
}

function asDate(value) {
  if (!value) return null;
  const raw = String(value);
  if (/^\d{10,13}$/.test(raw)) {
    const numeric = Number(raw);
    return new Date(raw.length <= 10 ? numeric * 1000 : numeric);
  }
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

function fmtDate(value) {
  if (!value) return '—';
  const date = asDate(value);
  if (!date) return String(value).slice(0, 10);
  return date.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
}

function fmtRelative(value) {
  if (!value) return '—';
  const date = asDate(value);
  if (!date) return '';
  const seconds = Math.round((date.getTime() - Date.now()) / 1000);
  const units = [
    ['year', 31536000], ['month', 2592000], ['week', 604800],
    ['day', 86400], ['hour', 3600], ['minute', 60]
  ];
  for (const [unit, size] of units) {
    if (Math.abs(seconds) >= size) {
      const value = Math.round(seconds / size);
      return new Intl.RelativeTimeFormat('en', { numeric: 'auto' }).format(value, unit);
    }
  }
  return 'just now';
}

function salaryText(job) {
  const min = Number(job.salary_min || 0);
  const max = Number(job.salary_max || 0);
  if (!min && !max) return 'Stipend unknown';
  const format = value => value >= 100000 ? `₹${(value / 100000).toFixed(1)}L` : `₹${Math.round(value).toLocaleString('en-IN')}`;
  if (min && max && min !== max) return `${format(min)}–${format(max)}`;
  return min ? format(min) : format(max);
}

function statusBadge(status) {
  const tone = {
    sent: 'green', ready: 'blue', applied: 'blue', interview: 'violet',
    offer: 'green', failed: 'red', rejected: 'red', skipped: 'amber',
    draft: 'ghost', archived: 'ghost'
  }[status] || 'ghost';
  return `<span class="badge ${tone}">${esc(STATUS_LABELS[status] || status || 'Unknown')}</span>`;
}

function riskBadge(risk) {
  const level = risk?.level || 'low';
  if (level === 'low') return '<span class="badge green">Verified</span>';
  const label = level === 'high' ? 'High risk' : 'Verify';
  return `<span class="badge ${level === 'high' ? 'red' : 'amber'}">${label}</span>`;
}

function modeBadge(mode) {
  return `<span class="badge ${mode === 'groq' ? 'violet' : 'blue'}">${mode === 'groq' ? 'Groq AI' : 'Grounded offline'}</span>`;
}

function fitClass(score) {
  if (score >= 0.7) return '';
  if (score >= 0.4) return ' mid';
  return ' low';
}

function recommendationTone(recommendation) {
  return {
    Apply: 'green',
    Consider: 'blue',
    'Research first': 'amber',
    Skip: 'red'
  }[recommendation] || 'ghost';
}

function jobRiskBadge(risk) {
  const level = risk?.level || 'unknown';
  if (level === 'unknown') return '<span class="badge ghost">Unverified</span>';
  if (level === 'high') return '<span class="badge red">High risk</span>';
  if (level === 'medium') return '<span class="badge amber">Verify posting</span>';
  if (risk?.liveness === 'stale') return '<span class="badge amber">Stale</span>';
  if (risk?.liveness === 'aging') return '<span class="badge amber">Aging</span>';
  return '<span class="badge green">Fresh</span>';
}

function normalFit(fit, fallback = {}) {
  if (fit && typeof fit === 'object') return { ...fallback, ...fit };
  const score = Number(fit ?? fallback.score ?? 0);
  return {
    ...fallback,
    score,
    overall: Math.min(5, Math.max(1, 1 + score * 4)),
    confidence: 0,
    recommendation: '',
    rubric: [],
    evidence: [],
    covered: fallback.covered || [],
    missing: fallback.missing || []
  };
}

function toast(message, type = 'info') {
  const stack = $('#toasts');
  const node = document.createElement('div');
  node.className = `toast ${type}`;
  node.innerHTML = `${icon(type === 'error' ? 'alert' : type === 'success' ? 'check' : 'spark')}<span>${esc(message)}</span>`;
  stack.appendChild(node);
  window.setTimeout(() => node.remove(), 4600);
}

async function api(path, options = {}) {
  let response;
  try {
    response = await fetch(path, {
      headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
      ...options
    });
  } catch {
    throw new Error('Cannot reach the JobAgent server. Check that it is still running and try again.');
  }
  const text = await response.text();
  let data = {};
  try { data = text ? JSON.parse(text) : {}; } catch { data = { detail: text }; }
  if (!response.ok) throw new Error(data.detail || `Request failed (${response.status})`);
  return data;
}

function setBusy(button, label = 'Working…') {
  if (!button) return () => {};
  const original = button.innerHTML;
  button.disabled = true;
  button.innerHTML = `<span class="spinner" style="width:14px;height:14px;border-width:1.5px"></span><span>${esc(label)}</span>`;
  return () => {
    button.disabled = false;
    button.innerHTML = original;
  };
}

function downloadText(filename, text, type = 'text/plain') {
  const blob = new Blob([text], { type });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function loadingHTML(label = 'Loading…') {
  return `<div class="loading-panel"><div class="spinner"></div><p>${esc(label)}</p></div>`;
}

function emptyHTML(iconName, title, body, action = '') {
  return `<div class="empty"><div class="empty-icon">${icon(iconName)}</div><strong>${esc(title)}</strong><p>${esc(body)}</p>${action}</div>`;
}

function routeFromHash() {
  const value = location.hash.replace(/^#\/?/, '').split('?')[0];
  return ROUTE_META[value] ? value : 'overview';
}

function navigate(route) {
  location.hash = `#/${route}`;
}

function closeNav() {
  document.body.classList.remove('nav-open');
  $('#menuButton')?.setAttribute('aria-expanded', 'false');
}

function syncChrome() {
  const ai = state.dashboard?.ai || state.ai;
  const smtp = state.dashboard?.smtp;
  const dot = $('#aiDot');
  const label = $('#aiLabel');
  const pill = $('#aiPill');
  if (dot && label) {
    dot.className = `status-dot ${ai?.enabled ? 'on' : 'off'}`;
    label.textContent = ai?.enabled ? 'Groq AI ready' : 'Grounded AI mode';
  }
  if (pill) {
    pill.innerHTML = `<span class="status-dot ${ai?.enabled ? 'on' : 'off'}"></span><span class="ai-pill-label">${ai?.enabled ? 'Groq AI' : 'Offline AI'}</span>`;
  }
  if (smtp) {
    $('#smtpLabel').textContent = smtp.configured ? `SMTP · ${smtp.sender}` : 'SMTP not configured';
  }
  const route = routeFromHash();
  const meta = ROUTE_META[route];
  $('#pageEyebrow').textContent = meta[0];
  $('#pageTitle').textContent = meta[1];
  document.title = `${meta[1]} · JobAgent`;
  $$('.nav-item').forEach(item => item.classList.toggle('active', item.dataset.route === route));
}

async function render() {
  const route = routeFromHash();
  state.route = route;
  syncChrome();
  closeNav();
  const view = $('#view');
  view.innerHTML = loadingHTML('Loading your command center…');
  try {
    if (route === 'overview') await renderOverview();
    else if (route === 'jobs') await renderJobs();
    else if (route === 'applications') await renderApplications();
    else if (route === 'outreach') await renderOutreach();
    else if (route === 'companies') await renderCompanies();
    else if (route === 'ai') await renderAIStudio();
    else if (route === 'profile') await renderProfile();
  } catch (error) {
    view.innerHTML = `<div class="card card-pad">${emptyHTML('alert', 'Something went wrong', error.message,
      `<button class="button" onclick="render()">Try again</button>`)}</div>`;
    toast(error.message, 'error');
  }
}

async function refreshChrome() {
  try {
    state.dashboard = await api('/dashboard');
    state.ai = state.dashboard.ai;
    syncChrome();
  } catch (error) {
    toast(error.message, 'error');
  }
}

async function bestJobs(limit = 5, minScore = 0.15) {
  let result = await api(`/jobs?role=sde&min_score=${encodeURIComponent(minScore)}&limit=${limit}`);
  if (!result.results.length) {
    result = await api(`/jobs?role=&min_score=${encodeURIComponent(minScore)}&limit=${limit}`);
  }
  return result;
}

function jobRow(job, fit, covered = [], missing = [], compact = false) {
  fit = normalFit(fit, { covered, missing });
  const percent = Math.round(Number(fit.score || 0) * 100);
  const verdict = fit.recommendation || fit.fit_label || 'Unscored';
  return `<div class="job-row" data-job="${attr(job.key)}" role="button" tabindex="0">
    <div class="company-mark">${esc(initials(job.company))}</div>
    <div class="grow">
      <div class="job-title">${esc(job.title)}</div>
      <div class="job-sub">${esc(job.company)} · ${esc(job.location || 'Location not listed')} · ${esc(job.source)}</div>
      ${compact ? '' : `<div class="skill-chips">${(fit.covered || []).slice(0, 4).map(skill => `<span class="chip">${esc(skill)}</span>`).join('')}${(fit.missing || []).slice(0, 3).map(skill => `<span class="chip missing">${esc(skill)}</span>`).join('')}</div>`}
    </div>
    <div class="fit${fitClass(fit.score)}">
      <div class="fit-top"><span>${esc(verdict)}</span><b>${Number(fit.overall || 0).toFixed(1)}/5</b></div>
      <div class="bar"><i style="width:${percent}%"></i></div>
      ${compact ? '' : `<div class="hint" style="font-size:9px">${esc(fit.confidence ? `${fit.confidence}% confidence` : 'Evidence confidence unknown')}</div>`}
    </div>
    <div class="job-side">
      ${jobRiskBadge(job.risk)}
      <div>${job.remote ? 'Remote' : 'Onsite'} · ${esc(fmtRelative(job.posted_at))}</div>
    </div>
  </div>`;
}

async function renderOverview() {
  const [dashboard, jobs, outreach] = await Promise.all([
    api('/dashboard'), bestJobs(5), api('/outreach?limit=5')
  ]);
  if (state.route !== 'overview') return;
  state.dashboard = dashboard;
  state.ai = dashboard.ai;
  syncChrome();
  const stats = dashboard.stats;
  const highRisk = stats.contact_risks?.high || 0;
  const firstName = (StateProfileName() || 'there').split(' ')[0];
  const maxSource = Math.max(1, ...dashboard.sources.map(item => item.jobs));
  const hour = new Date().getHours();
  const greeting = hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening';
  $('#view').innerHTML = `
    <div class="stack">
      <section class="hero">
        <div>
          <span class="eyebrow">${esc(greeting)}, ${esc(firstName)}</span>
          <h2>Run your search like a system, not a scramble.</h2>
          <p>Find high-signal roles, prepare grounded applications, and keep every outreach and interview decision in one place. Nothing leaves without your approval.</p>
        </div>
        <div class="hero-actions">
          <button class="button" id="overviewJobs">${icon('target')} Review matches</button>
          <button class="button ghost" id="overviewAi">${icon('spark')} Open AI studio</button>
        </div>
      </section>

      <section class="stat-grid">
        ${statCard('jobs', 'Live jobs', stats.jobs, `${dashboard.sources.length} sources`)}
        ${statCard('applications', 'Applications', stats.applications, `${stats.sent} emails sent`)}
        ${statCard('send', 'Emails sent', stats.sent, `${stats.drafts} drafts waiting`, 'green')}
        ${statCard('users', 'Contacts', stats.contacts, `${highRisk} need review`, highRisk ? 'amber' : 'teal')}
        ${statCard('companies', 'Companies', fmtNumber(stats.companies), `${fmtNumber(stats.company_sends)} contacted`, 'violet')}
      </section>

      <div class="split">
        <div class="stack">
          <section class="card">
            <div class="card-head">
              <div><h2>Best live matches</h2><p>Ranked against your saved profile, not a keyword guess.</p></div>
              <button class="link-button" id="allJobs">View all ${icon('arrow')}</button>
            </div>
            <div class="card-body job-list">
              ${jobs.results.length ? jobs.results.map(item => jobRow(item.job, item.fit, item.covered, item.missing, true)).join('') : emptyHTML('search', 'No ranked matches yet', 'Refresh live jobs or lower the match threshold.')}
            </div>
          </section>

          <section class="card">
            <div class="card-head"><div><h2>Recent outreach</h2><p>Drafts and sends that need a human decision.</p></div><button class="link-button" id="allOutreach">Open outreach ${icon('arrow')}</button></div>
            <div class="card-body">
              ${outreach.entries.length ? `<div class="list">${outreach.entries.map(entry => `
                <div class="list-item" data-outreach="${entry.id}">
                  <div class="list-icon ${entry.status === 'sent' ? 'green' : entry.status === 'failed' ? 'red' : 'amber'}">${icon(entry.status === 'sent' ? 'send' : 'mail')}</div>
                  <div class="list-main"><strong>${esc(entry.company)}</strong><span>${esc(entry.job_title)} · ${esc(entry.contact_email)}</span></div>
                  <div class="list-end">${statusBadge(entry.status)}<div>${esc(fmtRelative(entry.updated_at))}</div></div>
                </div>`).join('')}</div>` : emptyHTML('mail', 'No outreach yet', 'Create a draft when a role and a verified contact line up.')}
            </div>
          </section>
        </div>

        <div class="stack">
          <section class="card">
            <div class="card-head"><div><h2>Source mix</h2><p>Where the current job inventory comes from.</p></div></div>
            <div class="card-body source-bars">
              ${dashboard.sources.slice(0, 6).map(item => `<div class="source-row"><span>${esc(item.name)}</span><div class="bar"><i style="width:${Math.max(3, item.jobs / maxSource * 100)}%"></i></div><b>${fmtNumber(item.jobs)}</b></div>`).join('') || '<p class="hint">No jobs saved yet.</p>'}
            </div>
          </section>

          <section class="card">
            <div class="card-head"><div><h2>Needs attention</h2><p>Small queues that compound into outcomes.</p></div></div>
            <div class="card-body">
              <div class="list">
                ${attentionItem('draft', `${stats.drafts} draft${stats.drafts === 1 ? '' : 's'} waiting`, 'Review before any send', stats.drafts ? 'amber' : 'green')}
                ${attentionItem('shield', `${highRisk} high-risk contact${highRisk === 1 ? '' : 's'}`, 'Verify role inbox or domain match', highRisk ? 'red' : 'green')}
                ${attentionItem('alert', `${fmtNumber(stats.high_risk_postings || 0)} high-risk tech internship${stats.high_risk_postings === 1 ? '' : 's'}`, `${fmtNumber(stats.stale_postings || 0)} stale or closed in scope; verify before applying`, stats.high_risk_postings ? 'red' : 'green')}
                ${attentionItem('alert', `${stats.failed} failed send${stats.failed === 1 ? '' : 's'}`, 'Check SMTP and recipient state', stats.failed ? 'red' : 'green')}
                ${attentionItem('calendar', `${stats.applications} prepared packet${stats.applications === 1 ? '' : 's'}`, 'Move applications through the tracker', stats.applications ? 'amber' : 'green')}
              </div>
            </div>
          </section>

          <section class="card">
            <div class="card-head"><div><h2>AI status</h2><p>${dashboard.ai.enabled ? 'Groq is enabled for grounded generation.' : 'Deterministic mode is fully usable offline.'}</p></div></div>
            <div class="card-body">
              <div class="settings-line"><span>Mode</span><b>${esc(dashboard.ai.mode)}</b></div>
              <div class="settings-line"><span>Model</span><b>${esc(dashboard.ai.model || 'local fallback')}</b></div>
              <div class="settings-line"><span>SMTP</span><b>${dashboard.smtp.configured ? 'Configured' : 'Not configured'}</b></div>
              <div class="row" style="margin-top:12px"><button class="button ghost small" id="aiFromOverview">${icon('spark')} Interview brief</button></div>
            </div>
          </section>
        </div>
      </div>
    </div>`;
  $('#overviewJobs')?.addEventListener('click', () => navigate('jobs'));
  $('#overviewAi')?.addEventListener('click', () => navigate('ai'));
  $('#allJobs')?.addEventListener('click', () => navigate('jobs'));
  $('#allOutreach')?.addEventListener('click', () => navigate('outreach'));
  $('#aiFromOverview')?.addEventListener('click', () => navigate('ai'));
  $$('[data-job]').forEach(node => {
    node.onclick = () => openJob(node.dataset.job);
    node.onkeydown = event => {
      if (event.key !== 'Enter' && event.key !== ' ') return;
      event.preventDefault();
      openJob(node.dataset.job);
    };
  });
  $$('[data-outreach]').forEach(node => { node.onclick = () => openOutreachDetail(Number(node.dataset.outreach)); });
}

function StateProfileName() {
  return state.dashboard?.profile_name || '';
}

function statCard(iconName, label, value, note, tone = '') {
  return `<div class="stat" style="--stat-color:var(--${tone === 'green' ? 'green' : tone === 'amber' ? 'amber' : tone === 'teal' ? 'teal' : tone === 'violet' ? 'violet' : 'accent-strong'})">
    <div class="stat-label">${icon(iconName)} ${esc(label)}</div>
    <div class="stat-value">${typeof value === 'number' ? fmtNumber(value) : esc(value)}</div>
    <div class="stat-note">${esc(note)}</div>
  </div>`;
}

function attentionItem(iconName, title, note, tone) {
  return `<div class="list-item"><div class="list-icon ${tone}">${icon(iconName)}</div><div class="list-main"><strong>${esc(title)}</strong><span>${esc(note)}</span></div></div>`;
}

async function renderJobs(append = false) {
  const filters = state.jobFilters;
  if (!append) state.jobOffset = 0;
  const params = new URLSearchParams({
    role: filters.role, skills: '', min_score: filters.min_score,
    limit: '24', offset: String(state.jobOffset), q: filters.q,
    source: filters.source, min_stipend: filters.min_stipend
  });
  if (filters.remote) params.set('remote', filters.remote === 'remote' ? 'true' : 'false');
  const result = await api(`/jobs?${params}`);
  if (state.route !== 'jobs') return;
  state.jobTotal = result.total;
  const view = $('#view');
  if (!append) {
    view.innerHTML = `
      <div class="stack">
        <section class="card card-pad">
          <form class="toolbar" id="jobFilters">
            <div class="search">${icon('search')}<input id="jobSearch" type="search" placeholder="Search title, company, location, description…" value="${attr(filters.q)}"></div>
            <select id="jobRole" aria-label="Role">
              ${roleOptions(filters.role)}
            </select>
            <select id="jobScore" aria-label="Minimum fit">
              ${[['0', 'Any fit'], ['0.375', '2.5+/5'], ['0.5', '3.0+/5'], ['0.625', '3.5+/5'], ['0.75', '4.0+/5']].map(([value, label]) => `<option value="${value}" ${filters.min_score === value ? 'selected' : ''}>${label}</option>`).join('')}
            </select>
            <select id="jobSource" aria-label="Source"><option value="">All sources</option>${result.sources.map(source => `<option value="${attr(source)}" ${filters.source === source ? 'selected' : ''}>${esc(source)}</option>`).join('')}</select>
            <select id="jobRemote" aria-label="Work mode">
              <option value="">Any mode</option>
              <option value="remote" ${filters.remote === 'remote' ? 'selected' : ''}>Remote</option>
              <option value="onsite" ${filters.remote === 'onsite' ? 'selected' : ''}>Onsite</option>
            </select>
            <select id="jobStipend" aria-label="Stipend floor">
              ${[['0', 'Any stipend'], ['25000', '₹25k+'], ['30000', '₹30k+'], ['40000', '₹40k+'], ['50000', '₹50k+']].map(([value, label]) => `<option value="${value}" ${filters.min_stipend === value ? 'selected' : ''}>${label}</option>`).join('')}
            </select>
            <button class="button" type="submit">${icon('search')} Find</button>
          </form>
          <div class="row between"><div class="hint">Showing <b id="jobCount">${result.count}</b> of <b id="jobTotal">${fmtNumber(result.total)}</b> in-scope matches (India onsite or remote worldwide). Fit is a five-dimension rubric; verify risk flags before applying.</div><button class="link-button" id="clearJobFilters">Reset filters</button></div>
        </section>
        <section class="card">
          <div class="card-head"><div><h2>Ranked opportunities</h2><p>Fit uses requirement weight, profile evidence, role alignment, stipend and freshness. Open a role for the breakdown and posting-health signals.</p></div><div class="row"><button class="button ghost small" id="syncJobs">${icon('refresh')} Sync feeds</button><button class="button small" id="discoverJobs">${icon('search')} Discover</button></div></div>
          <div class="card-body job-list" id="jobList"></div>
        </section>
        <div class="row" id="jobMoreWrap" hidden><button class="button ghost" id="jobMore">Load more roles</button></div>
      </div>`;
    $('#jobFilters').addEventListener('submit', event => {
      event.preventDefault();
      state.jobFilters.q = $('#jobSearch').value.trim();
      state.jobFilters.role = $('#jobRole').value;
      state.jobFilters.min_score = $('#jobScore').value;
      state.jobFilters.source = $('#jobSource').value;
      state.jobFilters.remote = $('#jobRemote').value;
      state.jobFilters.min_stipend = $('#jobStipend').value;
      renderJobs();
    });
    ['#jobRole', '#jobScore', '#jobSource', '#jobRemote', '#jobStipend'].forEach(selector => {
      $(selector).addEventListener('change', () => $('#jobFilters').requestSubmit());
    });
    $('#clearJobFilters').addEventListener('click', () => {
      state.jobFilters = { role: 'sde', min_score: '0.375', q: '', source: '', remote: '', min_stipend: '0' };
      renderJobs();
    });
    $('#syncJobs')?.addEventListener('click', event => syncLiveJobs(event.currentTarget));
    $('#discoverJobs')?.addEventListener('click', openDiscoverModal);
  }
  const list = $('#jobList');
  const html = result.results.map(item => jobRow(item.job, item.fit, item.covered, item.missing)).join('');
  if (!append) list.innerHTML = html || emptyHTML('search', 'No roles match these filters', 'Try widening the role, source, or fit threshold.',
    `<button class="button ghost" id="emptyWiden">${icon('refresh')} Show all roles</button>`);
  else list.insertAdjacentHTML('beforeend', html);
  $('#jobCount').textContent = append ? String(Number($('#jobCount').textContent) + result.count) : result.count;
  $('#jobTotal').textContent = fmtNumber(result.total);
  state.jobOffset = append ? state.jobOffset + result.count : result.count;
  $('#jobMoreWrap').hidden = state.jobOffset >= result.total;
  $('#jobMore')?.addEventListener('click', () => renderJobs(true), { once: true });
  $('#emptyWiden')?.addEventListener('click', () => {
    state.jobFilters.role = '';
    state.jobFilters.min_score = '0';
    state.jobFilters.min_stipend = '0';
    renderJobs();
  });
  $$('[data-job]').forEach(node => {
    node.onclick = () => openJob(node.dataset.job);
    node.onkeydown = event => {
      if (event.key !== 'Enter' && event.key !== ' ') return;
      event.preventDefault();
      openJob(node.dataset.job);
    };
  });
}

async function syncLiveJobs(button) {
  const restore = setBusy(button, 'Syncing…');
  try {
    const result = await api('/refresh', { method: 'POST' });
    toast(`Fetched ${fmtNumber(result.saved)} postings; ${fmtNumber(result.count)} saved jobs total.`, 'success');
    await refreshChrome();
    await renderJobs();
  } catch (error) {
    toast(error.message, 'error');
  } finally {
    restore();
  }
}

function openDiscoverModal() {
  openModal({
    title: 'Discover more jobs',
    subtitle: 'Only in-scope tech internships are saved: India onsite or remote worldwide.',
    size: 'narrow',
    body: `<div class="warning">${icon('clock')}<span>ATS and crawler checks can take several minutes. Start with public feeds plus ATS, and keep the company limit modest.</span></div>
      <form class="form-grid" style="margin-top:16px">
        <div class="field"><label for="discoverCity">City filter</label><input id="discoverCity" placeholder="Any city"></div>
        <div class="field"><label for="discoverRole">Search role</label><select id="discoverRole"><option value="intern">Tech internship</option><option value="sde">SDE</option><option value="backend">Backend</option><option value="ai">AI / ML</option></select></div>
        <div class="field"><label for="discoverLimit">Company limit</label><input id="discoverLimit" type="number" min="1" max="500" value="100"></div>
        <div class="field"><label>Sources</label><div style="display:flex;flex-direction:column;gap:7px;padding-top:5px"><label class="check"><input id="discoverApi" type="checkbox" checked> Public APIs</label><label class="check"><input id="discoverAts" type="checkbox" checked> ATS boards</label><label class="check"><input id="discoverAdzuna" type="checkbox" checked> Adzuna (if configured)</label><label class="check"><input id="discoverCrawl" type="checkbox"> Careers crawler</label></div></div>
      </form>`,
    footer: `<button class="button ghost" data-close>Cancel</button><button class="button" id="discoverRun">${icon('search')} Start discovery</button>`
  });
  $('#discoverRun')?.addEventListener('click', async event => {
    const restore = setBusy(event.currentTarget, 'Discovering…');
    try {
      const result = await api('/discover', {
        method: 'POST',
        body: JSON.stringify({
          city: $('#discoverCity').value.trim(),
          role: $('#discoverRole').value,
          limit: Number($('#discoverLimit').value),
          include_api: $('#discoverApi').checked,
          include_ats: $('#discoverAts').checked,
          include_adzuna: $('#discoverAdzuna').checked,
          include_crawl: $('#discoverCrawl').checked,
          save: true,
          internships_only: true
        })
      });
      const errors = (result.errors || []).length;
      toast(`Found ${fmtNumber(result.jobs)} jobs, saved ${fmtNumber(result.saved)}${errors ? `, ${errors} source errors` : ''}.`, errors ? 'error' : 'success');
      closeModal();
      await refreshChrome();
      await renderJobs();
    } catch (error) {
      toast(error.message, 'error');
    } finally {
      restore();
    }
  });
}

function roleOptions(selected) {
  return [
    ['sde', 'Tech / SDE internships'],
    ['ai', 'AI / ML'],
    ['backend', 'Backend'],
    ['ml', 'Machine learning'],
    ['', 'All roles']
  ].map(([value, label]) => `<option value="${value}" ${selected === value ? 'selected' : ''}>${label}</option>`).join('');
}

async function openJob(key) {
  openModal({
    title: 'Loading role…',
    body: loadingHTML('Reading the job packet…'),
    size: 'wide'
  });
  try {
    const detail = await api(`/jobs/detail?key=${encodeURIComponent(key)}`);
    const job = detail.job;
    const fit = normalFit(detail.score);
    const risk = job.risk || {};
    const percent = Math.round(Number(fit.score || 0) * 100);
    const rubric = (fit.rubric || []).map(item => `<div class="list-item">
      <div class="list-icon ${item.score >= 4 ? 'green' : item.score >= 3 ? 'amber' : 'red'}">${icon('target')}</div>
      <div class="list-main"><strong>${esc(item.label)} · ${Number(item.score).toFixed(1)}/5</strong><span>${esc(item.detail)} · ${Math.round(Number(item.weight || 0) * 100)}% weight · ${esc(item.confidence)}% confidence</span></div>
    </div>`).join('');
    const evidence = (fit.evidence || []).map(item => `<span class="chip ${item.status === 'missing' ? 'missing' : item.status === 'listed' ? 'ghost' : ''}" title="${attr((item.sources || []).join(', ') || item.status)}">${esc(item.skill)} · ${esc(item.status)}</span>`).join('');
    const signals = (risk.signals || []).map(item => `<div class="list-item"><div class="list-icon ${item.severity === 'high' ? 'red' : item.severity === 'medium' ? 'amber' : 'green'}">${icon('alert')}</div><div class="list-main"><strong>${esc(item.label)}</strong><span>${esc(item.detail)}</span></div><span class="badge ghost">+${item.points}</span></div>`).join('');
    openModal({
      title: job.title,
      subtitle: `${job.company} · ${job.location || 'Location not listed'} · ${job.source}`,
      size: 'wide',
      body: `
        <div class="row between" style="margin-bottom:14px">
          <div class="row">
            <span class="badge ${job.remote ? 'green' : 'ghost'}">${job.remote ? 'Remote' : 'Onsite'}</span>
            <span class="badge blue">${esc(salaryText(job))}</span>
            ${detail.stipend?.benchmark ? `<span class="badge ghost">Benchmark ₹${fmtNumber(detail.stipend.benchmark)}</span>` : ''}
            <span class="badge ${recommendationTone(fit.recommendation)}">${esc(fit.recommendation || 'Unscored')}</span>
            ${detail.application ? statusBadge(detail.application.status) : '<span class="badge ghost">No packet yet</span>'}
          </div>
          <div class="fit${fitClass(fit.score)}" style="width:190px"><div class="fit-top"><span>Fit · ${esc(fit.confidence)}% confidence</span><b>${Number(fit.overall || 0).toFixed(1)}/5</b></div><div class="bar"><i style="width:${percent}%"></i></div></div>
        </div>
        <div class="modal-section">
          <h3>Why this score</h3>
          <p class="hint" style="margin:0 0 10px">${esc(fit.summary || 'No fit summary available.')}</p>
          <div class="list">${rubric || '<p class="hint">No rubric data available.</p>'}</div>
        </div>
        <div class="modal-section">
          <h3>Requirement evidence</h3>
          <p class="hint" style="margin:0 0 8px">Demonstrated means a profile project or achievement supports the requirement. Listed means it appears in your skills only.</p>
          <div class="skill-chips">${evidence || '<span class="hint">No requirement evidence detected.</span>'}</div>
        </div>
        <div class="modal-section">
          <h3>Posting health</h3>
          <div class="row" style="margin-bottom:8px">${jobRiskBadge(risk)}<span class="badge ghost">${esc(risk.liveness || 'unknown')}</span><span class="hint">Posted ${risk.freshness?.posted_days == null ? 'unknown' : `${esc(risk.freshness.posted_days)}d ago`} · last observed ${risk.freshness?.seen_days == null ? 'unknown' : `${esc(risk.freshness.seen_days)}d ago`}</span></div>
          <p class="hint" style="margin:0 0 8px">${esc(risk.summary || 'No posting-health data available.')}</p>
          <div class="list">${signals || '<div class="list-item"><div class="list-icon green">' + icon('check') + '</div><div class="list-main"><strong>No risk signals detected</strong><span>Still verify the posting before applying.</span></div></div>'}</div>
          <p class="hint" style="margin:8px 0 0">First seen ${esc(fmtRelative(job.first_seen_at))} · reposts observed ${esc(job.repost_count || 0)}. Risk flags are signals, not proof.</p>
        </div>
        <div class="modal-section">
          <h3>Role description</h3>
          <div class="code" style="max-height:300px">${esc(job.description || 'No description saved.')}</div>
        </div>
        ${detail.outreach?.length ? `<div class="modal-section"><h3>Outreach</h3><div class="list">${detail.outreach.map(entry => `<div class="list-item"><div class="list-icon">${icon('mail')}</div><div class="list-main"><strong>${esc(entry.contact_email)}</strong><span>${esc(entry.status)} · ${esc(fmtRelative(entry.updated_at))}</span></div>${statusBadge(entry.status)}</div>`).join('')}</div></div>` : ''}`,
      footer: `
        ${safeUrl(job.url) ? `<a class="button ghost" href="${attr(safeUrl(job.url))}" target="_blank" rel="noopener noreferrer">${icon('external')} Open posting</a>` : ''}
        <button class="button ghost" data-interview>${icon('spark')} Interview brief</button>
        <button class="button" data-prepare>${icon('file')} Prepare application</button>`
    });
    $('[data-prepare]')?.addEventListener('click', () => prepareJob(key, job));
    $('[data-interview]')?.addEventListener('click', () => runInterview(key, job.title));
  } catch (error) {
    openModal({ title: 'Could not open role', body: `<div class="warning red">${icon('alert')} ${esc(error.message)}</div>` });
  }
}

async function prepareJob(key, job) {
  const modal = openModal({
    title: `Preparing ${job.title}`,
    subtitle: 'Tailoring the packet and validating the evidence trail.',
    body: `<div class="loading-panel" style="min-height:180px"><div class="spinner"></div><p>Building resume, cover letter and autofill mapping…</p></div>`
  });
  try {
    const result = await api('/prepare', { method: 'POST', body: JSON.stringify({ job_key: key }) });
    openModal({
      title: 'Application packet ready',
      subtitle: `${result.job.title} · ${result.job.company}`,
      size: 'wide',
      body: `
        <div class="modal-section"><h3>Pipeline</h3><div class="steps">${result.steps.map(step => `<div class="step"><span class="step-mark">${icon('check')}</span><span><b>${esc(step.step)}</b> — ${esc(step.detail)}</span></div>`).join('')}</div></div>
        <div class="modal-section"><h3>Tailored summary</h3><p style="color:#c9d5e8;font-size:12.5px;line-height:1.7;margin:0">${esc(result.summary)}</p></div>
        <div class="modal-section"><h3>Cover letter</h3><div class="code" style="max-height:240px">${esc(result.cover_letter)}</div></div>
        <div class="modal-section"><h3>Autofill mapping</h3><div class="table-wrap"><table><thead><tr><th>Field</th><th>Value</th><th>Status</th></tr></thead><tbody>${result.autofill.map(item => `<tr><td>${esc(item.label || item.name)}</td><td>${esc(item.value || 'Manual')}</td><td>${esc(item.status)}</td></tr>`).join('')}</tbody></table></div></div>
        <div class="modal-section"><h3>Grounding sources</h3><div class="list">${(result.rag_sources || []).map(item => `<div class="list-item"><div class="list-icon green">${icon('file')}</div><div class="list-main"><strong>${esc(item.source)}</strong><span>${esc(item.chunk.slice(0, 180))}…</span></div><span class="badge ghost">${item.score}</span></div>`).join('') || '<p class="hint">No resume chunks matched; upload a resume in Profile for stronger grounding.</p>'}</div></div>`,
      footer: `<button class="button ghost" data-download-resume>${icon('download')} .tex</button><button class="button ghost" data-download-cover>${icon('download')} Cover .md</button><button class="button ghost" data-download-autofill>${icon('download')} Autofill .json</button><button class="button" data-close>Done</button>`
    });
    $('[data-download-resume]')?.addEventListener('click', async () => {
      try {
        const packet = await api(`/packet?key=${encodeURIComponent(key)}`);
        downloadText(`${key.replace(/[^a-z0-9_.-]/gi, '_')}.tex`, packet.resume_tex, 'text/plain');
      } catch (error) { toast(error.message, 'error'); }
    });
    $('[data-download-cover]')?.addEventListener('click', async () => {
      try {
        const packet = await api(`/packet?key=${encodeURIComponent(key)}`);
        downloadText(`${key.replace(/[^a-z0-9_.-]/gi, '_')}-cover.md`, packet.cover_letter, 'text/markdown');
      } catch (error) { toast(error.message, 'error'); }
    });
    $('[data-download-autofill]')?.addEventListener('click', async () => {
      try {
        const packet = await api(`/packet?key=${encodeURIComponent(key)}`);
        downloadText(`${key.replace(/[^a-z0-9_.-]/gi, '_')}-autofill.json`, packet.autofill_json, 'application/json');
      } catch (error) { toast(error.message, 'error'); }
    });
    toast('Application packet saved.', 'success');
  } catch (error) {
    openModal({ title: 'Preparation failed', body: `<div class="warning red">${icon('alert')} ${esc(error.message)}</div>` });
  }
}

async function renderApplications() {
  applicationCache = [];
  const applications = await api('/applications');
  if (state.route !== 'applications') return;
  const columns = [
    ['ready', 'Ready', 'Prepared, not submitted'],
    ['applied', 'Applied', 'Waiting for signal'],
    ['interview', 'Interview', 'Active conversation'],
    ['offer', 'Offer', 'Decision time'],
    ['rejected', 'Closed', 'Rejected or archived']
  ];
  const counts = Object.fromEntries(columns.map(([key]) => [key, applications.filter(item => key === 'rejected' ? ['rejected', 'archived'].includes(item.status) : item.status === key).length]));
  $('#view').innerHTML = `
    <div class="stack">
      <section class="card card-pad">
        <div class="row between">
          <div><div class="section-head" style="margin:0"><div><h2>Application pipeline</h2><p>Move each packet through the real-world state. Nothing is auto-submitted.</p></div></div></div>
          <div class="row"><span class="badge blue">${fmtNumber(applications.length)} total</span><span class="badge green">${fmtNumber(counts.applied + counts.interview + counts.offer)} active</span></div>
        </div>
        <div class="pipeline" style="margin-top:16px">${columns.map(([key, label], index) => `<span style="width:${applications.length ? Math.max(2, counts[key] / applications.length * 100) : 0}%;background:${['#7c92ff', '#4fd1c5', '#c4a7ff', '#5ee0a0', '#ff7d93'][index]}"></span>`).join('')}</div>
        <div class="legend">${columns.map(([key, label], index) => `<span><i style="background:${['#7c92ff', '#4fd1c5', '#c4a7ff', '#5ee0a0', '#ff7d93'][index]}"></i>${label} ${counts[key]}</span>`).join('')}</div>
      </section>
      <div class="kanban">
        ${columns.map(([key, label, note]) => `<div class="kanban-col">
          <div class="kanban-head"><strong>${label}</strong><span class="badge ghost">${counts[key]}</span></div>
          ${applications.filter(item => key === 'rejected' ? ['rejected', 'archived'].includes(item.status) : item.status === key).map(item => applicationCard(item)).join('') || `<div class="kanban-empty">${esc(note)}</div>`}
        </div>`).join('')}
      </div>
    </div>`;
  $$('[data-application]').forEach(node => node.addEventListener('click', event => {
    if (event.target.closest('select')) return;
    openApplication(Number(node.dataset.application));
  }));
  $$('[data-application-status]').forEach(select => select.addEventListener('change', async event => {
    event.stopPropagation();
    const button = event.target;
    try {
      await api('/applications', { method: 'PATCH', body: JSON.stringify({ job_key: button.dataset.applicationStatus, status: button.value }) });
      toast(`Marked ${STATUS_LABELS[button.value] || button.value}.`, 'success');
      renderApplications();
    } catch (error) {
      toast(error.message, 'error');
    }
  }));
}

function applicationCard(item) {
  const job = item.job;
  return `<div class="kanban-card" data-application="${applicationsIndex(item)}" data-key="${attr(item.job_key)}">
    <strong>${esc(job?.title || item.job_key)}</strong>
    <span>${esc(job?.company || 'Unknown company')} · ${esc(fmtRelative(item.created_at))}</span>
    <div class="row"><span class="badge ghost">${item.autofill?.length || 0} fields</span>
      <select data-application-status="${attr(item.job_key)}" aria-label="Application status">
        ${['ready', 'applied', 'interview', 'offer', 'rejected', 'archived'].map(status => `<option value="${status}" ${item.status === status ? 'selected' : ''}>${STATUS_LABELS[status]}</option>`).join('')}
      </select>
    </div>
  </div>`;
}

let applicationCache = [];
function applicationsIndex(item) {
  applicationCache.push(item);
  return applicationCache.length - 1;
}

function openApplication(index) {
  const item = applicationCache[index];
  if (!item) return;
  const job = item.job;
  openModal({
    title: job?.title || item.job_key,
    subtitle: `${job?.company || 'Unknown company'} · prepared ${fmtDate(item.created_at)}`,
    size: 'wide',
    body: `
      <div class="row between" style="margin-bottom:16px">${statusBadge(item.status)}<span class="badge ghost">${esc(item.job_key)}</span></div>
      <div class="modal-section"><h3>Cover letter</h3><div class="code" style="max-height:280px">${esc(item.cover_letter || 'No cover letter saved.')}</div></div>
      <div class="modal-section"><h3>Autofill mapping</h3><div class="table-wrap"><table><thead><tr><th>Field</th><th>Value</th><th>Status</th></tr></thead><tbody>${(item.autofill || []).map(field => `<tr><td>${esc(field.label || field.name)}</td><td>${esc(field.value || 'Manual')}</td><td>${esc(field.status)}</td></tr>`).join('')}</tbody></table></div></div>`,
    footer: `<button class="button ghost" data-download-tex>${icon('download')} Resume .tex</button><button class="button ghost" data-download-cover>${icon('download')} Cover .md</button><button class="button" data-close>Close</button>`
  });
  $('[data-download-tex]')?.addEventListener('click', () => downloadText(`${item.job_key.replace(/[^a-z0-9_.-]/gi, '_')}.tex`, item.tailored_tex || '', 'text/plain'));
  $('[data-download-cover]')?.addEventListener('click', () => downloadText(`${item.job_key.replace(/[^a-z0-9_.-]/gi, '_')}-cover.md`, item.cover_letter || '', 'text/markdown'));
}

async function renderOutreach() {
  const result = await api(`/outreach?limit=100${state.outreachStatus ? `&status=${encodeURIComponent(state.outreachStatus)}` : ''}`);
  if (state.route !== 'outreach') return;
  const tabs = [['', 'All'], ['draft', 'Drafts'], ['sent', 'Sent'], ['failed', 'Failed'], ['skipped', 'Skipped']];
  $('#view').innerHTML = `
    <div class="stack">
      <section class="card card-pad">
        <div class="row between">
          <div><div class="section-head" style="margin:0"><div><h2>Outreach control room</h2><p>Public contacts, grounded drafts, explicit human approval. Dry-run is the default.</p></div></div></div>
          <div class="row"><button class="button ghost" id="prospectButton">${icon('plus')} Create prospects</button><button class="button" id="draftButton">${icon('mail')} Generate drafts</button></div>
        </div>
        <div class="stat-grid" style="margin-top:18px;grid-template-columns:repeat(5,minmax(0,1fr))">
          ${miniStat('Drafts', result.drafts, 'amber')}
          ${miniStat('Sent', result.sent, 'green')}
          ${miniStat('Failed', result.failed, 'red')}
          ${miniStat('Skipped', result.skipped, '')}
          ${miniStat('SMTP', result.smtp.configured ? 'Ready' : 'Off', result.smtp.configured ? 'green' : 'red')}
        </div>
      </section>
      <section class="card">
        <div class="card-head"><div><h2>Messages</h2><p>${esc(result.smtp.configured ? `SMTP · ${result.smtp.sender}` : 'Configure SMTP in .env before a real send.')}</p></div><div class="filter-tabs">${tabs.map(([value, label]) => `<button data-status="${value}" class="${state.outreachStatus === value ? 'active' : ''}">${label}</button>`).join('')}</div></div>
        <div class="card-body">
          ${result.entries.length ? `<div class="table-wrap"><table><thead><tr><th>Company & role</th><th>Contact</th><th>Risk</th><th>Status</th><th>Updated</th><th></th></tr></thead><tbody>${result.entries.map(entry => `<tr class="clickable" data-outreach="${entry.id}">
            <td><div class="cell-main">${esc(entry.company)}</div><div class="cell-sub">${esc(entry.job_title)}</div></td>
            <td><div class="cell-main">${esc(entry.contact_email)}</div><div class="cell-sub">${esc(entry.contact_name || 'Hiring Team')}</div></td>
            <td>${riskBadge(entry.contact_risk)}</td>
            <td>${statusBadge(entry.status)}</td>
            <td><div class="cell-main">${esc(fmtRelative(entry.updated_at))}</div><div class="cell-sub">${entry.sent_at ? `sent ${esc(fmtDate(entry.sent_at))}` : 'not sent'}</div></td>
            <td><div class="table-actions"><button class="button ghost small" data-preview="${entry.id}">${icon('chevron')}</button></div></td>
          </tr>`).join('')}</tbody></table></div>` : emptyHTML('mail', 'No messages in this view', 'Generate drafts from saved jobs or the seeded target list.')}
        </div>
      </section>
    </div>`;
  $$('.filter-tabs button').forEach(button => button.addEventListener('click', () => {
    state.outreachStatus = button.dataset.status;
    renderOutreach();
  }));
  $('#draftButton')?.addEventListener('click', openDraftModal);
  $('#prospectButton')?.addEventListener('click', openProspectModal);
  $$('[data-outreach]').forEach(node => node.addEventListener('click', () => openOutreachDetail(Number(node.dataset.outreach))));
}

function miniStat(label, value, tone) {
  return `<div class="stat" style="padding:13px"><div class="stat-label">${esc(label)}</div><div class="stat-value" style="font-size:22px;color:var(--${tone || 'text'})">${typeof value === 'number' ? fmtNumber(value) : esc(value)}</div></div>`;
}

async function openOutreachDetail(id) {
  try {
    const result = await api(`/outreach?limit=200`);
    const entry = result.entries.find(item => item.id === id);
    if (!entry) throw new Error('Outreach entry not found');
    openModal({
      title: entry.subject,
      subtitle: `${entry.company} · ${entry.job_title}`,
      size: 'wide',
      body: `
        <dl class="kv">
          <dt>To</dt><dd>${esc(entry.contact_name || 'Hiring Team')} &lt;${esc(entry.contact_email)}&gt;</dd>
          <dt>Status</dt><dd>${statusBadge(entry.status)} ${entry.sent_at ? `<span class="hint">sent ${esc(fmtDate(entry.sent_at))}</span>` : ''}</dd>
          <dt>Contact source</dt><dd>${esc(entry.contact_source || 'Seeded or public contact')}</dd>
          <dt>Risk</dt><dd>${riskBadge(entry.contact_risk)} ${esc(entry.contact_risk?.reasons?.join(' ') || '')}</dd>
        </dl>
        ${entry.contact_risk?.level !== 'low' ? `<div class="warning red" style="margin-top:14px">${icon('alert')}<span>${esc(entry.contact_risk?.reasons?.join(' ') || 'Verify this recipient before sending.')}</span></div>` : ''}
        <div class="modal-section"><h3>Email body</h3><div class="code" style="max-height:380px">${esc(entry.body || '')}</div></div>
        ${entry.error ? `<div class="modal-section"><div class="warning red">${icon('alert')} ${esc(entry.error)}</div></div>` : ''}`,
      footer: `${safeUrl(entry.job_url) ? `<a class="button ghost" href="${attr(safeUrl(entry.job_url))}" target="_blank" rel="noopener noreferrer">${icon('external')} Role</a>` : ''}${entry.status !== 'sent' ? `<button class="button ghost" data-dry>${icon('play')} Dry run</button><button class="button danger" data-send>${icon('send')} Send real email</button>` : ''}<button class="button" data-close>Close</button>`
    });
    $('[data-dry]')?.addEventListener('click', event => sendOutreach([entry.id], false, event.currentTarget));
    $('[data-send]')?.addEventListener('click', () => confirmRealSend(entry, [entry.id]));
  } catch (error) {
    toast(error.message, 'error');
  }
}

async function sendOutreach(ids, send, button) {
  const restore = setBusy(button, send ? 'Sending…' : 'Checking…');
  try {
    const result = await api('/outreach/send', {
      method: 'POST',
      body: JSON.stringify({ ids, send, min_stipend: 25000 })
    });
    const rows = result.results || [];
    const sent = rows.filter(item => item.status === 'sent').length;
    const dry = rows.filter(item => item.status === 'dry-run').length;
    toast(send ? `Sent ${sent} email${sent === 1 ? '' : 's'}.` : `Dry run complete for ${dry} message${dry === 1 ? '' : 's'}.`, 'success');
    closeModal();
    if (state.route === 'outreach') await renderOutreach();
    await refreshChrome();
  } catch (error) {
    toast(error.message, 'error');
  } finally {
    restore();
  }
}

function confirmRealSend(entry, ids) {
  openModal({
    title: 'Send this email for real?',
    subtitle: `${entry.company} · ${entry.contact_email}`,
    size: 'narrow',
    body: `<div class="warning red">${icon('alert')}<span>This uses the configured SMTP account and cannot be undone. The app never submits an application for you; this only sends the prepared email.</span></div>
      <label class="check" style="margin-top:16px"><input type="checkbox" id="realSendCheck"> I reviewed the recipient, risk note and email body.</label>`,
    footer: `<button class="button ghost" data-close>Cancel</button><button class="button danger" id="confirmSend" disabled>${icon('send')} Send email</button>`
  });
  const check = $('#realSendCheck');
  const button = $('#confirmSend');
  check?.addEventListener('change', () => { button.disabled = !check.checked; });
  button?.addEventListener('click', () => sendOutreach(ids, true, button));
}

function openDraftModal() {
  openModal({
    title: 'Generate outreach drafts',
    subtitle: 'Drafts only. No email is sent from this action.',
    size: 'narrow',
    body: `<form id="draftForm" class="form-grid">
      <div class="field"><label for="draftRole">Role family</label><select id="draftRole"><option value="sde">Tech / SDE</option><option value="java">Java</option><option value="backend">Backend</option><option value="ai">AI / ML</option></select></div>
      <div class="field"><label for="draftLimit">Drafts</label><input id="draftLimit" type="number" min="1" max="50" value="10"></div>
      <div class="field"><label for="draftStipend">Stipend floor</label><select id="draftStipend"><option value="25000">₹25k / month</option><option value="30000">₹30k / month</option><option value="40000">₹40k / month</option></select></div>
      <div class="field"><label for="draftLocation">Location</label><input id="draftLocation" value="India"></div>
      <label class="check span-2"><input id="draftFromJobs" type="checkbox"> Use jobs already saved in the database instead of the seeded target list</label>
      <p class="hint span-2">The default path uses the curated target list and verified public contacts. A company that has already been emailed is skipped.</p>
    </form>`,
    footer: `<button class="button ghost" data-close>Cancel</button><button class="button" id="draftRun">${icon('mail')} Generate drafts</button>`
  });
  $('#draftRun')?.addEventListener('click', async event => {
    const restore = setBusy(event.currentTarget, 'Drafting…');
    try {
      const result = await api('/outreach/draft', {
        method: 'POST',
        body: JSON.stringify({
          role: $('#draftRole').value,
          location: $('#draftLocation').value,
          min_score: 0,
          min_stipend: Number($('#draftStipend').value),
          limit: Number($('#draftLimit').value),
          from_jobs: $('#draftFromJobs').checked
        })
      });
      openModal({
        title: 'Draft run complete',
        body: `<div class="row"><span class="badge green">${result.count} drafted</span><span class="badge amber">${(result.skipped || []).length} skipped</span></div>
          ${(result.skipped || []).length ? `<div class="modal-section"><h3>Skipped</h3><div class="list">${result.skipped.slice(0, 12).map(item => `<div class="list-item"><div class="list-icon amber">${icon('alert')}</div><div class="list-main"><strong>${esc(item.company)}</strong><span>${esc(item.reason)}</span></div></div>`).join('')}</div></div>` : ''}`,
        footer: `<button class="button" data-close>View outreach</button>`
      });
      $('[data-close]')?.addEventListener('click', () => navigate('outreach'));
      await refreshChrome();
    } catch (error) {
      toast(error.message, 'error');
    } finally {
      restore();
    }
  });
}

function openProspectModal() {
  openModal({
    title: 'Create speculative prospects',
    subtitle: 'Only high-stipend companies with a verified HR contact become targets.',
    size: 'narrow',
    body: `<form id="prospectForm" class="form-grid">
      <div class="field"><label for="prospectCity">City filter</label><input id="prospectCity" placeholder="Any city"></div>
      <div class="field"><label for="prospectLimit">Companies to scan</label><input id="prospectLimit" type="number" min="1" max="1000" value="200"></div>
      <div class="field"><label for="prospectStipend">Stipend floor</label><select id="prospectStipend"><option value="25000">₹25k / month</option><option value="30000">₹30k / month</option><option value="40000">₹40k / month</option></select></div>
      <div class="field"><label for="prospectTitle">Target title</label><input id="prospectTitle" value="Software Engineer Intern"></div>
      <label class="check span-2"><input id="prospectGeneral" type="checkbox"> Allow general inboxes, not just HR contacts</label>
    </form>`,
    footer: `<button class="button ghost" data-close>Cancel</button><button class="button" id="prospectRun">${icon('plus')} Create prospects</button>`
  });
  $('#prospectRun')?.addEventListener('click', async event => {
    const restore = setBusy(event.currentTarget, 'Scanning…');
    try {
      const result = await api('/outreach/prospect', {
        method: 'POST',
        body: JSON.stringify({
          city: $('#prospectCity').value.trim(),
          limit: Number($('#prospectLimit').value),
          min_stipend: Number($('#prospectStipend').value),
          title: $('#prospectTitle').value.trim() || 'Software Engineer Intern',
          include_general: $('#prospectGeneral').checked
        })
      });
      openModal({
        title: 'Prospect scan complete',
        body: `<div class="row"><span class="badge green">${result.prospects} prospects</span><span class="badge blue">${result.saved} saved</span></div>
          <div class="modal-section"><h3>Companies</h3>${result.companies.length ? `<div class="list">${result.companies.slice(0, 15).map(name => `<div class="list-item"><div class="list-icon">${icon('building')}</div><div class="list-main"><strong>${esc(name)}</strong></div></div>`).join('')}</div>` : '<p class="hint">No companies met the contact and benchmark rules.</p>'}</div>`,
        footer: `<button class="button" data-close>Done</button>`
      });
      await refreshChrome();
    } catch (error) {
      toast(error.message, 'error');
    } finally {
      restore();
    }
  });
}

async function renderCompanies() {
  const tab = state.companyTab;
  if (tab === 'contacts') {
    const params = new URLSearchParams({ limit: '500', search: state.contactFilters.search, risk: state.contactFilters.risk });
    const result = await api(`/contacts?${params}`);
    if (state.route !== 'companies') return;
    $('#view').innerHTML = `
      <div class="stack">
        <section class="card card-pad">
          <div class="row between">
            <div class="section-head" style="margin:0"><div><h2>Contact intelligence</h2><p>Public inboxes with risk checks for domain mismatch and non-recruiting roles.</p></div></div>
            <button class="button" id="discoverContacts">${icon('search')} Discover contacts</button>
          </div>
          <div class="row" style="margin-top:16px">
            <div class="filter-tabs">
              <button data-tab="companies">Companies</button>
              <button data-tab="contacts" class="active">Contacts</button>
            </div>
            <div class="search" style="max-width:360px">${icon('search')}<input id="contactSearch" type="search" placeholder="Search company or email" value="${attr(state.contactFilters.search)}"></div>
            <select id="contactRisk" style="max-width:170px"><option value="">All risk levels</option><option value="high" ${state.contactFilters.risk === 'high' ? 'selected' : ''}>High risk</option><option value="medium" ${state.contactFilters.risk === 'medium' ? 'selected' : ''}>Verify</option><option value="low" ${state.contactFilters.risk === 'low' ? 'selected' : ''}>Verified</option></select>
            <span class="hint">${result.count} shown · ${fmtNumber(result.risk_counts?.high || 0)} high risk total</span>
          </div>
        </section>
        <section class="card"><div class="card-body">
          ${result.contacts.length ? `<div class="table-wrap"><table><thead><tr><th>Company</th><th>Inbox</th><th>Type</th><th>Risk</th><th>Source</th></tr></thead><tbody>${result.contacts.map(contact => `<tr>
            <td><div class="cell-main">${esc(contact.company)}</div><div class="cell-sub">${esc(contact.city || 'Location not set')}</div></td>
            <td><div class="cell-main">${esc(contact.email)}</div><div class="cell-sub">${esc(contact.notes || '')}</div></td>
            <td><span class="badge ${contact.type === 'hr' ? 'green' : 'ghost'}">${esc(contact.type || 'general')}</span></td>
            <td>${riskBadge(contact.risk)}<div class="cell-sub">${esc(contact.risk?.reasons?.join(' ') || '')}</div></td>
            <td>${safeUrl(contact.source) ? `<a class="link-button" href="${attr(safeUrl(contact.source))}" target="_blank" rel="noopener noreferrer">Open source</a>` : '<span class="hint">—</span>'}</td>
          </tr>`).join('')}</tbody></table></div>` : emptyHTML('users', 'No contacts match', 'Adjust the risk filter or run contact discovery.')}
        </div></section>
      </div>`;
  } else {
    const params = new URLSearchParams({
      limit: '100', q: state.companyFilters.q, city: state.companyFilters.city,
      source: state.companyFilters.source
    });
    const result = await api(`/companies?${params}`);
    if (state.route !== 'companies') return;
    $('#view').innerHTML = `
      <div class="stack">
        <section class="card card-pad">
          <div class="row between"><div class="section-head" style="margin:0"><div><h2>Company registry</h2><p>Seeded, discovered and enriched targets with their ATS routes.</p></div></div><span class="badge blue">${fmtNumber(state.dashboard?.stats?.companies || result.count)} total</span></div>
          <div class="row" style="margin-top:16px">
            <div class="filter-tabs"><button data-tab="companies" class="active">Companies</button><button data-tab="contacts">Contacts</button></div>
            <div class="search" style="max-width:340px">${icon('search')}<input id="companySearch" type="search" placeholder="Search company, website, notes" value="${attr(state.companyFilters.q)}"></div>
            <input id="companyCity" placeholder="City" value="${attr(state.companyFilters.city)}" style="max-width:150px">
            <input id="companySource" placeholder="Source" value="${attr(state.companyFilters.source)}" style="max-width:140px">
            <button class="button ghost" id="companyFilterRun">${icon('search')} Filter</button>
          </div>
        </section>
        <section class="card"><div class="card-body">
          ${result.companies.length ? `<div class="table-wrap"><table><thead><tr><th>Company</th><th>City</th><th>ATS</th><th>Source</th><th>Links</th></tr></thead><tbody>${result.companies.map(company => `<tr class="clickable" data-company="${attr(company.key)}">
            <td><div class="cell-main">${esc(company.name)}</div><div class="cell-sub">${esc(company.notes || company.tags?.join(', ') || '')}</div></td>
            <td>${esc(company.city || '—')}<div class="cell-sub">${esc(company.state || company.country || '')}</div></td>
            <td><span class="badge ${company.ats ? 'violet' : 'ghost'}">${esc(company.ats || 'custom')}</span></td>
            <td><span class="badge ghost">${esc(company.source || 'seed')}</span></td>
            <td><div class="table-actions">${safeUrl(company.website) ? `<a class="button ghost small" href="${attr(safeUrl(company.website))}" target="_blank" rel="noopener noreferrer">Site</a>` : ''}${safeUrl(company.careers_url) ? `<a class="button ghost small" href="${attr(safeUrl(company.careers_url))}" target="_blank" rel="noopener noreferrer">Careers</a>` : ''}</div></td>
          </tr>`).join('')}</tbody></table></div>` : emptyHTML('building', 'No companies match', 'Clear filters or import the registry.')}
        </div></section>
      </div>`;
    $$('[data-company]').forEach(row => row.addEventListener('click', event => {
      if (event.target.closest('a')) return;
      const company = result.companies.find(item => item.key === row.dataset.company);
      if (company) openCompany(company);
    }));
  }
  $$('[data-tab]').forEach(button => button.addEventListener('click', () => {
    state.companyTab = button.dataset.tab;
    renderCompanies();
  }));
  if (tab === 'contacts') {
    $('#contactSearch')?.addEventListener('keydown', event => {
      if (event.key !== 'Enter') return;
      state.contactFilters.search = event.target.value.trim();
      renderCompanies();
    });
    $('#contactRisk')?.addEventListener('change', event => {
      state.contactFilters.risk = event.target.value;
      renderCompanies();
    });
    $('#discoverContacts')?.addEventListener('click', openContactDiscovery);
  } else {
    const runFilter = () => {
      state.companyFilters.q = $('#companySearch').value.trim();
      state.companyFilters.city = $('#companyCity').value.trim();
      state.companyFilters.source = $('#companySource').value.trim();
      renderCompanies();
    };
    $('#companyFilterRun')?.addEventListener('click', runFilter);
    $('#companySearch')?.addEventListener('keydown', event => { if (event.key === 'Enter') runFilter(); });
  }
}

function openCompany(company) {
  openModal({
    title: company.name,
    subtitle: `${company.city || 'Location not set'} · ${company.source || 'seed'}`,
    body: `<dl class="kv">
      <dt>Website</dt><dd>${safeUrl(company.website) ? `<a class="link-button" href="${attr(safeUrl(company.website))}" target="_blank" rel="noopener noreferrer">${esc(company.website)}</a>` : '—'}</dd>
      <dt>Careers</dt><dd>${safeUrl(company.careers_url) ? `<a class="link-button" href="${attr(safeUrl(company.careers_url))}" target="_blank" rel="noopener noreferrer">${esc(company.careers_url)}</a>` : '—'}</dd>
      <dt>ATS</dt><dd>${esc(company.ats || 'custom')}</dd>
      <dt>Tags</dt><dd>${esc((company.tags || []).join(', ') || '—')}</dd>
      <dt>Notes</dt><dd>${esc(company.notes || '—')}</dd>
    </dl>`,
    footer: `${safeUrl(company.careers_url) ? `<a class="button" href="${attr(safeUrl(company.careers_url))}" target="_blank" rel="noopener noreferrer">${icon('external')} Open careers</a>` : ''}<button class="button ghost" data-close>Close</button>`
  });
}

function openContactDiscovery() {
  openModal({
    title: 'Discover public contacts',
    subtitle: 'Same-host public pages only. Verify the inbox before any send.',
    size: 'narrow',
    body: `<div class="warning">${icon('clock')}<span>This crawls public company pages and can take several minutes. Start with a small limit.</span></div>
      <form class="form-grid" style="margin-top:16px">
        <div class="field"><label for="contactCity">City filter</label><input id="contactCity" placeholder="e.g. Bengaluru"></div>
        <div class="field"><label for="contactLimit">Company limit</label><input id="contactLimit" type="number" min="1" max="25" value="10"></div>
        <div class="field"><label for="contactStipend">Stipend floor</label><select id="contactStipend"><option value="25000">₹25k / month</option><option value="30000">₹30k / month</option></select></div>
        <div class="field"><label for="contactScore">Contact quality</label><select id="contactScore"><option value="2">General or better</option><option value="3">HR/founder only</option></select></div>
      </form>`,
    footer: `<button class="button ghost" data-close>Cancel</button><button class="button" id="contactRun">${icon('search')} Start discovery</button>`
  });
  $('#contactRun')?.addEventListener('click', async event => {
    const restore = setBusy(event.currentTarget, 'Crawling…');
    try {
      const result = await api('/contacts/discover', {
        method: 'POST',
        body: JSON.stringify({
          city: $('#contactCity').value.trim(),
          limit: Number($('#contactLimit').value),
          min_stipend: Number($('#contactStipend').value),
          min_contact_score: Number($('#contactScore').value),
          save: true
        })
      });
      toast(`Found ${result.found} contacts, added ${result.added}.`, 'success');
      closeModal();
      state.companyTab = 'contacts';
      await renderCompanies();
    } catch (error) {
      toast(error.message, 'error');
    } finally {
      restore();
    }
  });
}

async function renderAIStudio() {
  const [status, jobOptions] = await Promise.all([
    api('/ai/status'),
    bestJobs(40, 0)
  ]);
  if (state.route !== 'ai') return;
  const jobs = jobOptions.results;
  $('#view').innerHTML = `
    <div class="stack">
      <section class="hero">
        <div><span class="eyebrow">Grounded career copilot</span><h2>Turn your evidence into interview readiness.</h2><p>Ask your resume, find gaps, and generate a role-specific interview brief. Every generated claim stays tied to your saved profile and the job description.</p></div>
        <div class="hero-actions"><span class="badge ${status.enabled ? 'violet' : 'blue'}">${status.enabled ? 'Groq enabled' : 'Grounded offline mode'}</span></div>
      </section>
      <div class="grid cols-2">
        <section class="card">
          <div class="card-head"><div><h2>Ask your resume</h2><p>Retrieval-first answers with cited chunks.</p></div>${icon('search')}</div>
          <div class="card-body">
            <form id="askForm"><div class="field"><label for="askQuestion">Question</label><textarea id="askQuestion" placeholder="Which project best demonstrates Redis and reliability engineering?"></textarea></div><button class="button" type="submit" style="margin-top:12px">${icon('spark')} Ask documents</button></form>
            <div id="askResult" style="margin-top:16px"></div>
          </div>
        </section>
        <section class="card">
          <div class="card-head"><div><h2>Interview brief</h2><p>Likely questions, STAR stories, gap plan and a 7-day sprint.</p></div>${icon('target')}</div>
          <div class="card-body">
            <form id="interviewForm"><div class="field"><label for="interviewJob">Pick a saved role</label><select id="interviewJob"><option value="">Or paste a description below</option>${jobs.map(item => `<option value="${attr(item.job.key)}">${esc(item.job.title)} · ${esc(item.job.company)}</option>`).join('')}</select></div><div class="field" style="margin-top:12px"><label for="interviewDescription">Job description</label><textarea id="interviewDescription" placeholder="Optional: paste a full description to prepare from anything."></textarea></div><button class="button" type="submit" style="margin-top:12px">${icon('spark')} Generate interview brief</button></form>
          </div>
        </section>
      </div>
      <section id="interviewResult"></section>
    </div>`;
  $('#askForm')?.addEventListener('submit', async event => {
    event.preventDefault();
    const question = $('#askQuestion').value.trim();
    if (question.length < 3) { toast('Ask a slightly longer question.', 'error'); return; }
    const restore = setBusy(event.submitter, 'Retrieving…');
    try {
      const result = await api('/ask', { method: 'POST', body: JSON.stringify({ question }) });
      $('#askResult').innerHTML = `<div class="ai-answer"><div class="answer-text">${esc(result.answer)}</div>${(result.sources || []).slice(0, 4).map(source => `<span class="source">${esc(source.source)} · score ${source.score} · ${esc(source.chunk.slice(0, 150))}…</span>`).join('')}</div>`;
    } catch (error) {
      toast(error.message, 'error');
    } finally {
      restore();
    }
  });
  $('#interviewForm')?.addEventListener('submit', async event => {
    event.preventDefault();
    const jobKey = $('#interviewJob').value;
    const description = $('#interviewDescription').value.trim();
    if (!jobKey && !description) { toast('Choose a role or paste a description.', 'error'); return; }
    await runInterview(jobKey, '', description, event.submitter);
  });
}

async function runInterview(jobKey, title, description = '', button) {
  const restore = button ? setBusy(button, 'Thinking…') : () => {};
  const modal = title ? openModal({
    title: `Interview brief · ${title}`,
    subtitle: 'Grounding questions and stories in your profile.',
    body: loadingHTML('Building the brief…'),
    size: 'wide'
  }) : null;
  try {
    const payload = description ? { description } : { job_key: jobKey };
    const result = await api('/ai/interview', { method: 'POST', body: JSON.stringify(payload) });
    const html = interviewHTML(result);
    if (modal) {
      openModal({ title: result.headline, subtitle: result.job ? `${result.job.company} · ${result.job.title}` : '', body: html, size: 'wide', footer: `<button class="button" data-close>Done</button>` });
    } else {
      const target = $('#interviewResult');
      if (target) {
        target.innerHTML = `<section class="card card-pad" style="margin-top:16px">${html}</section>`;
        target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    }
  } catch (error) {
    if (modal) closeModal();
    toast(error.message, 'error');
  } finally {
    restore();
  }
}

function interviewHTML(result) {
  return `<div class="row between" style="margin-bottom:14px"><div class="row">${modeBadge(result.mode)}<span class="badge blue">${esc(result.job?.title || 'Target role')}</span></div><span class="hint">${esc(result.job?.company || '')}</span></div>
    <p style="color:#cdd9eb;font-size:12.5px;line-height:1.7;margin:0 0 14px">${esc(result.fit_summary)}</p>
    <div class="modal-section"><h3>Role focus</h3><div class="skill-chips">${(result.role_focus || []).map(item => `<span class="chip">${esc(item)}</span>`).join('')}</div></div>
    <div class="modal-section"><h3>Company note</h3><p class="hint" style="font-size:11.5px;line-height:1.65;color:#b9c7dc">${esc(result.company_note || '')}</p></div>
    <div class="modal-section"><h3>Likely questions</h3><ul class="question-list">${(result.likely_questions || []).map((question, index) => `<li><b>${index + 1}</b>${esc(question)}</li>`).join('')}</ul></div>
    <div class="modal-section"><h3>STAR evidence</h3><div class="story-grid">${(result.star_stories || []).map(story => `<div class="story"><strong>${esc(story.title)}</strong><p>${esc(story.story)}</p><span class="badge ghost">${esc(story.use_for)}</span></div>`).join('')}</div></div>
    <div class="modal-section"><h3>Close the gaps</h3><ul class="question-list">${(result.gap_plan || []).map(item => `<li>${esc(item)}</li>`).join('')}</ul></div>
    <div class="modal-section"><h3>Questions to ask</h3><ul class="question-list">${(result.questions_to_ask || []).map(item => `<li>${esc(item)}</li>`).join('')}</ul></div>
    <div class="modal-section"><h3>Seven-day plan</h3><div class="steps">${(result.seven_day_plan || []).map(item => `<div class="step"><span class="step-mark">${icon('check')}</span><span>${esc(item)}</span></div>`).join('')}</div></div>`;
}

async function renderProfile() {
  const [profile, dashboard] = await Promise.all([api('/profile'), api('/dashboard')]);
  if (state.route !== 'profile') return;
  state.dashboard = dashboard;
  state.ai = dashboard.ai;
  syncChrome();
  const links = profile.links || {};
  $('#view').innerHTML = `
    <div class="profile-grid">
      <section class="card">
        <div class="card-head"><div><h2>Resume & profile</h2><p>One saved profile grounds matching, tailoring and interview prep.</p></div><span class="badge ${profile.name ? 'green' : 'amber'}">${profile.name ? 'Profile loaded' : 'Needs profile'}</span></div>
        <div class="card-body">
          <label class="dropzone" for="resumeFile">${icon('upload')}<strong>Upload a resume</strong><span>PDF, DOCX, TXT, TEX, PNG or JPG · max 5 MB</span><input id="resumeFile" type="file" accept=".pdf,.docx,.txt,.tex,.png,.jpg,.jpeg"></label>
          <div class="file-name" id="resumeName"></div>
          <div class="field" style="margin-top:16px"><label for="profileJson">Saved profile JSON</label><textarea id="profileJson" class="json-editor">${esc(JSON.stringify(profile, null, 2))}</textarea></div>
          <div class="row end" style="margin-top:12px"><span class="hint grow">Save after editing. Invalid JSON is rejected before it touches the database.</span><button class="button" id="saveProfile">${icon('check')} Save profile</button></div>
        </div>
      </section>
      <div class="stack">
        <section class="card">
          <div class="card-head"><div><h2>Candidate snapshot</h2><p>${esc(profile.location || 'Location not set')}</p></div></div>
          <div class="card-body">
            <div class="list">
              <div class="list-item"><div class="list-icon">${icon('profile')}</div><div class="list-main"><strong>${esc(profile.name || 'No name')}</strong><span>${esc(profile.email || 'No email')} · ${esc(profile.phone || 'No phone')}</span></div></div>
              <div class="list-item"><div class="list-icon green">${icon('building')}</div><div class="list-main"><strong>${esc(profile.education?.degree || 'Education not set')}</strong><span>${esc(profile.education?.college || '')} · ${esc(profile.education?.graduation || '')}</span></div></div>
              <div class="list-item"><div class="list-icon amber">${icon('link')}</div><div class="list-main"><strong>Links</strong><span>${['github', 'linkedin', 'leetcode'].filter(key => safeUrl(links[key])).map(key => `<a class="link-button" href="${attr(safeUrl(links[key]))}" target="_blank" rel="noopener noreferrer">${esc(key)}</a>`).join(' · ') || '—'}</span></div></div>
            </div>
          </div>
        </section>
        <section class="card">
          <div class="card-head"><div><h2>Runtime</h2><p>Local behavior and guardrails.</p></div></div>
          <div class="card-body">
            <div class="settings-line"><span>AI mode</span><b>${esc(dashboard.ai.mode)}</b></div>
            <div class="settings-line"><span>Model</span><b>${esc(dashboard.ai.model || 'deterministic fallback')}</b></div>
            <div class="settings-line"><span>SMTP</span><b>${dashboard.smtp.configured ? esc(dashboard.smtp.sender) : 'Not configured'}</b></div>
            <div class="settings-line"><span>Real sends</span><b>Explicit confirmation only</b></div>
            <div class="settings-line"><span>Auto-submit</span><b>Never</b></div>
            <div class="row" style="margin-top:12px"><a class="button ghost small" href="/demo" target="_blank" rel="noopener noreferrer">${icon('external')} Application form demo</a></div>
          </div>
        </section>
      </div>
    </div>`;
  $('#resumeFile')?.addEventListener('change', async event => {
    const file = event.target.files?.[0];
    if (!file) return;
    $('#resumeName').textContent = file.name;
    const form = new FormData();
    form.append('file', file);
    try {
      const response = await fetch('/intake', { method: 'POST', body: form });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || 'Upload failed');
      toast(`Resume indexed: ${result.chunks} chunks from ${fmtNumber(result.characters)} characters.`, 'success');
      await renderProfile();
    } catch (error) {
      toast(error.message, 'error');
    }
  });
  $('#saveProfile')?.addEventListener('click', async event => {
    let data;
    try { data = JSON.parse($('#profileJson').value); }
    catch { toast('The profile is not valid JSON.', 'error'); return; }
    const restore = setBusy(event.currentTarget, 'Saving…');
    try {
      await api('/profile', { method: 'PUT', body: JSON.stringify(data) });
      toast('Profile saved.', 'success');
      await refreshChrome();
      await renderProfile();
    } catch (error) {
      toast(error.message, 'error');
    } finally {
      restore();
    }
  });
}

let modalFocusReturn = null;

function openModal({ title, subtitle = '', body = '', footer = '', size = '' }) {
  const root = $('#modalRoot');
  if (!$('.modal', root)) modalFocusReturn = document.activeElement;
  root.innerHTML = `<div class="modal-backdrop"><div class="modal ${size}" role="dialog" aria-modal="true" aria-label="${attr(title)}">
    <div class="modal-head"><div><h2>${esc(title)}</h2>${subtitle ? `<p>${esc(subtitle)}</p>` : ''}</div><button class="icon-button" data-close aria-label="Close">${icon('close')}</button></div>
    <div class="modal-body">${body}</div>
    ${footer ? `<div class="modal-foot">${footer}</div>` : ''}
  </div></div>`;
  const backdrop = $('.modal-backdrop', root);
  backdrop.addEventListener('click', event => { if (event.target === backdrop) closeModal(); });
  $$('[data-close]', root).forEach(button => button.addEventListener('click', closeModal));
  document.body.style.overflow = 'hidden';
  window.setTimeout(() => $('.modal button, .modal input, .modal select, .modal textarea', root)?.focus(), 40);
  return $('.modal', root);
}

function closeModal() {
  const root = $('#modalRoot');
  if (!root || !root.childElementCount) return;
  root.innerHTML = '';
  document.body.style.overflow = '';
  const target = modalFocusReturn;
  modalFocusReturn = null;
  if (target?.isConnected) target.focus?.();
}

document.addEventListener('keydown', event => {
  const modal = $('#modalRoot .modal');
  if (!modal) return;
  if (event.key === 'Escape') {
    closeModal();
    return;
  }
  if (event.key !== 'Tab') return;
  const focusable = $$('a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])', modal)
    .filter(node => node.offsetParent !== null);
  if (!focusable.length) return;
  const first = focusable[0];
  const last = focusable[focusable.length - 1];
  if (event.shiftKey && document.activeElement === first) {
    event.preventDefault();
    last.focus();
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault();
    first.focus();
  }
});

$('#menuButton')?.addEventListener('click', () => {
  const open = document.body.classList.toggle('nav-open');
  $('#menuButton').setAttribute('aria-expanded', String(open));
});
$('#mobileScrim')?.addEventListener('click', closeNav);
$('#refreshButton')?.addEventListener('click', async () => {
  const restore = setBusy($('#refreshButton'), 'Refreshing');
  try {
    await refreshChrome();
    await render();
    toast('Workspace refreshed.', 'success');
  } finally {
    restore();
  }
});
window.addEventListener('hashchange', render);

(async function boot() {
  try {
    const [dashboard, ai] = await Promise.all([api('/dashboard'), api('/ai/status')]);
    state.dashboard = dashboard;
    state.ai = ai;
    if (!location.hash) history.replaceState(null, '', '#/overview');
    syncChrome();
    await render();
  } catch (error) {
    $('#view').innerHTML = `<div class="card card-pad">${emptyHTML('alert', 'JobAgent is not ready', error.message, '')}</div>`;
  }
})();
