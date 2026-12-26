import { locale, t } from './i18n.js';
import { html, nothing } from './lit.js';

const IMAGES = 'https://image.tmdb.org/t/p';
const ownerships = () => [['blu_ray', 'Blu-ray'], ['amazon_digital', t('Digital bei Amazon')], ['other', t('Sonstiges')]];

export const keyOf = item => `${item.media_type}:${item.id}`;
export const BASE = '/film-serien';
export const hrefOf = item => `${BASE}/${item.media_type}/${item.id}`;
export const image = (path, size) => `${IMAGES}/${size}${path}`;
export const icon = name => html`<ha-icon icon="mdi:${name}" aria-hidden="true"></ha-icon>`;
export const year = item => (item.date || '').slice(0, 4);
export const ownedAs = flags => ownerships().filter(([id]) => flags.ownership?.includes(id)).map(([, label]) => label);

export function facts(item) {
  const runtime = item.runtime ? (item.runtime >= 60 ? `${Math.floor(item.runtime / 60)} h ${item.runtime % 60} min` : `${item.runtime} min`) : '';
  return [
    item.media_type === 'tv' ? t('Serie') : t('Film'), year(item), runtime, (item.genres || []).slice(0, 2).join(', '),
    item.vote_average ? `★\u00a0${item.vote_average.toLocaleString(locale(), { minimumFractionDigits: 1, maximumFractionDigits: 1 })}` : '',
  ].filter(Boolean).join(' · ');
}

export function poster(app, item, note) {
  const flags = app.flagsOf(item);
  const services = app.servicesOf(item).map(name => app.labelOf(name));
  return html`<a class="poster" href=${hrefOf(item)}>
    <span class="art">${item.poster_path
      ? html`<img src=${image(item.poster_path, 'w342')} alt="" loading="lazy">`
      : html`<span class="noart">${icon(item.media_type === 'tv' ? 'television-classic' : 'movie-open-outline')}</span>`}
      ${flags.watched ? html`<span class="badge" role="img" aria-label=${t('Gesehen')}>${icon('check')}</span>`
        : flags.watchlist ? html`<span class="badge" role="img" aria-label=${t('Auf der Merkliste')}>${icon('bookmark')}</span>` : nothing}
    </span>
    <span class="name">${item.title}</span>
    <span class="sub ${note ? 'note' : ''}">${note || services.join(', ') || ownedAs(flags).join(', ') || year(item) || '\u00a0'}</span>
  </a>`;
}

export const longDate = date => new Date(date).toLocaleDateString(locale(), { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });

/** Readable text with its key facts beside it; long text starts shortened. */
export function about(app, entry, text, details) {
  const long = text.length > 400;
  return html`<div class="about">
    <div><p id="about" class="prose ${long && !entry.open ? 'clamp' : ''}">${text.trim().replace(/\s*\n\s*/g, '\n\n')}</p>
      ${long ? html`<button class="link" aria-expanded=${entry.open ? 'true' : 'false'} aria-controls="about" @click=${() => { entry.open = !entry.open; app.requestUpdate(); }}>${entry.open ? t('Weniger') : t('Mehr lesen')}${icon(entry.open ? 'chevron-up' : 'chevron-down')}</button>` : nothing}</div>
    <dl>${details.filter(([, value]) => value).map(([label, value]) => html`<div><dt>${label}</dt><dd>${value}</dd></div>`)}</dl></div>`;
}

export const grid = (app, items, note) => html`<div class="grid">${items.map(item => poster(app, item, note?.(item)))}</div>`;

