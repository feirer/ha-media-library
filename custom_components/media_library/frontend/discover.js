import { locale, t } from './i18n.js';
import { html, nothing } from './lit.js';
import { grid, viewSwitch } from './cover.js';
import { types, chip, chips, failed, icon, keyOf, message, waiting } from './parts.js';

const RATINGS = ['6', '7', '8'];
const sorts = () => [['popular', t('Beliebteste')], ['newest', t('Neueste')], ['rating', t('Beste Bewertung')]];

export const newDiscover = () => ({ type: 'all', services: [], genre: '', period: '', min_rating: '', sort: 'popular', hideWatched: false, hideOwned: false, items: null });

/** Choices for the year filter as [value, label]; a value is "first-last". */
export function periods(year) {
  const recent = [0, 1, 2].map(n => [`${year - n}-${year - n}`, `${year - n}`]);
  const decades = [];
  for (let start = year - year % 10; start >= 1950; start -= 10) decades.push([`${start}-${start + 9}`, t('{0}er', start)]);
  return [...recent, ...decades];
}

export function discoverQuery(state, page) {
  const [from, to] = state.period.split('-');
  const params = { type: state.type, sort: state.sort, page, services: state.services.join(','), genre: state.genre, min_rating: state.min_rating, from: from && `${from}-01-01`, to: to && `${to}-12-31` };
  return new URLSearchParams(Object.entries(params).filter(([, value]) => value)).toString();
}

export async function loadDiscover(app, page = 1) {
  const state = app.discover;
  const run = state.run = {};
  Object.assign(state, { loading: true, error: false, ...(page === 1 ? { items: null } : {}) });
  app.requestUpdate();
  try {
    const { results, more } = await app.api(`discover?${discoverQuery(state, page)}`);
    if (state.run !== run) return;
    const known = new Set((state.items || []).map(keyOf));
    Object.assign(state, { items: [...(state.items || []), ...results.filter(item => !known.has(keyOf(item)))], page, more });
  } catch {
    if (state.run !== run) return;
    state.error = true;
  }
  state.loading = false;
  app.requestUpdate();
}

function filters(app) {
  const state = app.discover;
  const { genres, services } = app.config;
  const genresFor = type => type === 'all' ? [...new Set([...genres.movie, ...genres.tv])].sort((a, b) => a.localeCompare(b, locale())) : genres[type];
  const set = change => { Object.assign(state, change); loadDiscover(app); };
  const show = change => { Object.assign(state, change); app.requestUpdate(); };
  const select = (label, field, all, options) => html`<select class="chip" aria-label=${label} @change=${e => set({ [field]: e.target.value })}>
    ${all ? html`<option value="" ?selected=${!state[field]}>${all}</option>` : nothing}
    ${options.map(([value, text]) => html`<option value=${value} ?selected=${state[field] === value}>${text}</option>`)}</select>`;
  return html`<div class="filters">
    <div class="chips" role="group" aria-label=${t('Dienste')}>${services.map(({ name, label }) => chip(label, state.services.includes(name),
      on => set({ services: on ? [...state.services, name] : state.services.filter(s => s !== name) })))}</div>
    ${chips(t('Art'), types(), state.type, type => set({ type, genre: genresFor(type).includes(state.genre) ? state.genre : '' }))}
    ${select(t('Genre'), 'genre', t('Alle Genres'), genresFor(state.type).map(genre => [genre, genre]))}
    ${select(t('Jahr'), 'period', t('Alle Jahre'), periods(new Date().getFullYear()))}
    ${select(t('Bewertung'), 'min_rating', t('Jede Bewertung'), RATINGS.map(rating => [rating, t('ab {0}', rating)]))}
    ${select(t('Sortierung'), 'sort', '', sorts())}
    ${chip(t('Ungesehen'), state.hideWatched, hideWatched => show({ hideWatched }))}
    ${chip(t('Nicht im Besitz'), state.hideOwned, hideOwned => show({ hideOwned }))}</div>`;
}

export function discoverView(app) {
  const state = app.discover;
  const active = [state.services.length, state.type !== 'all', state.genre, state.period, state.min_rating, state.hideWatched, state.hideOwned].filter(Boolean).length;
  const items = (state.items || []).filter(item => {
    const flags = app.flagsOf(item);
    return !(state.hideWatched && flags.watched) && !(state.hideOwned && flags.ownership?.length);
  });
  let content;
  if (!state.items) content = state.error ? failed(() => loadDiscover(app)) : waiting();
  else content = html`${items.length ? grid(app, items) : message(state.more ? t('Hier ist nichts Neues für dich dabei.') : t('Kein Titel passt zu diesen Filtern.'))}
    ${state.error ? failed(() => loadDiscover(app, state.page + 1))
      : state.more ? html`<div class="message"><button class="button" data-more=${items.length ? state.page : nothing} ?disabled=${state.loading} @click=${() => loadDiscover(app, state.page + 1)}>${state.loading ? t('Wird geladen …') : t('Mehr laden')}</button></div>` : nothing}`;
  return html`<h1 class="hidden">${t('Entdecken')}</h1>
    <div class="top"><div class="wide">${filters(app)}</div>
    <button class="button slim" @click=${e => e.currentTarget.parentElement.nextElementSibling.showModal()}>${icon('tune-variant')}${t('Filter')}${active ? ` (${active})` : ''}</button>${viewSwitch(app)}</div>
    <dialog class="sheet" aria-label=${t('Filter')} @click=${e => { if (e.target === e.currentTarget) e.currentTarget.close(); }}>
      <div>${filters(app)}<form method="dialog"><button class="button main">${t('Fertig')}</button></form></div></dialog>
    ${content}`;
}
