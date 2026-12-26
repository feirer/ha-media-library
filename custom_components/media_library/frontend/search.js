import { t } from './i18n.js';
import { html, nothing } from './lit.js';
import { types, chip, chips, failed, grid, icon, message, waiting } from './parts.js';

async function run(app) {
  const state = app.search;
  const q = state.q.trim();
  const token = state.token = {};
  Object.assign(state, { error: false, results: null, loading: q.length > 1 });
  app.requestUpdate();
  if (q.length < 2) return;
  try {
    const { results } = await app.api(`search?q=${encodeURIComponent(q)}`);
    if (state.token !== token) return;
    state.results = results;
    app.annotate(results);
  } catch {
    if (state.token !== token) return;
    state.error = true;
  }
  state.loading = false;
  app.requestUpdate();
}

function type(app, value) {
  app.search.q = value;
  clearTimeout(app.search.timer);
  app.search.timer = setTimeout(() => run(app), 400);
}

export function searchView(app) {
  const state = app.search;
  const set = change => { Object.assign(state, change); app.requestUpdate(); };
  const shown = (state.results || []).filter(item => (state.type === 'all' || item.media_type === state.type) && !(state.hideWatched && app.flagsOf(item).watched));
  let content = message(t('Suche nach Filmen und Serien, auch außerhalb deiner Dienste.'));
  if (state.error) content = failed(() => run(app));
  else if (state.loading) content = waiting();
  else if (state.results) content = shown.length ? grid(app, shown) : message(state.results.length ? t('Kein Treffer passt zu diesen Filtern.') : t('Keine Treffer.'));
  return html`<h1 class="hidden">${t('Suche')}</h1>
    <div class="searchbox">${icon('magnify')}<input data-focus type="search" placeholder=${t('Titel suchen')} aria-label=${t('Filme und Serien suchen')} enterkeyhint="search" .value=${state.q}
      @input=${e => type(app, e.target.value)} @keydown=${e => { if (e.key === 'Enter') { clearTimeout(state.timer); run(app); } }}></div>
    ${state.results?.length ? html`<div class="filters">${chips(t('Art'), types(), state.type, value => set({ type: value }))}${chip(t('Ungesehen'), state.hideWatched, hideWatched => set({ hideWatched }))}</div>` : nothing}
    ${content}`;
}
