import { historyView } from './history.js';
import { locale, t } from './i18n.js';
import { html, nothing } from './lit.js';
import { grid, viewSwitch } from './cover.js';
import { BASE, types, chip, chips, failed, icon, message, ratings, waiting } from './parts.js';

const parts = () => ({
  watchlist: { label: t('Merkliste'), has: f => f.watchlist, empty: t('Deine Merkliste ist leer.') },
  watched: { label: t('Gesehen'), has: f => f.watched || f.seasons?.length, empty: t('Du hast noch nichts als gesehen markiert.') },
  ownership: { label: t('Besitz'), has: f => f.ownership?.length, empty: t('Du hast noch nichts als Besitz eingetragen.') },
});

/** Titles of one part of the library, newest entry first. */
export function select(items, part, { type, streamable, sort, rating = 'all' }, flagsOf) {
  const { has } = parts()[part];
  // Only the watched part has ratings; "none" are the titles still to rate.
  const rated = flags => part !== 'watched' || rating === 'all' || (rating === 'none' ? flags.watched && !flags.rating : flags.rating === rating);
  return items
    .filter(item => has(flagsOf(item)) && (type === 'all' || item.media_type === type) && (!streamable || item.services?.length) && rated(flagsOf(item)))
    .sort((a, b) => (sort === 'added' && (flagsOf(b)[`${part}_at`] || '').localeCompare(flagsOf(a)[`${part}_at`] || '')) || a.title.localeCompare(b.title, locale()));
}

export function libraryView(app, _view, id) {
  const all = parts();
  const history = id === 'history' && app.config.history;
  const part = history ? id : all[id] ? id : 'watchlist';
  const { value, error } = app.store.items || {};
  if (!value) return error ? failed(() => app.load('items', 'items')) : waiting();
  const flagsOf = item => app.flagsOf(item);
  const state = app.library;
  const set = change => { Object.assign(state, change); app.requestUpdate(); };
  const shown = history ? [] : select(value.items, part, state, flagsOf);
  const seen = part === 'watchlist' && !app.screen ? shown.filter(item => flagsOf(item).watched) : [];
  return html`<h1 class="hidden">${t('Bibliothek')}</h1>
    <nav class="segments" aria-label=${t('Bibliothek')}>${Object.entries(all).map(([name, { label, has }]) => html`
      <a href="${BASE}/library/${name}" aria-current=${name === part ? 'page' : nothing}>${label} <span>${value.items.filter(i => has(flagsOf(i))).length}</span></a>`)}
      ${app.config.history ? html`<a href="${BASE}/library/history" aria-current=${history ? 'page' : nothing}>${t('Verlauf')}</a>` : nothing}</nav>
    ${history ? historyView(app) : html`<div class="filters">${chips(t('Art'), types(), state.type, type => set({ type }))}
      ${chip(t('Jetzt streambar'), state.streamable, streamable => set({ streamable }))}
      ${part === 'watched' ? html`<select class="chip" aria-label=${t('Deine Bewertung')} @change=${e => set({ rating: e.target.value })}>
        ${[['all', t('Jede Bewertung')], ...ratings().reverse(), ['none', t('Noch nicht bewertet')]].map(([id, label]) => html`<option value=${id} ?selected=${state.rating === id}>${label}</option>`)}</select>` : nothing}
      <select class="chip" aria-label=${t('Sortierung')} @change=${e => set({ sort: e.target.value })}>
        <option value="added" ?selected=${state.sort === 'added'}>${t('Zuletzt hinzugefügt')}</option><option value="title" ?selected=${state.sort === 'title'}>${t('Titel')}</option></select>
      ${seen.length ? html`<button class="chip" @click=${() => app.change(seen, { watchlist: false }, t('Gesehene Titel von der Merkliste entfernt: {0}', seen.length))}>${icon('broom')}${t('Gesehene entfernen ({0})', seen.length)}</button>` : nothing}${viewSwitch(app)}</div>
    ${shown.length ? grid(app, shown, { list: part }) : message(value.items.some(i => all[part].has(flagsOf(i))) ? t('Kein Titel passt zu diesen Filtern.') : all[part].empty)}`}`;
}
