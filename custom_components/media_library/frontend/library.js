import { html, nothing } from './lit.js';
import { TYPES, chip, chips, failed, grid, message, ownedAs, waiting } from './parts.js';

const PARTS = {
  watchlist: { label: 'Merkliste', has: f => f.watchlist, empty: 'Deine Merkliste ist leer.' },
  watched: { label: 'Gesehen', has: f => f.watched || f.seasons?.length, empty: 'Du hast noch nichts als gesehen markiert.' },
  ownership: { label: 'Besitz', has: f => f.ownership?.length, empty: 'Du hast noch nichts als Besitz eingetragen.' },
};

/** Titles of one part of the library, newest entry first. */
export function select(items, part, { type, streamable, sort }, flagsOf) {
  return items
    .filter(item => PARTS[part].has(flagsOf(item)) && (type === 'all' || item.media_type === type) && (!streamable || item.services?.length))
    .sort((a, b) => (sort === 'added' && (flagsOf(b)[`${part}_at`] || '').localeCompare(flagsOf(a)[`${part}_at`] || '')) || a.title.localeCompare(b.title, 'de'));
}

export function libraryView(app, _view, id) {
  const part = PARTS[id] ? id : 'watchlist';
  const { value, error } = app.store.items || {};
  if (!value) return error ? failed(() => app.load('items', 'items')) : waiting();
  const flagsOf = item => app.flagsOf(item);
  const state = app.library;
  const set = change => { Object.assign(state, change); app.requestUpdate(); };
  const shown = select(value.items, part, state, flagsOf);
  const note = item => {
    const flags = flagsOf(item);
    if (part === 'ownership') return ownedAs(flags).join(', ');
    if (part === 'watched' && !flags.watched) return `${flags.seasons.length} ${flags.seasons.length === 1 ? 'Staffel' : 'Staffeln'} gesehen`;
    return '';
  };
  return html`<h1 class="hidden">Bibliothek</h1>
    <nav class="segments" aria-label="Bibliothek">${Object.entries(PARTS).map(([name, { label, has }]) => html`
      <a href="/media-library/library/${name}" aria-current=${name === part ? 'page' : nothing}>${label} <span>${value.items.filter(i => has(flagsOf(i))).length}</span></a>`)}</nav>
    <div class="filters">${chips('Art', TYPES, state.type, type => set({ type }))}
      ${chip('Jetzt streambar', state.streamable, streamable => set({ streamable }))}
      <select class="chip" aria-label="Sortierung" @change=${e => set({ sort: e.target.value })}>
        <option value="added" ?selected=${state.sort === 'added'}>Zuletzt hinzugefügt</option><option value="title" ?selected=${state.sort === 'title'}>Titel</option></select></div>
    ${shown.length ? grid(app, shown, note) : message(value.items.some(i => PARTS[part].has(flagsOf(i))) ? 'Kein Titel passt zu diesen Filtern.' : PARTS[part].empty)}`;
}
