import { progressOf } from './history.js';
import { cover, coverRow } from './cover.js';
import { t } from './i18n.js';
import { html, nothing } from './lit.js';
import { BASE, about, airedSeasons, elsewhere, facts, failed, icon, image, longDate, notifyButton, ownershipButton, pricesOf, ratingButtons, row, seasonOwnedAs, seasonOwnershipButton, setWatched, stage, waiting, watchButtons, watchedButton, watchedOn, watchlistButton, year } from './parts.js';

function seasonList(app, item) {
  const seen = app.flagsOf(item).seasons || [];
  const aired = airedSeasons(item);
  const change = (number, checked) => {
    const seasons = checked ? [...seen, number] : seen.filter(n => n !== number);
    setWatched(app, item, { seasons, watched: aired.length > 0 && aired.every(n => seasons.includes(n)) });
  };
  const name = `seasons/${item.id}`;
  if (!app.store[name]) app.load(name, name);
  const offers = app.store[name].value || {};
  // Some services are only known for the series as a whole.
  const unclear = Object.keys(offers).length ? item.services.filter(service => !Object.values(offers).some(({ services }) => services.includes(service))) : [];
  const where = number => {
    const owned = seasonOwnedAs(app.flagsOf(item), number);
    if (owned.length) return t('In deinem Besitz: {0}', owned.join(', '));
    if (!offers[number]) return '';
    const { services } = offers[number];
    if (services.length) return t('Bei {0}', services.map(service => app.labelOf(service)).join(', '));
    const others = elsewhere(offers[number], pricesOf(app, item).seasons[number]);
    if (unclear.length) return others;
    return `${t('Bei keinem deiner Dienste')} · ${others || t('Auch sonst nirgends verfügbar')}`;
  };
  return html`<section><h2>${t('Staffeln')}</h2><div class="card list">${item.seasons.map(season => html`<div class="season"><p>${season.name || t('Staffel {0}', season.number)}
    <span class="sub">${[season.episodes ? season.episodes === 1 ? t('{0} Folge', 1) : t('{0} Folgen', season.episodes) : '', aired.includes(season.number) ? year(season) : t('noch nicht erschienen')].filter(Boolean).join(' · ')}</span>
    <span class="where sub">${where(season.number)}</span></p>
    ${aired.includes(season.number) ? html`<button class="button" aria-pressed=${seen.includes(season.number) ? 'true' : 'false'} aria-label=${t('Staffel {0} gesehen', season.number)}
      @click=${() => change(season.number, !seen.includes(season.number))}>${icon(seen.includes(season.number) ? 'eye-check' : 'eye-outline')}<span>${t('Gesehen')}</span></button>
      ${seasonOwnershipButton(app, item, season, aired)}` : nothing}</div>`)}</div>
    ${unclear.length ? html`<p class="sub note">${t('Läuft auch bei {0}, aber welche Staffeln, ist nicht bekannt.', unclear.map(service => app.labelOf(service)).join(', '))}</p>` : nothing}</section>`;
}

function collection(app, item) {
  const { name, parts } = item.collection;
  const position = parts.findIndex(part => part.id === item.id) + 1;
  return row(position ? t('{0} · Teil {1} von {2}', name, position, parts.length) : name,
    parts.map(part => part.id === item.id ? html`<div class="current">${cover(app, part, { note: t('Dieser Film') })}</div>` : cover(app, part)));
}

function tip(app, item) {
  const { tip: given, watchlist } = app.flagsOf(item);
  return given ? html`<section><h2>${given.from ? t('Tipp von {0}', given.from) : t('Tipp für dich')}</h2>
    <div class="card tip"><p>${given.text}${given.at ? html`<br><span class="sub">${longDate(given.at)}</span>` : nothing}</p>
      ${watchlist ? nothing : html`<button class="button" @click=${() => app.setFlags(item, { watchlist: true })}>${icon('bookmark-outline')}${t('Merken')}</button>`}
      <button class="button" @click=${() => app.change([item], { tip: null }, t('Tipp entfernt'))}>${t('Kein Interesse')}</button></div></section>` : nothing;
}

const titleDetails = item => [
  [item.media_type === 'tv' ? t('Idee') : t('Regie'), item.makers.join(', ')],
  [item.media_type === 'tv' ? t('Erstausstrahlung') : t('Erschienen'), item.date && longDate(item.date)],
  [t('Genres'), item.genres.join(', ')],
  [t('Originaltitel'), item.original_title !== item.title && item.original_title],
];

export function titleView(app) {
  const entry = app.store[app.path] || {};
  const item = entry.value;
  if (!item) return entry.error ? failed(() => { app.load(app.path, `item${app.path}`); app.requestUpdate(); }) : waiting();
  return html`${stage(item, html`
      ${item.poster_path ? html`<img class="cover" src=${image(item.poster_path, 'w342')} alt="">` : nothing}
      <div class="words"><h1>${item.title}</h1><p class="facts">${facts(item)}</p>${progressOf(app, item)}
        <div class="actions">${watchButtons(app, item)}
          ${item.trailer && (!app.screen || app.target?.platform === 'androidtv_remote') ? html`<button class="button" @click=${() => app.playTrailer(item.trailer)}>${icon('movie-play-outline')}Trailer</button>` : nothing}</div>
        ${item.media_type === 'movie' && !item.offers.services.length && !app.flagsOf(item).ownership?.length ? html`<p class="facts">${elsewhere(item.offers, pricesOf(app, item).title) || t('Auch sonst nirgends verfügbar')}</p>` : nothing}
        <div class="actions">${watchlistButton(app, item)}${watchedButton(app, item)}${ownershipButton(app, item)}${notifyButton(app, item)}</div>${watchedOn(app, item)}${ratingButtons(app, item)}</div>`)}
    ${tip(app, item)}
    <section><h2>${t('Handlung')}</h2>${about(app, entry, item.overview || t('Keine Beschreibung verfügbar.'), titleDetails(item))}</section>
    ${item.collection?.parts.length ? collection(app, item) : nothing}
    ${item.seasons.length ? seasonList(app, item) : nothing}
    ${item.cast.length ? row(t('Besetzung'), item.cast.map(person => html`<a class="person" href="${BASE}/person/${person.id}">
      ${person.profile_path ? html`<img src=${image(person.profile_path, 'w185')} alt="" loading="lazy">` : html`<span class="noart">${icon('account')}</span>`}
      <span class="name">${person.name}</span><span class="sub">${person.character}</span></a>`)) : nothing}
    ${item.related.length ? coverRow(app, t('Ähnliche Titel'), item.related) : nothing}`;
}
