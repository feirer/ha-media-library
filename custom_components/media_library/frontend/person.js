import { t } from './i18n.js';
import { html, nothing } from './lit.js';
import { grid, viewSwitch } from './cover.js';
import { types, about, chips, failed, icon, image, longDate, message, waiting } from './parts.js';

const PAGE = 24;

/** Full years between two ISO dates. */
export const age = (from, to) => to.slice(0, 4) - from.slice(0, 4) - (to.slice(5) < from.slice(5) ? 1 : 0);

export function lifeFacts({ birthday, deathday, place_of_birth: place }, today) {
  const years = birthday ? ` (${t('{0} Jahre', age(birthday, deathday || today)).replace(' ', '\u00a0')})` : '';
  return [
    [t('Geboren'), birthday && `${longDate(birthday)}${deathday ? '' : years}`],
    [t('Gestorben'), deathday && `${longDate(deathday)}${years}`],
    [t('Geburtsort'), place],
  ];
}

/** Titles arrive with the best known ones first. */
export function selectTitles(titles, { type = 'all', sort = 'known' }) {
  const shown = titles.filter(item => type === 'all' || item.media_type === type);
  return sort === 'newest' ? shown.sort((a, b) => (b.date || '').localeCompare(a.date || '')) : shown;
}

const visible = entry => selectTitles(entry.value.titles, entry).slice(0, entry.count || PAGE);

export async function loadPerson(app) {
  const { path } = app;
  await app.load(path, path.slice(1));
  if (app.store[path].value) app.annotate(visible(app.store[path]));
}

export function personView(app) {
  const entry = app.store[app.path] || {};
  const person = entry.value;
  if (!person) return entry.error ? failed(() => { loadPerson(app); app.requestUpdate(); }) : waiting();
  const set = change => { Object.assign(entry, change); app.annotate(visible(entry)); app.requestUpdate(); };
  const shown = visible(entry);
  const total = selectTitles(person.titles, entry).length;
  return html`<div class="stage"><div class="onstage top">
      ${person.profile_path ? html`<img class="cover" src=${image(person.profile_path, 'h632')} alt="">` : html`<span class="cover noart">${icon('account')}</span>`}
      <div class="words"><h1>${person.name}</h1>
        ${about(app, entry, person.biography || t('Keine Biografie verfügbar.'), lifeFacts(person, new Date().toISOString().slice(0, 10)))}</div></div></div>
    <section><h2>${t('Filme und Serien')}</h2>
      ${person.titles.length ? html`<div class="filters">
        ${chips(t('Art'), types(), entry.type || 'all', type => set({ type, count: PAGE }))}
        ${chips(t('Sortierung'), [['known', t('Bekannteste')], ['newest', t('Neueste')]], entry.sort || 'known', sort => set({ sort, count: PAGE }))}${viewSwitch(app)}</div>` : nothing}
      ${shown.length ? grid(app, shown) : message(t('Keine Titel gefunden.'))}
      ${total > shown.length ? html`<div class="message"><button class="button" @click=${() => set({ count: shown.length + PAGE })}>${t('Mehr anzeigen')}</button></div>` : nothing}
    </section>`;
}
