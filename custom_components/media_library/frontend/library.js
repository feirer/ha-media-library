import { locale, t } from './i18n.js';
import { html, nothing } from './lit.js';
import { BASE, types, chip, chips, failed, grid, message, ownedAs, waiting } from './parts.js';

const parts = () => ({
  watchlist: { label: t('Merkliste'), has: f => f.watchlist, empty: t('Deine Merkliste ist leer.') },
  watched: { label: t('Gesehen'), has: f => f.watched || f.seasons?.length, empty: t('Du hast noch nichts als gesehen markiert.') },
  ownership: { label: t('Besitz'), has: f => f.ownership?.length, empty: t('Du hast noch nichts als Besitz eingetragen.') },
});

/** Titles of one part of the library, newest entry first. */
export function select(items, part, { type, streamable, sort }, flagsOf) {
  const { has } = parts()[part];
  return items
    .filter(item => has(flagsOf(item)) && (type === 'all' || item.media_type === type) && (!streamable || item.services?.length))
    .sort((a, b) => (sort === 'added' && (flagsOf(b)[`${part}_at`] || '').localeCompare(flagsOf(a)[`${part}_at`] || '')) || a.title.localeCompare(b.title, locale()));
}

export function libraryView(app, _view, id) {
  const all = parts();
  const part = all[id] ? id : 'watchlist';
  const { value, error } = app.store.items || {};
  if (!value) return error ? failed(() => app.load('items', 'items')) : waiting();
  const flagsOf = item => app.flagsOf(item);
  const state = app.library;
  const set = change => { Object.assign(state, change); app.requestUpdate(); };
  const shown = select(value.items, part, state, flagsOf);
  const note = item => {
    const flags = flagsOf(item);
    if (part === 'ownership') return ownedAs(flags).join(', ');
    if (part === 'watched' && !flags.watched) return flags.seasons.length === 1 ? t('{0} Staffel gesehen', 1) : t('{0} Staffeln gesehen', flags.seasons.length);
    return '';
  };
  return html`<h1 class="hidden">${t('Bibliothek')}</h1>
    <nav class="segments" aria-label=${t('Bibliothek')}>${Object.entries(all).map(([name, { label, has }]) => html`
      <a href="${BASE}/library/${name}" aria-current=${name === part ? 'page' : nothing}>${label} <span>${value.items.filter(i => has(flagsOf(i))).length}</span></a>`)}</nav>
    <div class="filters">${chips(t('Art'), types(), state.type, type => set({ type }))}
      ${chip(t('Jetzt streambar'), state.streamable, streamable => set({ streamable }))}
      <select class="chip" aria-label=${t('Sortierung')} @change=${e => set({ sort: e.target.value })}>
        <option value="added" ?selected=${state.sort === 'added'}>${t('Zuletzt hinzugefügt')}</option><option value="title" ?selected=${state.sort === 'title'}>${t('Titel')}</option></select></div>
    ${shown.length ? grid(app, shown, note) : message(value.items.some(i => all[part].has(flagsOf(i))) ? t('Kein Titel passt zu diesen Filtern.') : all[part].empty)}`;
}
