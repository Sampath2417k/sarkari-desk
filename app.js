(() => {
  'use strict';
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
  const escapeHTML = (value) => String(value ?? '').replace(/[&<>"']/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);
  const themes = [
    ['system', 'System', '#89938d'], ['newspaper', 'Newspaper', '#176b4d'], ['material-you', 'Material You', '#6951a1'], ['catppuccin', 'Catppuccin', '#cba6f7'], ['gruvbox', 'Gruvbox', '#b8bb26'], ['nord', 'Nord', '#88c0d0'], ['dracula', 'Dracula', '#bd93f9'], ['amoled-black', 'AMOLED Black', '#73e0a4'], ['retro-pixel', 'Retro Pixel', '#26765e'], ['solarized-light', 'Solarized Light', '#268bd2'], ['solarized-dark', 'Solarized Dark', '#2aa198'], ['monokai', 'Monokai', '#a6e22e'], ['one-dark', 'One Dark', '#61afef']
  ];
  const themeTrigger = $('#themeTrigger');
  const themeMenu = $('#themeMenu');
  const themeLabel = $('#themeLabel');
  let activeTheme = localStorage.getItem('sarkari-theme') || 'newspaper';
  if (!themes.some(([key]) => key === activeTheme)) activeTheme = 'newspaper';
  themes.forEach(([key, name, swatch]) => {
    const button = document.createElement('button');
    button.type = 'button'; button.className = 'theme-option'; button.role = 'menuitemradio'; button.dataset.theme = key;
    button.innerHTML = `<span class="theme-swatch" aria-hidden="true"></span><span>${escapeHTML(name)}</span><span class="theme-check" aria-hidden="true"></span>`;
    themeMenu.append(button);
  });
  function setTheme(key, persist = true) {
    const item = themes.find(([themeKey]) => themeKey === key) || themes[1];
    activeTheme = item[0]; document.documentElement.dataset.theme = item[0]; themeLabel.textContent = item[1];
    $$('.theme-option', themeMenu).forEach((button) => { const chosen = button.dataset.theme === item[0]; button.setAttribute('aria-checked', String(chosen)); $('.theme-check', button).textContent = chosen ? '✓' : ''; });
    if (persist) localStorage.setItem('sarkari-theme', item[0]);
  }
  setTheme(activeTheme, false);
  function closeThemeMenu(focusTrigger = false) { themeMenu.hidden = true; themeTrigger.setAttribute('aria-expanded', 'false'); if (focusTrigger) themeTrigger.focus(); }
  themeTrigger.addEventListener('click', () => { const open = themeMenu.hidden; themeMenu.hidden = !open; themeTrigger.setAttribute('aria-expanded', String(open)); if (open) $('.theme-option[aria-checked="true"]', themeMenu)?.focus(); });
  themeMenu.addEventListener('click', (event) => { const button = event.target.closest('.theme-option'); if (!button) return; setTheme(button.dataset.theme); closeThemeMenu(true); });
  themeMenu.addEventListener('keydown', (event) => {
    const options = $$('.theme-option', themeMenu); const index = options.indexOf(document.activeElement);
    if (event.key === 'Escape') { event.preventDefault(); closeThemeMenu(true); }
    else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') { event.preventDefault(); options[(index + (event.key === 'ArrowDown' ? 1 : -1) + options.length) % options.length].focus(); }
    else if (event.key === 'Home' || event.key === 'End') { event.preventDefault(); options[event.key === 'Home' ? 0 : options.length - 1].focus(); }
  });
  document.addEventListener('click', (event) => { if (!event.target.closest('.theme-wrap') && !themeMenu.hidden) closeThemeMenu(); });

  const menuToggle = $('#menuToggle'); const primaryNav = $('#primaryNav');
  menuToggle.addEventListener('click', () => { const open = menuToggle.getAttribute('aria-expanded') !== 'true'; menuToggle.setAttribute('aria-expanded', String(open)); menuToggle.setAttribute('aria-label', open ? 'Close navigation' : 'Open navigation'); primaryNav.classList.toggle('open', open); });
  primaryNav.addEventListener('click', (event) => { if (event.target.closest('a')) { menuToggle.setAttribute('aria-expanded', 'false'); menuToggle.setAttribute('aria-label', 'Open navigation'); primaryNav.classList.remove('open'); } });

  const localToday = new Date();
  const todayISO = `${localToday.getFullYear()}-${String(localToday.getMonth() + 1).padStart(2, '0')}-${String(localToday.getDate()).padStart(2, '0')}`;
  let filters = { status: '', category: '', sector: '', state: '', qualification: '', age: '', vacancies: '', sort: 'closing', closed: false, q: '' };
  let pageSize = 24; let detailJob = null; let returnFocus = null;
  try { const params = new URLSearchParams(location.search); for (const key of Object.keys(filters)) if (params.has(key)) filters[key] = key === 'closed' ? params.get(key) === '1' : params.get(key); } catch { /* file:// may not support query state */ }
  const statusDefs = ['Open', 'Closing Soon', 'Upcoming'];
  const officialIcons = {
    briefcase: `<rect x="3" y="7.5" width="18" height="12" rx="2.5"/><path d="M9 7.5V5.5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2M3 12.5h18"/>`,
    news: `<rect x="3" y="4.5" width="14" height="15.5" rx="2"/><path d="M17 8h3.5v9.5a2.5 2.5 0 0 1-2.5 2.5M7 9h6M7 12.5h6M7 16h4"/>`,
    landmark: `<path d="M12 3.6v1.8"/><path d="M7.5 8.2C7.5 5.9 9.5 4.4 12 4.4s4.5 1.5 4.5 3.8z"/><path d="M4.5 8.2h15"/><path d="M6.2 8.2v8.4M10 8.2v8.4M14 8.2v8.4M17.8 8.2v8.4"/><path d="M4 16.6h16M3 19.8h18"/>`,
    laptop: `<rect x="4" y="5" width="16" height="10.5" rx="1.8"/><path d="M2 19.5h20"/>`,
    pillar: `<path d="M9.2 3.5h5.6l1 2.8H8.2z"/><path d="M7 6.6h10"/><circle cx="12" cy="14" r="4.4"/><path d="M12 9.6v8.8M7.6 14h8.8M8.9 10.9l6.2 6.2M15.1 10.9l-6.2 6.2"/><path d="M8 21h8"/>`,
    train: `<rect x="5" y="3" width="14" height="13" rx="4"/><path d="M5 9.5h14"/><circle cx="9" cy="12.5" r="1" fill="currentColor" stroke="none"/><circle cx="15" cy="12.5" r="1" fill="currentColor" stroke="none"/><path d="M9 16l-2 4M15 16l2 4M7.5 20h9"/>`,
    bank: `<path d="M3 9.2L12 4l9 5.2"/><path d="M5.2 9.2v7.4M9.5 9.2v7.4M14.5 9.2v7.4M18.8 9.2v7.4"/><path d="M3.5 19.6h17M4.5 16.6h15"/>`,
    shield: `<path d="M12 3l7.2 2.6v5.2c0 4.5-2.9 7.8-7.2 9.7-4.3-1.9-7.2-5.2-7.2-9.7V5.6z"/><path d="M12 7.3l1.3 2.7 3 .4-2.2 2.1.5 3-2.6-1.4-2.6 1.4.5-3-2.2-2.1 3-.4z" fill="currentColor" stroke="none"/>`,
    anchor: `<circle cx="12" cy="5" r="2.6"/><path d="M12 7.6V21M5 12H3a9 9 0 0 0 18 0h-2"/>`,
    plane: `<path d="M12 2.3c.9 0 1.5 1.1 1.7 2.6l.5 3.5 6.6 3.4v2.1l-6.6-1.2v4.1l2.1 1.8v1.7L12 19l-4.3.9v-1.7l2.1-1.8v-4.1L3.2 13.9v-2.1l6.6-3.4.5-3.5C10.5 3.4 11.1 2.3 12 2.3z" fill="currentColor" stroke="none"/>`,
    atom: `<circle cx="12" cy="12" r="1.4" fill="currentColor" stroke="none"/><ellipse cx="12" cy="12" rx="9" ry="3.6"/><ellipse cx="12" cy="12" rx="9" ry="3.6" transform="rotate(60 12 12)"/><ellipse cx="12" cy="12" rx="9" ry="3.6" transform="rotate(120 12 12)"/>`,
    rocket: `<path d="M14.2 4.2c1.9-1.3 4.2-1.9 6.4-1.7.2 2.2-.4 4.5-1.7 6.4l-5.9 5.9-4.7-4.7z"/><circle cx="16.2" cy="7.8" r="1.4"/><path d="M9.1 9.6l-3.5.9 1.5 3.4M14.4 14.9l-.9 3.5-3.4-1.5M7.6 16.4l-3.2 3.2"/>`,
    bolt: `<path d="M13 2.5 4.5 13.5H11l-1 8 8.5-11H12z"/>`,
    flame: `<path d="M12 3c3 3.6 5.5 6.3 5.5 10a5.5 5.5 0 0 1-11 0c0-1.7.8-3.1 1.8-4.5.5 1.3 1.3 2 2.2 2.3C10 8.6 10.6 5.9 12 3z"/>`,
    gear: `<circle cx="12" cy="12" r="3.2"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1a2 2 0 1 1-2.9 2.9l-.1-.1a1.7 1.7 0 0 0-2.9 1.2 2 2 0 1 1-4 0 1.7 1.7 0 0 0-2.9-1.2l-.1.1a2 2 0 1 1-2.9-2.9l.1-.1A1.7 1.7 0 0 0 3 15a2 2 0 1 1 0-4 1.7 1.7 0 0 0 1.2-2.9l-.1-.1a2 2 0 1 1 2.9-2.9l.1.1A1.7 1.7 0 0 0 10 4a2 2 0 1 1 4 0 1.7 1.7 0 0 0 2.9 1.2l.1-.1a2 2 0 1 1 2.9 2.9l-.1.1A1.7 1.7 0 0 0 21 12a2 2 0 1 1 0 4z"/>`,
    factory: `<path d="M3 20V9.5l5 3V9.5l5 3V9.5l5 3V20z"/><path d="M3 20h18M7 20v-3.5M11.5 20v-3.5M16 20v-3.5"/><path d="M17 6.5V4h3v2.5"/>`,
    book: `<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z"/><path d="M4 20.5A2.5 2.5 0 0 1 6.5 18H20v3H6.5A2.5 2.5 0 0 1 4 20.5z"/>`,
    grad: `<path d="M2.5 9.5 12 4.5l9.5 5L12 14.5z"/><path d="M6.5 12v4.5c1.5 1.3 3.4 2 5.5 2s4-.7 5.5-2V12M21.5 9.5v5.5"/>`,
    medical: `<circle cx="12" cy="12" r="8.6"/><path d="M12 7.4v9.2M7.4 12h9.2" stroke-width="2.2"/>`,
    crest: `<path d="M12 3l7.5 2.8v5.6c0 4.7-3.1 8-7.5 9.6-4.4-1.6-7.5-4.9-7.5-9.6V5.8z"/><path d="M7.6 10.4c1.5-.7 3.1-.5 4.4.5 1.3-1 2.9-1.2 4.4-.5v4.1c-1.5-.7-3.1-.5-4.4.5-1.3-1-2.9-1.2-4.4-.5z"/><path d="M12 10.9v4.1"/>`,
    rupee: `<circle cx="12" cy="12" r="8.6"/><text x="12" y="16" text-anchor="middle" font-family="Arial,Helvetica,sans-serif" font-size="11" font-weight="700" fill="currentColor" stroke="none">₹</text>`
  };
  let portalData = null; let activeSiteCategory = 'all';
  let activeStateId = ''; let activeStateType = 'all';
  const stateKey = 'sarkari-state';
  const appliedKey = 'sarkari-applied';
  let applied = new Set(); let jobs = []; let toastTimer;
  try { const saved = JSON.parse(localStorage.getItem(appliedKey) || '[]'); if (Array.isArray(saved)) applied = new Set(saved.map(String)); } catch { applied = new Set(); }
  const qualificationOf = (job) => job.qualification ?? job.eligibility?.qualification ?? '';
  const ageMinOf = (job) => job.ageMin ?? job.eligibility?.age?.min ?? null;
  const ageMaxOf = (job) => job.ageMax ?? job.eligibility?.age?.max ?? null;
  const lastDateOf = (job) => job.lastDate ?? job.importantDates?.lastDate ?? '';
  const examDateOf = (job) => job.examDate ?? job.importantDates?.examDate ?? '';
  const categoryFor = (job) => job.category || (/rail/i.test(`${job.title} ${job.org}`) ? 'Railway' : /bank|ibps/i.test(`${job.title} ${job.org}`) ? 'Banking' : /ssc/i.test(`${job.title} ${job.org}`) ? 'SSC' : /police|army|navy|defence/i.test(`${job.title} ${job.org}`) ? 'Police & Defence' : /nurse|medical|health/i.test(`${job.title} ${job.org}`) ? 'Medical & Health' : 'Other');
  const stateOf = (job) => job.state || job.location || 'All India';
  const levelsOf = (job) => Array.isArray(job.qualificationLevels) && job.qualificationLevels.length ? job.qualificationLevels : (() => { const q = qualificationOf(job).toLowerCase(); return [['10th', /10th|matric/], ['12th', /12th|intermediate/], ['ITI', /\biti\b/], ['Diploma', /diploma/], ['Graduate', /graduate|b\.?[a-z]|bachelor/], ['Postgraduate', /postgraduate|master|m\.?[a-z]|ph\.?d/], ['Professional', /ca |cma|llb|mbbs|b\.ed/]].filter(([, re]) => re.test(q)).map(([name]) => name); })();
  function effectiveStatus(job) {
    const stored = String(job.status || '').trim();
    if (stored === 'Result Out') return 'Result Out';
    const start = job.applicationStart;
    if (start && start > todayISO && !['Result Out', 'Closed'].includes(stored)) return 'Upcoming';
    const lastDateRaw = lastDateOf(job);
    if (!lastDateRaw) return stored || 'Upcoming';
    const lastDate = new Date(`${lastDateRaw}T23:59:59`);
    if (Number.isNaN(lastDate.getTime())) return stored || 'Upcoming';
    const today = new Date(`${todayISO}T00:00:00`);
    if (today > new Date(`${lastDateRaw}T00:00:00`)) return stored === 'Result Out' ? 'Result Out' : 'Closed';
    const daysLeft = Math.ceil((new Date(`${lastDateRaw}T00:00:00`) - today) / 86400000);
    return daysLeft <= 7 ? 'Closing Soon' : 'Open';
  }
  function inAgeBand(job, band) { const min = Number(ageMinOf(job)); const max = Number(ageMaxOf(job)); if (!Number.isFinite(min) || !Number.isFinite(max)) return false; const [lo, hi] = band === '36+' ? [36, Infinity] : band.split('-').map(Number); return max >= lo && min <= hi; }
  const isClosed = (job) => ['Closed', 'Result Out'].includes(effectiveStatus(job));
  function matches(job) { const st = effectiveStatus(job); if (!filters.closed && isClosed(job)) return false; if (filters.status && st !== filters.status) return false; if (filters.category && categoryFor(job) !== filters.category) return false; if (filters.sector && (job.sector || 'Other') !== filters.sector) return false; if (filters.state && stateOf(job) !== filters.state) return false; if (filters.qualification && !levelsOf(job).includes(filters.qualification)) return false; if (filters.age && !inAgeBand(job, filters.age)) return false; if (filters.vacancies && (Number(job.vacancies) || 0) < Number(filters.vacancies)) return false; const q = filters.q.trim().toLowerCase(); return !q || `${job.title} ${job.org} ${qualificationOf(job)} ${stateOf(job)} ${categoryFor(job)} ${job.sector || ''} ${job.source || ''} ${job.tags || ''} ${job.summary || ''}`.toLowerCase().includes(q); }
  function escapeAttr(value) { return escapeHTML(value); }
  function formatDate(value) { if (!value) return 'Not listed'; const date = new Date(`${value}T00:00:00`); return Number.isNaN(date.getTime()) ? escapeHTML(value) : new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }).format(date); }
  function ageText(job) { const min = ageMinOf(job), max = ageMaxOf(job); if (min == null && max == null) return 'Not listed'; if (min != null && max != null) return `${min}–${max} years`; return min != null ? `${min}+ years` : `Up to ${max} years`; }
  function statusLabel(job, status = effectiveStatus(job)) { if (status !== 'Closing Soon') return status; const last = lastDateOf(job); if (!last) return status; const days = Math.ceil((new Date(`${last}T00:00:00`) - new Date(`${todayISO}T00:00:00`)) / 86400000); return days === 0 ? 'Closes today' : status; }
  function statusClass(status) { return ({ 'Open': 'status-open', 'Closing Soon': 'status-closing', 'Closed': 'status-closed', 'Result Out': 'status-result', 'Upcoming': 'status-upcoming' })[status] || 'status-upcoming'; }
  function showToast(message) { const toast = $('#toast'); toast.textContent = message; toast.classList.add('show'); clearTimeout(toastTimer); toastTimer = setTimeout(() => toast.classList.remove('show'), 2600); }
  const countBy = (key, value) => jobs.filter((job) => key === 'status' ? effectiveStatus(job) === value : key === 'qualification' ? levelsOf(job).includes(value) : key === 'age' ? inAgeBand(job, value) : key === 'vacancies' ? (Number(job.vacancies) || 0) >= Number(value) : String(key === 'category' ? categoryFor(job) : key === 'sector' ? job.sector || 'Other' : stateOf(job)) === value).length;
  function renderStats() { const active = jobs.filter((job) => !isClosed(job)); const soon = active.filter((job) => effectiveStatus(job) === 'Closing Soon').length; const vacancies = active.reduce((sum, job) => sum + (Number(job.vacancies) || 0), 0); const states = new Set(active.map(stateOf)).size; const categories = new Set(active.map(categoryFor)).size; $('#stats').innerHTML = [[active.length, 'Active opportunities'], [soon, 'Closing within 7 days'], [vacancies.toLocaleString('en-IN'), 'Vacancies'], [`${states} / ${categories}`, 'States / fields']].map(([value, label]) => `<div class="stat"><strong>${escapeHTML(value)}</strong><span>${escapeHTML(label)}</span></div>`).join(''); }
  function facetOptions(key) { const source = jobs.filter((job) => filters.closed || !isClosed(job)); const vals = key === 'category' ? source.map(categoryFor) : key === 'sector' ? source.map((job) => job.sector || 'Other') : key === 'state' ? source.map(stateOf) : key === 'qualification' ? source.flatMap(levelsOf) : []; const valueFor=(job,value)=>key==='category'?categoryFor(job):key==='sector'?job.sector||'Other':key==='state'?stateOf(job):levelsOf(job).includes(value)?value:''; return [...new Set(vals)].filter(Boolean).map((value) => [value, source.filter((job) => valueFor(job,value) === value).length]).sort((a,b) => b[1]-a[1] || a[0].localeCompare(b[0])); }
  function selectField(key, label, choices) { return `<label class="facet-field"><span>${label}</span><select data-select-filter="${key}"><option value="">All ${label.toLowerCase()}</option>${choices.map(([value,count]) => `<option value="${escapeAttr(value)}" ${filters[key]===value?'selected':''}>${escapeHTML(value)} (${count})</option>`).join('')}</select></label>`; }
  function renderFilters() { const focused=document.activeElement; const focusKey=focused?.dataset?.selectFilter||focused?.dataset?.filterKey||(focused?.matches('[data-include-closed]')?'closed':''); const focusMobile=!!focused?.closest('#mobileFilterFields'); const categories=facetOptions('category'), sectors=facetOptions('sector'), states=facetOptions('state'), quals=facetOptions('qualification'); const age=[['18-25','18–25'],['26-30','26–30'],['31-35','31–35'],['36+','36+']].map(([v,l])=>[v,l,countBy('age',v)]); const facets=`<fieldset><legend>Status</legend>${statusDefs.map(v=>`<label class="facet-check"><input type="radio" name="status" data-filter-key="status" value="${v}" ${filters.status===v?'checked':''}><span>${v}</span><small>${countBy('status',v)}</small></label>`).join('')}</fieldset>${selectField('category','Category',categories)}${selectField('sector','Sector',sectors)}${selectField('state','State / UT',states)}${selectField('qualification','Qualification',quals)}${selectField('age','Age band',age.map(([v,l,c])=>[v,l+' · '+c]))}<label class="facet-field"><span>Minimum vacancies</span><select data-select-filter="vacancies"><option value="">Any</option>${[100,500,1000].map(v=>`<option value="${v}" ${filters.vacancies==v?'selected':''}>${v}+</option>`).join('')}</select></label><label class="facet-check"><input type="checkbox" data-include-closed ${filters.closed?'checked':''}><span>Include closed / expired</span><small>${jobs.filter(isClosed).length}</small></label>`; for(const root of [$('#filterFields'),$('#mobileFilterFields')]){if(!root.dataset.ready){root.innerHTML=root.id==='mobileFilterFields'?facets.replaceAll('name="status"','name="status-mobile"'):facets;root.dataset.ready='1'}for(const control of root.querySelectorAll('[data-select-filter]'))control.value=filters[control.dataset.selectFilter]||'';for(const control of root.querySelectorAll('[data-filter-key]'))control.checked=control.value===filters[control.dataset.filterKey];for(const control of root.querySelectorAll('[data-include-closed]'))control.checked=filters.closed} const chips=Object.entries(filters).filter(([k,v])=>k!=='closed'&&k!=='sort'&&v).map(([k,v])=>`<button class="active-filter" data-remove-filter="${k}" type="button">${escapeHTML(k==='q'?'Search':k)}: ${escapeHTML(v)} ×</button>`); $('#activeFilters').innerHTML=chips.join(''); }
  function sortedJobs(list) { return list.sort((a,b)=> { if(filters.sort==='newest') return String(b.postDate||'').localeCompare(String(a.postDate||'')); if(filters.sort==='vacancies') return (Number(b.vacancies)||0)-(Number(a.vacancies)||0); if(filters.sort==='title') return String(a.title||'').localeCompare(String(b.title||'')); return String(lastDateOf(a)).localeCompare(String(lastDateOf(b))); }); }
  function jobCard(job, index) { const id=String(job.id??job.title??index), appliedState=applied.has(id), status=effectiveStatus(job), last=lastDateOf(job); const days=Math.ceil((new Date(`${last}T00:00:00`)-new Date(`${todayISO}T00:00:00`))/86400000); const apply=/^https:\/\//i.test(job.officialApplyLink||'')?job.officialApplyLink:'#websites'; return `<article class="job-card${appliedState?' is-applied':''}" data-job-id="${escapeAttr(id)}"><div class="job-card-top"><span class="status-badge ${statusClass(status)}">${escapeHTML(statusLabel(job, status))}</span>${!isClosed(job)&&last&&Number.isFinite(days)&&days>0?`<span class="days-pill">${days===1?'Closes in 1 day':`Closes in ${days} days`}</span>`:''}</div><h3 class="job-title"><button class="job-detail-trigger" data-detail="${escapeAttr(id)}" type="button">${escapeHTML(job.title||'Government opportunity')}</button></h3><p class="job-org">${escapeHTML(job.org||'Recruiting authority not listed')}</p><div class="job-tags">${[...new Set([categoryFor(job), job.sector, stateOf(job)].filter(Boolean))].map(tag=>`<span>${escapeHTML(tag)}</span>`).join('')}</div><div class="job-facts"><div class="fact"><span>Vacancies</span><strong>${Number(job.vacancies)?Number(job.vacancies).toLocaleString('en-IN'):'Not listed'}</strong></div><div class="fact"><span>Qualification</span><strong>${escapeHTML(qualificationOf(job)||'Not listed')}</strong></div><div class="fact"><span>Last date</span><strong>${formatDate(last)}</strong></div><div class="fact"><span>Posted</span><strong>${formatDate(job.postDate)}</strong></div><div class="fact"><span>Age</span><strong>${escapeHTML(ageText(job))}</strong></div></div>${job.summary?`<p class="job-summary">${escapeHTML(job.summary)}</p>`:''}<div class="job-actions"><button class="button-secondary" data-detail="${escapeAttr(id)}" type="button">View details</button><a class="apply-link" href="${escapeAttr(apply)}" target="_blank" rel="noopener noreferrer">Official apply ↗</a><button class="applied-toggle" type="button" aria-pressed="${appliedState}" data-toggle-applied="${escapeAttr(id)}">${appliedState?'✓ Applied':'Mark applied'}</button></div></article>`; }
  function renderJobs() { renderFilters(); const filtered=sortedJobs(jobs.filter(matches)); const visible=filtered.slice(0,pageSize); $('#jobsGrid').innerHTML=visible.map(jobCard).join(''); $('#emptyState').hidden=filtered.length>0; $('#loadMore').hidden=visible.length>=filtered.length; $('#resultsSummary').innerHTML=`Showing <strong>${visible.length}</strong> of <strong>${filtered.length}</strong> matching listings${filters.q?` for “${escapeHTML(filters.q)}”`:''}`; const sort=$('#sortJobs'); if(sort) sort.value=filters.sort; syncURL(); }
  function syncURL() { try { if(location.protocol==='file:') return; const url=new URL(location.href); for(const key of Object.keys(filters)) { if(filters[key]) url.searchParams.set(key,key==='closed'?'1':filters[key]); else url.searchParams.delete(key); } const current=new URL(location.href); if(url.search===current.search)return; const previous=new URLSearchParams(current.search); const searchOnly=previous.get('q')!==url.searchParams.get('q')&&[...previous.keys()].filter((key)=>key!=='q').join('|')===[...url.searchParams.keys()].filter((key)=>key!=='q').join('|'); history[searchOnly?'replaceState':'pushState'](null,'',url); } catch { /* static file URLs can reject history updates */ } }
  function details(job) { const dates=[['Posted',job.postDate],['Applications open',job.applicationStart],['Last date',lastDateOf(job)],['Exam date',examDateOf(job)]]; const list=(arr)=>Array.isArray(arr)?(arr.length?arr.join(' · '):'Not listed'):(arr||'Not listed'); return `<div class="dialog-backdrop" id="detailBackdrop"><section class="detail-dialog" role="dialog" aria-modal="true" aria-labelledby="detailTitle" tabindex="-1"><button class="dialog-close" data-close-dialog aria-label="Close details">×</button><span class="status-badge ${statusClass(effectiveStatus(job))}">${escapeHTML(statusLabel(job))}</span><h2 id="detailTitle">${escapeHTML(job.title)}</h2><p>${escapeHTML(job.org||'Recruiting authority not listed')}</p><div class="detail-grid"><div><b>Vacancies</b>${job.vacancies??'Not listed'}</div><div><b>Qualification</b>${escapeHTML(qualificationOf(job)||'Not listed')}</div><div><b>Age</b>${escapeHTML(ageText(job))}</div><div><b>Fee</b>${escapeHTML(job.fee||'Not listed')}</div><div><b>Pay / salary</b>${escapeHTML([job.payLevel,job.salary].filter(Boolean).join(' · ')||'Not listed')}</div><div><b>Category / sector / state</b>${escapeHTML([...new Set([categoryFor(job),job.sector,stateOf(job)].filter(Boolean))].join(' · '))}</div></div><h3>Important dates</h3><ul>${dates.map(([n,v])=>`<li><b>${n}:</b> ${escapeHTML(formatDate(v))}</li>`).join('')}</ul><h3>Selection stages</h3><p>${escapeHTML(list(job.selectionStages))}</p><h3>Syllabus</h3><p>${escapeHTML(job.syllabus||'Not listed')}</p>${job.summary?`<h3>Summary</h3><p>${escapeHTML(job.summary)}</p>`:''}<div class="detail-links">${/^https:\/\//i.test(job.officialApplyLink||'')?`<a href="${escapeAttr(job.officialApplyLink)}" target="_blank" rel="noopener">Official apply ↗</a>`:''}${/^https:\/\//i.test(job.officialNotificationPDF||'')?`<a href="${escapeAttr(job.officialNotificationPDF)}" target="_blank" rel="noopener">Notification PDF ↗</a>`:''}${/^https:\/\//i.test(job.sourceUrl||'')?`<a href="${escapeAttr(job.sourceUrl)}" target="_blank" rel="noopener">Source: ${escapeHTML(job.source||'listing')} ↗</a>`:''}</div><p class="verified">Last verified: ${escapeHTML(job.lastVerified||'Not listed')}</p><button class="applied-toggle" data-toggle-applied="${escapeAttr(String(job.id??job.title))}" type="button">${applied.has(String(job.id??job.title))?'✓ Applied':'Mark applied'}</button></section></div>`; }
  function openDetails(id) { const index=jobs.findIndex((job,i)=>String(job.id??job.title??i)===id); if(index<0)return; detailJob=jobs[index]; returnFocus=document.activeElement; $('#dialogRoot').innerHTML=details(detailJob); const dialog=$('.detail-dialog'); dialog.focus(); $('#dialogRoot').addEventListener('click',dialogClick); document.addEventListener('keydown',dialogKey); }
  function dialogClick(e) { if(e.target.id==='detailBackdrop'||e.target.closest('[data-close-dialog]'))closeDetails(); }
  function dialogKey(e) { if(e.key==='Escape')closeDetails(); if(e.key==='Tab'){const els=$$('.detail-dialog button,.detail-dialog a');if(!els.length)return;const first=els[0],last=els[els.length-1];if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus()}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus()}} }
  function closeDetails(){ $('#dialogRoot').innerHTML=''; document.removeEventListener('keydown',dialogKey); detailJob=null; returnFocus?.focus(); }  function renderApplied() {
    const savedJobs = jobs.filter((job, index) => applied.has(String(job.id ?? job.title ?? index)));
    $('#appliedCount').textContent = String(savedJobs.length);
    $('#appliedGrid').innerHTML = savedJobs.length ? savedJobs.map((job) => `<article class="applied-card"><span class="org-mark" aria-hidden="true">${escapeHTML(String(job.source || job.org || 'JOB').slice(0, 5).toUpperCase())}</span><div class="applied-card-info"><strong>${escapeHTML(job.title || 'Government opportunity')}</strong><span>${escapeHTML(job.org || '')} · ${escapeHTML(stateOf(job))}</span></div><button class="remove-applied" type="button" data-toggle-applied="${escapeAttr(String(job.id ?? job.title))}" aria-label="Remove ${escapeAttr(job.title || 'job')} from applied jobs">×</button></article>`).join('') : `<div class="applied-empty"><span aria-hidden="true">✳</span><span>Mark an opportunity as applied to keep it in this list.</span></div>`;
  }
  function siteCard(site) {
    const icon = officialIcons[site.icon] || officialIcons.briefcase;
    const brand = /^#[0-9a-fA-F]{3,8}$/.test(String(site.brand || '')) ? String(site.brand) : '#1c7655';
    const covers = String(site.covers || '');
    const label = `${site.name || 'Official website'}${covers ? ' — ' + covers : ''} (opens in a new tab)`;
    return `<a class="official-card" href="${escapeAttr(site.url)}" target="_blank" rel="noopener noreferrer" title="${escapeAttr(label)}" aria-label="${escapeAttr(label)}"><span class="official-icon" style="--brand:${brand}" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${icon}</svg></span><span class="official-name"><strong>${escapeHTML(site.name || 'Official website')}</strong><span>${escapeHTML(covers)}</span></span><span class="external-arrow" aria-hidden="true">↗</span></a>`;
  }
  function renderOfficialSites() {
    const grid = $('#officialGrid'); const filters = $('#siteFilters'); if (!grid) return;
    if (!portalData) { grid.innerHTML = '<p class="site-loading">Loading official websites…</p>'; return; }
    const categories = Array.isArray(portalData.categories) ? portalData.categories : [];
    const total = categories.reduce((sum, category) => sum + (category.sites?.length || 0), 0);
    if (activeSiteCategory !== 'all' && !categories.some((category) => category.id === activeSiteCategory)) activeSiteCategory = 'all';
    if (filters) {
      const tabs = [{ id: 'all', name: 'All', count: total }].concat(categories.map((category) => ({ id: category.id, name: category.name, count: category.sites?.length || 0 })));
      filters.innerHTML = tabs.map((tab) => `<button class="filter-chip${activeSiteCategory === tab.id ? ' active' : ''}" type="button" data-site-category="${escapeAttr(tab.id)}" aria-pressed="${activeSiteCategory === tab.id}">${escapeHTML(tab.name)}<span class="chip-count">${tab.count}</span></button>`).join('');
    }
    const visible = activeSiteCategory === 'all' ? categories : categories.filter((category) => category.id === activeSiteCategory);
    grid.innerHTML = visible.length ? visible.map((category) => `<section class="site-group" aria-label="${escapeAttr(category.name)}"><div class="site-group-head"><h3>${escapeHTML(category.name)}</h3><span class="site-count">${category.sites?.length || 0} ${(category.sites?.length || 0) === 1 ? 'portal' : 'portals'}</span></div><div class="official-grid">${(category.sites || []).map(siteCard).join('')}</div></section>`).join('') : '<p class="site-loading">No official websites in this category yet.</p>';
  }
  const stateTypeNames = { psc: 'Service commission (PSC)', board: 'Boards & selection commissions', police: 'Police & uniformed services', other: 'Other boards' };
  const stateTypeOrder = ['psc', 'board', 'police', 'other'];
  function renderStateDirectory() {
    const grid = $('#stateGrid'); const stateSel = $('#stateSelect'); const typeSel = $('#stateTypeSelect'); if (!grid || !stateSel) return;
    if (!portalData) { grid.innerHTML = '<p class="site-loading">Loading state portals…</p>'; return; }
    const states = Array.isArray(portalData.states) ? portalData.states : [];
    if (!stateSel.options.length) {
      const saved = localStorage.getItem(stateKey) || '';
      activeStateId = states.some((st) => st.id === saved) ? saved : '';
      stateSel.innerHTML = '<option value="">Choose a state or UT…</option>' + states.map((st) => `<option value="${escapeAttr(st.id)}">${escapeHTML(st.name)} (${st.sites?.length || 0})</option>`).join('');
    }
    if (activeStateId && !states.some((st) => st.id === activeStateId)) { activeStateId = ''; localStorage.removeItem(stateKey); }
    stateSel.value = activeStateId;
    const state = states.find((st) => st.id === activeStateId) || null;
    if (typeSel) {
      if (!state) { typeSel.innerHTML = '<option value="all">All types</option>'; typeSel.disabled = true; activeStateType = 'all'; }
      else {
        typeSel.disabled = false;
        const counts = {}; (state.sites || []).forEach((site) => { const t = stateTypeOrder.includes(site.type) ? site.type : 'other'; counts[t] = (counts[t] || 0) + 1; });
        typeSel.innerHTML = '<option value="all">All types (' + (state.sites?.length || 0) + ')</option>' + stateTypeOrder.filter((t) => counts[t]).map((t) => `<option value="${t}">${stateTypeNames[t]} (${counts[t]})</option>`).join('');
        if (activeStateType !== 'all' && !counts[activeStateType]) activeStateType = 'all';
        typeSel.value = activeStateType;
      }
    }
    if (!state) { grid.innerHTML = '<p class="state-empty">Choose your state or union territory above to see only its official recruitment portals — PSCs, boards, police recruiters and more.</p>'; return; }
    const sites = activeStateType === 'all' ? (state.sites || []) : (state.sites || []).filter((site) => (stateTypeOrder.includes(site.type) ? site.type : 'other') === activeStateType);
    const count = sites.length;
    grid.innerHTML = count ? `<section class="site-group" aria-label="${escapeAttr(state.name)}"><div class="site-group-head"><h3>${escapeHTML(state.name)}</h3><span class="site-count">${count} ${count === 1 ? 'portal' : 'portals'}</span></div><div class="official-grid">${sites.map(siteCard).join('')}</div></section>` : '<p class="site-loading">No portals of this type in this state yet.</p>';
  }
  $('#stateSelect')?.addEventListener('change', (event) => { activeStateId = event.target.value; if (activeStateId) localStorage.setItem(stateKey, activeStateId); else localStorage.removeItem(stateKey); renderStateDirectory(); });
  $('#stateTypeSelect')?.addEventListener('change', (event) => { activeStateType = event.target.value; renderStateDirectory(); });
  function persistApplied() { localStorage.setItem(appliedKey, JSON.stringify([...applied])); }
  function updateFilter(key,value) { filters[key]=value; pageSize=24; renderJobs(); }
  document.addEventListener('change', (event) => { if(event.target.matches('[data-select-filter]')) updateFilter(event.target.dataset.selectFilter,event.target.value); if(event.target.matches('[data-filter-key]')) updateFilter(event.target.dataset.filterKey,event.target.value); if(event.target.matches('[data-include-closed]')) updateFilter('closed',event.target.checked); if(event.target.id==='sortJobs') updateFilter('sort',event.target.value); });
  document.addEventListener('click', (event) => { const detail=event.target.closest('[data-detail]'); if(detail){openDetails(detail.dataset.detail);return;} const chip=event.target.closest('[data-remove-filter]');if(chip){updateFilter(chip.dataset.removeFilter,'');return;} const persona=event.target.closest('[data-persona]');if(persona){const [key,value]=persona.dataset.persona.split(':');filters[key]=value;$('#jobs').scrollIntoView({behavior:'smooth'});renderJobs();return;} if(event.target.closest('#loadMore')){pageSize+=24;renderJobs();return;} const siteCategoryButton=event.target.closest('[data-site-category]');if(siteCategoryButton){activeSiteCategory=siteCategoryButton.dataset.siteCategory||'all';renderOfficialSites();return;} const appliedButton=event.target.closest('[data-toggle-applied]');if(appliedButton){const id=appliedButton.dataset.toggleApplied;const job=jobs.find((item,index)=>String(item.id??item.title??index)===id);if(applied.has(id)){applied.delete(id);showToast(`${job?.title||'Job'} removed from applied jobs.`)}else{applied.add(id);showToast(`${job?.title||'Job'} marked as applied.`)}persistApplied();renderJobs();renderApplied();if(detailJob)openDetails(id);return;} if(event.target.closest('#openFilters'))openDrawer();if(event.target.closest('#closeFilters')||event.target.id==='filterDrawer'||event.target.closest('#applyMobileFilters'))closeDrawer();if(event.target.closest('#clearMobileFilters'))resetFilters();if(event.target.closest('#retryLoad'))location.reload(); });
  let drawerFocus=null;function openDrawer(){drawerFocus=document.activeElement;$('#filterDrawer').hidden=false;document.body.classList.add('drawer-open');$('#closeFilters').focus()}function closeDrawer(){if($('#filterDrawer').hidden)return;$('#filterDrawer').hidden=true;document.body.classList.remove('drawer-open');drawerFocus?.focus()}
  $('#filterDrawer').addEventListener('keydown',event=>{if(event.key==='Escape'){closeDrawer();return}if(event.key==='Tab'){const els=$$('#filterDrawer button,#filterDrawer select,#filterDrawer input'),first=els[0],last=els[els.length-1];if(event.shiftKey&&document.activeElement===first){event.preventDefault();last.focus()}else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first.focus()}}});
  function resetFilters(){filters={status:'',category:'',sector:'',state:'',qualification:'',age:'',vacancies:'',sort:'closing',closed:false,q:''};$('#jobSearch').value='';$('#clearSearch').hidden=true;pageSize=24;renderJobs()}
  $('#resetFilters').addEventListener('click',resetFilters);$('#emptyReset').addEventListener('click',resetFilters);
  const searchInput=$('#jobSearch'),clearSearch=$('#clearSearch');searchInput.addEventListener('input',()=>{filters.q=searchInput.value.trim();clearSearch.hidden=!searchInput.value;renderJobs()});clearSearch.addEventListener('click',()=>{searchInput.value='';filters.q='';clearSearch.hidden=true;searchInput.focus();renderJobs()});$('#searchForm').addEventListener('submit',event=>{event.preventDefault();filters.q=searchInput.value.trim();$('#jobs').scrollIntoView({behavior:'smooth'});renderJobs()});
  searchInput.value=filters.q;clearSearch.hidden=!filters.q;window.addEventListener('popstate',()=>{try{const params=new URLSearchParams(location.search);for(const key of Object.keys(filters))filters[key]=key==='closed'?params.get(key)==='1':params.get(key)||'';searchInput.value=filters.q;clearSearch.hidden=!filters.q;pageSize=24;renderJobs()}catch{/* malformed query state */}});
  function renderPersonas(){const choices=[['qualification:10th','10th Pass'],['qualification:12th','12th Pass'],['qualification:ITI','ITI / Diploma'],['qualification:Graduate','Graduate'],['category:Engineering & PSU','Engineering'],['category:Medical & Health','Medical'],['category:Police & Defence','Defence / Police'],['category:Railway','Railway'],['category:Banking','Banking']];$('#personaChips').innerHTML=choices.filter(([pair])=>{const [k,v]=pair.split(':');return jobs.some(j=>k==='qualification'?levelsOf(j).includes(v):categoryFor(j)===v)}).map(([pair,label])=>`<button class="persona-chip" data-persona="${pair}" type="button">${label}</button>`).join('')}
  $('#year').textContent=String(new Date().getFullYear());  fetch('data/portals.json').then((response) => { if (!response.ok) throw new Error(`HTTP ${response.status}`); return response.json(); }).then((data) => { if (!data || !Array.isArray(data.categories)) throw new Error('The official websites list is missing.'); portalData = data; renderOfficialSites(); renderStateDirectory(); }).catch((error) => { console.error('Could not load official websites:', error); const grid = $('#officialGrid'); if (grid) grid.innerHTML = '<p class="site-loading">The official websites directory could not be loaded right now. Please refresh in a moment.</p>'; const sGrid = $('#stateGrid'); if (sGrid) sGrid.innerHTML = '<p class="site-loading">The state portals directory could not be loaded right now. Please refresh in a moment.</p>'; });
  fetch('data/jobs.json').then((response) => { if (!response.ok) throw new Error(`HTTP ${response.status}`); return response.json(); }).then((data) => {
    if (!Array.isArray(data.jobs)) throw new Error('The jobs list is missing.');
    jobs = data.jobs; renderStats(); renderPersonas(); renderJobs(); renderApplied(); renderOfficialSites();
    const heroSvg = $('.mascot'); const aboutSvg = $('.about-owl svg'); if (heroSvg && aboutSvg) aboutSvg.replaceWith(heroSvg.cloneNode(true));
  }).catch((error) => {
    console.error('Could not load job listings:', error);
    $('#jobsGrid').innerHTML = '<div class="empty-state"><span class="empty-icon" aria-hidden="true">!</span><h3>We couldn’t load the listings</h3><p>Please refresh the page in a moment. If the problem continues, check back later.</p><button class="button-secondary" id="retryLoad" type="button">Try again</button></div>';
    $('#resultsSummary').textContent = 'Job listings are temporarily unavailable.'; $('#stats').innerHTML = '<div class="stat"><strong>—</strong><span>Listings unavailable</span></div>'; renderOfficialSites(); renderApplied();
  });
})();
