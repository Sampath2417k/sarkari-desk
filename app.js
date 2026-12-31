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

  const statusDefs = [['all', 'All'], ['Open', 'Open'], ['Closing Soon', 'Closing Soon'], ['Closed', 'Closed'], ['Result Out', 'Result Out'], ['Upcoming', 'Upcoming']];
  const categoryDefs = [['Engineering', 'Engineering'], ['Medical', 'Medical'], ['Defence', 'Defence'], ['Banking', 'Banking'], ['SSC', 'SSC'], ['Diploma', 'Diploma']];
  const ageDefs = [['18-25', '18–25'], ['26-35', '26–35'], ['35+', '35+']];
  const officialSites = [
    ['Indian Railways', 'RRB', 'https://rrb.gov.in'], ['University of Delhi', 'DU', 'https://du.ac.in'], ['AIIMS New Delhi', 'AIIMS', 'https://aiims.edu'], ['SSC CGL', 'SSC', 'https://ssc.nic.in'], ['Income Tax Department', 'IT', 'https://itd.nic.in'], ['Delhi Police', 'DP', 'https://delhipolice.gov.in'], ['IBPS Clerk', 'IBPS', 'https://ibps.in'], ['State PSC', 'PSC', 'https://psc.gov.in'], ['ISRO', 'ISRO', 'https://isro.gov.in']
  ];
  const appliedKey = 'sarkari-applied';
  let applied = new Set(); let jobs = []; let activeFilter = 'all'; let searchTerm = ''; let toastTimer;
  try { const saved = JSON.parse(localStorage.getItem(appliedKey) || '[]'); if (Array.isArray(saved)) applied = new Set(saved.map(String)); } catch { applied = new Set(); }
  const normalized = (value) => String(value ?? '').toLowerCase();
  function categoryFor(job) {
    const source = `${job.org || ''} ${job.title || ''} ${job.eligibility?.qualification || ''}`.toLowerCase();
    if (/rail|engineer|technical/.test(source)) return 'Engineering';
    if (/nurse|aiims|medical|health/.test(source)) return 'Medical';
    if (/police|defence|army|navy|air force|sub-inspector/.test(source)) return 'Defence';
    if (/ibps|bank/.test(source)) return 'Banking';
    if (/ssc/.test(source)) return 'SSC';
    return 'Other';
  }
  function matchesCategory(job, category) { if (category === 'Diploma') return normalized(job.eligibility?.qualification).includes('diploma'); return categoryFor(job) === category; }
  function inAgeBand(job, band) {
    const min = Number(job.eligibility?.age?.min); const max = Number(job.eligibility?.age?.max);
    if (!Number.isFinite(min) || !Number.isFinite(max)) return false;
    if (band === '18-25') return min <= 25 && max >= 18;
    if (band === '26-35') return min <= 35 && max >= 26;
    return max >= 35;
  }
  function matchesFilter(job, filter) { if (filter === 'all') return true; if (statusDefs.some(([key]) => key === filter)) return job.status === filter; if (ageDefs.some(([key]) => key === filter)) return inAgeBand(job, filter); return matchesCategory(job, filter); }
  function escapeAttr(value) { return escapeHTML(value); }
  function formatDate(value) { if (!value) return 'Not listed'; const date = new Date(`${value}T00:00:00`); return Number.isNaN(date.getTime()) ? escapeHTML(value) : new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }).format(date); }
  function statusClass(status) { return ({ 'Open': 'status-open', 'Closing Soon': 'status-closing', 'Closed': 'status-closed', 'Result Out': 'status-result', 'Upcoming': 'status-upcoming' })[status] || 'status-upcoming'; }
  function showToast(message) { const toast = $('#toast'); toast.textContent = message; toast.classList.add('show'); clearTimeout(toastTimer); toastTimer = setTimeout(() => toast.classList.remove('show'), 2600); }
  function renderStats() {
    const vacancies = jobs.reduce((total, job) => total + (Number(job.vacancies) || 0), 0);
    const open = jobs.filter((job) => job.status === 'Open' || job.status === 'Closing Soon').length;
    const categories = new Set(jobs.map(categoryFor)).size;
    $('#stats').innerHTML = [[jobs.length, 'Current listings'], [open, 'Open opportunities'], [vacancies.toLocaleString('en-IN'), 'Total vacancies'], [categories, 'Career fields']].map(([value, label]) => `<div class="stat"><strong>${escapeHTML(value)}</strong><span>${escapeHTML(label)}</span></div>`).join('');
  }
  function renderFilterGroup(container, defs) {
    const host = $(container);
    host.innerHTML = defs.map(([key, label]) => {
      const count = key === 'all' ? jobs.length : jobs.filter((job) => matchesFilter(job, key)).length;
      return `<button class="filter-chip${activeFilter === key ? ' active' : ''}" type="button" data-filter="${escapeAttr(key)}" aria-pressed="${activeFilter === key}">${escapeHTML(label)}<span class="chip-count">${count}</span></button>`;
    }).join('');
  }
  function renderFilters() { renderFilterGroup('#statusFilters', statusDefs); renderFilterGroup('#categoryFilters', categoryDefs); renderFilterGroup('#ageFilters', ageDefs); }
  function jobCard(job, index) {
    const id = String(job.id ?? job.title ?? index); const isApplied = applied.has(id); const status = String(job.status || 'Upcoming');
    const qualification = job.eligibility?.qualification || 'Qualification not listed'; const dates = job.importantDates || {};
    const applyUrl = /^https:\/\//i.test(job.officialApplyLink || '') ? job.officialApplyLink : '#websites';
    return `<article class="job-card${isApplied ? ' is-applied' : ''}" data-job-id="${escapeAttr(id)}"><div class="job-card-top"><span class="org-mark" aria-hidden="true">${escapeHTML(String(job.source || job.org || 'JOB').slice(0, 5).toUpperCase())}</span><span class="status-badge ${statusClass(status)}">${escapeHTML(status)}</span></div><h3 class="job-title">${escapeHTML(job.title || 'Government opportunity')}</h3><p class="job-org">${escapeHTML(job.org || 'Recruiting authority not listed')}</p><p class="job-location">⌖ ${escapeHTML(job.location || 'Location not listed')}</p><span class="job-qualification">${escapeHTML(qualification)}</span><div class="job-facts"><div class="fact"><span>Vacancies</span><strong>${Number.isFinite(Number(job.vacancies)) ? Number(job.vacancies).toLocaleString('en-IN') : 'Not listed'}</strong></div><div class="fact"><span>Application fee</span><strong>${escapeHTML(job.fee || 'Not listed')}</strong></div><div class="fact"><span>Pay scale</span><strong>${escapeHTML(job.payLevel || 'Not listed')}</strong></div><div class="fact"><span>Selection</span><strong>${escapeHTML(Array.isArray(job.selectionStages) ? job.selectionStages.join(' · ') : job.selectionStages || 'Not listed')}</strong></div></div><div class="job-dates"><div class="fact"><span>Last date</span><strong>${formatDate(dates.lastDate)}</strong></div><div class="fact"><span>Exam date</span><strong>${formatDate(dates.examDate)}</strong></div></div><div class="job-actions"><a class="apply-link" href="${escapeAttr(applyUrl)}" target="_blank" rel="noopener noreferrer" aria-label="Apply for ${escapeAttr(job.title || 'this job')} on the official website">Official apply ↗</a><button class="applied-toggle" type="button" aria-pressed="${isApplied}" data-toggle-applied="${escapeAttr(id)}">${isApplied ? '✓ Applied' : 'Mark applied'}</button></div></article>`;
  }
  function renderJobs() {
    renderFilters();
    const filtered = jobs.filter((job) => matchesFilter(job, activeFilter) && (!searchTerm || `${job.title || ''} ${job.org || ''} ${job.location || ''} ${job.eligibility?.qualification || ''} ${job.source || ''}`.toLowerCase().includes(searchTerm)));
    $('#jobsGrid').innerHTML = filtered.map(jobCard).join(''); $('#emptyState').hidden = filtered.length > 0;
    $('#resultsSummary').innerHTML = `Showing <strong>${filtered.length}</strong> of <strong>${jobs.length}</strong> opportunities${searchTerm ? ` for “${escapeHTML(searchTerm)}”` : ''}`;
  }
  function renderApplied() {
    const savedJobs = jobs.filter((job, index) => applied.has(String(job.id ?? job.title ?? index)));
    $('#appliedCount').textContent = String(savedJobs.length);
    $('#appliedGrid').innerHTML = savedJobs.length ? savedJobs.map((job) => `<article class="applied-card"><span class="org-mark" aria-hidden="true">${escapeHTML(String(job.source || job.org || 'JOB').slice(0, 5).toUpperCase())}</span><div class="applied-card-info"><strong>${escapeHTML(job.title || 'Government opportunity')}</strong><span>${escapeHTML(job.org || '')} · ${escapeHTML(job.location || '')}</span></div><button class="remove-applied" type="button" data-toggle-applied="${escapeAttr(String(job.id ?? job.title))}" aria-label="Remove ${escapeAttr(job.title || 'job')} from applied jobs">×</button></article>`).join('') : `<div class="applied-empty"><span aria-hidden="true">✳</span><span>Mark an opportunity as applied to keep it in this list.</span></div>`;
  }
  function renderOfficialSites() { $('#officialGrid').innerHTML = officialSites.map(([name, tag, url]) => `<a class="official-card" href="${escapeAttr(url)}" target="_blank" rel="noopener noreferrer"><span class="official-icon" aria-hidden="true">${escapeHTML(tag)}</span><span class="official-name"><strong>${escapeHTML(name)}</strong><span>${escapeHTML(url.replace(/^https:\/\//, ''))}</span></span><span class="external-arrow" aria-hidden="true">↗</span></a>`).join(''); }
  function persistApplied() { localStorage.setItem(appliedKey, JSON.stringify([...applied])); }
  document.addEventListener('click', (event) => {
    const filter = event.target.closest('[data-filter]'); if (filter) { activeFilter = filter.dataset.filter; renderJobs(); return; }
    const appliedButton = event.target.closest('[data-toggle-applied]'); if (appliedButton) { const id = appliedButton.dataset.toggleApplied; const job = jobs.find((item, index) => String(item.id ?? item.title ?? index) === id); if (applied.has(id)) { applied.delete(id); showToast(`${job?.title || 'Job'} removed from applied jobs.`); } else { applied.add(id); showToast(`${job?.title || 'Job'} marked as applied.`); } persistApplied(); renderJobs(); renderApplied(); }
    if (event.target.closest('#retryLoad')) location.reload();
  });
  function resetFilters() { activeFilter = 'all'; searchTerm = ''; $('#jobSearch').value = ''; $('#clearSearch').hidden = true; renderJobs(); }
  $('#resetFilters').addEventListener('click', resetFilters); $('#emptyReset').addEventListener('click', resetFilters);
  const searchInput = $('#jobSearch'); const clearSearch = $('#clearSearch');
  searchInput.addEventListener('input', () => { searchTerm = searchInput.value.trim().toLowerCase(); clearSearch.hidden = !searchInput.value; renderJobs(); });
  clearSearch.addEventListener('click', () => { searchInput.value = ''; searchTerm = ''; clearSearch.hidden = true; searchInput.focus(); renderJobs(); });
  $('#searchForm').addEventListener('submit', (event) => { event.preventDefault(); searchTerm = searchInput.value.trim().toLowerCase(); $('#jobs').scrollIntoView({ behavior: 'smooth' }); renderJobs(); });
  $('#year').textContent = String(new Date().getFullYear());

  fetch('data/jobs.json').then((response) => { if (!response.ok) throw new Error(`HTTP ${response.status}`); return response.json(); }).then((data) => {
    if (!Array.isArray(data.jobs)) throw new Error('The jobs list is missing.');
    jobs = data.jobs; renderStats(); renderJobs(); renderApplied(); renderOfficialSites();
    const heroSvg = $('.mascot'); const aboutSvg = $('.about-owl svg'); if (heroSvg && aboutSvg) aboutSvg.replaceWith(heroSvg.cloneNode(true));
  }).catch((error) => {
    console.error('Could not load job listings:', error);
    $('#jobsGrid').innerHTML = '<div class="empty-state"><span class="empty-icon" aria-hidden="true">!</span><h3>We couldn’t load the listings</h3><p>Please refresh the page in a moment. If the problem continues, check back later.</p><button class="button-secondary" id="retryLoad" type="button">Try again</button></div>';
    $('#resultsSummary').textContent = 'Job listings are temporarily unavailable.'; $('#stats').innerHTML = '<div class="stat"><strong>—</strong><span>Listings unavailable</span></div>'; renderOfficialSites(); renderApplied();
  });
})();
