import { html, nothing } from './lit.js';
import { airedSeasons, facts, failed, icon, image, ownershipButton, poster, posterRow, row, stage, waiting, watchButtons, watchedButton, watchlistButton, year } from './parts.js';

function seasonList(app, item) {
  const seen = app.flagsOf(item).seasons || [];
  const aired = airedSeasons(item);
  const change = (number, checked) => {
    const seasons = checked ? [...seen, number] : seen.filter(n => n !== number);
    app.setFlags(item, { seasons, watched: aired.length > 0 && aired.every(n => seasons.includes(n)) });
  };
  return html`<section><h2>Staffeln</h2><div class="card list">${item.seasons.map(season => html`<label>
    <input type="checkbox" .checked=${seen.includes(season.number)} ?disabled=${!aired.includes(season.number)} @change=${e => change(season.number, e.target.checked)}>
    <span>${season.name || `Staffel ${season.number}`}</span>
    <span class="sub">${[season.episodes ? `${season.episodes} ${season.episodes === 1 ? 'Folge' : 'Folgen'}` : '', aired.includes(season.number) ? year(season) : 'noch nicht erschienen'].filter(Boolean).join(' · ')}</span>
  </label>`)}</div></section>`;
}

function collection(app, item) {
  const { name, parts } = item.collection;
  const position = parts.findIndex(part => part.id === item.id) + 1;
  return row(`${name}${position ? ` · Teil ${position} von ${parts.length}` : ''}`,
    parts.map(part => part.id === item.id ? html`<div class="current">${poster(app, part, 'Dieser Film')}</div>` : poster(app, part)));
}

export function titleView(app) {
  const entry = app.store[app.path] || {};
  const item = entry.value;
  if (!item) return entry.error ? failed(() => { app.load(app.path, `item${app.path}`); app.requestUpdate(); }) : waiting();
  const long = item.overview.length > 280;
  return html`${stage(item, html`
      ${item.poster_path ? html`<img class="cover" src=${image(item.poster_path, 'w342')} alt="">` : nothing}
      <div class="words"><h1>${item.title}</h1><p class="facts">${facts(item)}</p>
        <div class="actions">${watchButtons(app, item)}
          ${item.trailer ? html`<button class="button" @click=${() => { app.trailer = item.trailer; app.requestUpdate(); }}>${icon('movie-play-outline')}Trailer</button>` : nothing}</div>
        <div class="actions">${watchlistButton(app, item)}${watchedButton(app, item)}${ownershipButton(app, item)}</div></div>`)}
    <section class="overview">
      <p id="overview" class=${long && !entry.open ? 'clamp' : ''}>${item.overview || 'Keine Beschreibung verfügbar.'}</p>
      ${long ? html`<button class="link" aria-expanded=${entry.open ? 'true' : 'false'} aria-controls="overview" @click=${() => { entry.open = !entry.open; app.requestUpdate(); }}>${entry.open ? 'Weniger' : 'Mehr'}</button>` : nothing}
    </section>
    ${item.collection?.parts.length ? collection(app, item) : nothing}
    ${item.seasons.length ? seasonList(app, item) : nothing}
    ${item.cast.length ? row('Besetzung', item.cast.map(person => html`<div class="person">
      ${person.profile_path ? html`<img src=${image(person.profile_path, 'w185')} alt="" loading="lazy">` : html`<span class="noart">${icon('account')}</span>`}
      <span class="name">${person.name}</span><span class="sub">${person.character}</span></div>`)) : nothing}
    ${item.related.length ? posterRow(app, 'Ähnliche Titel', item.related) : nothing}`;
}