function scrollRow(event, direction) {
  const list = event.currentTarget.closest('section').querySelector('.row');
  list.scrollBy({ left: direction * list.clientWidth * 0.9, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
}

export const row = (title, content) => html`<section>
  <div class="rowhead"><h2>${title}</h2>
    <button class="round arrow" aria-label=${t('Zurückblättern')} @click=${e => scrollRow(e, -1)}>${icon('chevron-left')}</button>
    <button class="round arrow" aria-label=${t('Weiterblättern')} @click=${e => scrollRow(e, 1)}>${icon('chevron-right')}</button></div>
  <div class="row">${content}</div></section>`;

export const posterRow = (app, title, items, note) => row(title, items.map(item => poster(app, item, note?.(item))));

/** Large picture with content on it; without a picture it is a plain card. */
export const stage = (item, content) => html`<div class="stage ${item.backdrop_path ? 'picture' : ''}">
  ${item.backdrop_path ? html`<img class="backdrop" src=${image(item.backdrop_path, 'w1280')} alt="">` : nothing}
  <div class="onstage">${content}</div></div>`;

/** Buttons that open the title's service on the chosen TV or in the browser; compact shows only the first service. */
export function watchButtons(app, item, compact) {
  const services = app.config.services.filter(service => app.servicesOf(item).includes(service.name));
  const owned = ownedAs(app.flagsOf(item));
  const tv = app.target;
  // The card has no room for it; on a disc of your own it only starts the scene.
  const movieNight = service => tv?.movie_night && app.isOn(tv) && (!compact || app.screen)
    ? html`<button class="button" @click=${() => app.movieNight(tv, service)}>${icon('sofa')}${t('Filmabend')}</button>` : nothing;
  if (!services.length) return owned.length
    ? html`<span class="hint">${t('In deinem Besitz: {0}', owned.join(', '))}</span>${movieNight()}`
    : html`<span class="hint">${t('Derzeit bei keinem deiner Dienste')}</span>`;
  const names = list => list.map(service => service.label).join(', ');
  const openable = tv ? services.filter(service => app.canOpen(service, tv)).slice(0, compact ? 1 : undefined) : [];
  const others = compact && openable.length ? [] : services.filter(service => !openable.includes(service) && !(tv && app.canOpen(service, tv)));
  let buttons;
  if (!tv) buttons = item.watch_link && !app.screen
    ? html`<a class="button main" href=${item.watch_link} target="_blank" rel="noopener">${icon('open-in-new')}${t('{0} im Browser', names(services))}</a>`
    : html`<span class="hint">${names(services)}</span>`;
  else if (openable.length && !app.isOn(tv)) buttons = html`<button class="button main" @click=${() => app.wake(tv)}>${icon('television')}${t('{0} einschalten', tv.name)}</button>`;
  else buttons = html`${openable.map((service, i) => html`<button class="button ${i ? '' : 'main'}" @click=${() => app.launch(service, tv)}>${icon('play')}${app.screen ? t('{0} öffnen', service.label) : `${service.label} · ${tv.name}`}</button>`)}
    ${others.length ? html`<span class="hint">${names(others)}</span>` : nothing}`;
  return html`${buttons}${openable.length ? movieNight(openable[0]) : nothing}${app.config.tvs.length && !compact && !app.screen ? html`<select class="button" aria-label=${t('Öffnen auf')} @change=${e => app.setTarget(e.target.value)}>
    ${app.config.tvs.map(t => html`<option value=${t.entity_id} ?selected=${t === tv}>${t.name}</option>`)}
    <option value="browser" ?selected=${!tv}>Browser</option></select>` : nothing}`;
}

const toggle = (pressed, on, off, label, click) => html`<button class="button" aria-pressed=${pressed ? 'true' : 'false'} @click=${click}>${icon(pressed ? on : off)}${label}</button>`;

export const watchlistButton = (app, item) => {
  const { watchlist } = app.flagsOf(item);
  return toggle(watchlist, 'bookmark', 'bookmark-outline', watchlist ? t('Gemerkt') : t('Merken'), () => app.setFlags(item, { watchlist: !watchlist }));
};

export const airedSeasons = item => {
  const today = new Date().toISOString().slice(0, 10);
  return (item.seasons || []).filter(season => season.date && season.date <= today).map(season => season.number);
};

export const watchedButton = (app, item) => {
  const { watched } = app.flagsOf(item);
  return toggle(watched, 'eye-check', 'eye-outline', t('Gesehen'), () => app.setFlags(item, {
    watched: !watched, ...(item.seasons?.length ? { seasons: watched ? [] : airedSeasons(item) } : {}),
  }));
};

export function ownershipButton(app, item) {
  const owned = app.flagsOf(item).ownership || [];
  return html`<details class="menu"><summary class="button" aria-label=${t('Besitz')}>${icon(owned.length ? 'disc' : 'plus')}${ownedAs({ ownership: owned }).join(', ') || t('Besitz')}</summary>
    <div class="options">${ownerships().map(([id, label]) => html`<label><input type="checkbox" .checked=${owned.includes(id)}
      @change=${e => app.setFlags(item, { ownership: e.target.checked ? [...owned, id] : owned.filter(o => o !== id) })}>${label}</label>`)}</div></details>`;
}

export const chips = (label, options, current, change) => html`<div class="chips" role="group" aria-label=${label}>
  ${options.map(([value, text]) => html`<button class="chip" aria-pressed=${value === current ? 'true' : 'false'} @click=${() => change(value)}>${text}</button>`)}</div>`;
export const chip = (text, pressed, change) => html`<button class="chip" aria-pressed=${pressed ? 'true' : 'false'} @click=${() => change(!pressed)}>${text}</button>`;
export const types = () => [['all', t('Alle')], ['movie', t('Filme')], ['tv', t('Serien')]];

export const waiting = () => html`<div class="grid" role="status" aria-label=${t('Wird geladen')}>${Array.from({ length: 12 }, () => html`<span class="poster"><span class="art"></span></span>`)}</div>`;
export const message = (text, retry) => html`<div class="message" role="status"><p>${text}</p>${retry ? html`<button class="button" @click=${retry}>${t('Erneut versuchen')}</button>` : nothing}</div>`;
export const failed = retry => message(t('Das konnte nicht geladen werden. Prüfe die Verbindung und den TMDB-Schlüssel.'), retry);
