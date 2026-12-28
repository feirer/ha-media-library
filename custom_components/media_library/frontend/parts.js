import { locale, t } from './i18n.js';
import { html, nothing } from './lit.js';

const IMAGES = 'https://image.tmdb.org/t/p';
const ownerships = () => [['blu_ray', 'Blu-ray'], ['amazon_digital', t('Amazon Prime Video – digital gekauft')], ['other', t('Sonstiges')]];

export const keyOf = item => `${item.media_type}:${item.id}`;
export const BASE = '/film-serien';
export const hrefOf = item => `${BASE}/${item.media_type}/${item.id}`;
export const image = (path, size) => `${IMAGES}/${size}${path}`;
export const icon = name => html`<ha-icon icon="mdi:${name}" aria-hidden="true"></ha-icon>`;
export const year = item => (item.date || '').slice(0, 4);
/** How a title is owned; names the seasons if it is not the whole series. */
export const ownedAs = flags => ownerships().filter(([id]) => flags.ownership?.includes(id)).map(([id, label]) => {
  const seasons = flags.ownership_seasons?.[id];
  return seasons ? `${label} · ${seasons.length === 1 ? t('Staffel {0}', seasons[0]) : t('Staffeln: {0}', seasons.join(', '))}` : label;
});
const ownsSeason = (flags, id, number) => !!flags.ownership?.includes(id) && (flags.ownership_seasons?.[id]?.includes(number) ?? true);
export const seasonOwnedAs = (flags, number) => ownerships().filter(([id]) => ownsSeason(flags, id, number)).map(([, label]) => label);

/** Add or take away one season; what was the whole series becomes a list of its released seasons. */
export function ownSeason(flags, id, number, owned, aired) {
  const { ownership = [], ownership_seasons: all = {} } = flags;
  const { [id]: listed, ...others } = all;
  const before = ownership.includes(id) ? listed || aired : [];
  const seasons = owned ? [...new Set([...before, number])].sort((a, b) => a - b) : before.filter(n => n !== number);
  return seasons.length ? { ownership: [...new Set([...ownership, id])], ownership_seasons: { ...others, [id]: seasons } }
    : { ownership: ownership.filter(kind => kind !== id), ownership_seasons: others };
}

/** Where else a title is, as plain information: the lowest price if it is known, otherwise the shops. */
export function elsewhere({ stream, rent, buy }, prices = {}) {
  const amount = ({ amount, currency }) => amount.toLocaleString(locale(), { style: 'currency', currency });
  return [
    stream.length && t('Streamen: {0}', stream.join(', ')),
    prices.rent ? t('Leihen ab {0} bei {1}', amount(prices.rent), prices.rent.service) : rent.length && t('Leihen: {0}', rent.join(', ')),
    prices.buy ? t('Kaufen ab {0} bei {1}', amount(prices.buy), prices.buy.service) : buy.length && t('Kaufen: {0}', buy.join(', ')),
  ].filter(Boolean).join(' · ');
}

/** Prices are only asked for when they are shown, because the requests are limited. */
export function pricesOf(app, item) {
  const name = `prices/${item.media_type}/${item.id}`;
  if (app.config.prices && !app.store[name]) app.load(name, name);
  return app.store[name]?.value || { title: {}, seasons: {} };
}

export const duration = minutes => minutes >= 60 ? `${Math.floor(minutes / 60)} h ${minutes % 60} min` : `${minutes} min`;

export function facts(item) {
  const runtime = item.runtime ? duration(item.runtime) : '';
  return [
    item.media_type === 'tv' ? t('Serie') : t('Film'), year(item), runtime, (item.genres || []).slice(0, 2).join(', '),
    item.vote_average ? `★\u00a0${item.vote_average.toLocaleString(locale(), { minimumFractionDigits: 1, maximumFractionDigits: 1 })}` : '',
  ].filter(Boolean).join(' · ');
}

/** Owned copies in few words: kind, icon and the seasons if it is not the whole series. */
export const ownedShort = flags => [['blu_ray', 'Blu-ray', 'disc'], ['amazon_digital', t('Digital'), 'tag'], ['other', t('Besitz'), 'home']]
  .filter(([id]) => flags.ownership?.includes(id)).map(([id, label, name]) => {
    const seasons = flags.ownership_seasons?.[id];
    return [!seasons ? label : `${label} · ${seasons.length > 3 ? t('{0} Staffeln', seasons.length) : t('S{0}', seasons.join(', '))}`, name];
  });

// Icons of the optional collection "Custom brand icons" that are readable this small.
const BRANDS = [[/^Netflix\b/, 'netflix'], [/^Amazon Prime Video\b/, 'prime-video'], [/^Disney Plus\b/, 'disney-plus'], [/^Apple TV\b/, 'apple-tv'], [/^(HBO )?Max\b/, 'hbo-max'], [/^Sky\b/, 'sky']];
const hasBrands = () => !!globalThis.customIcons?.phu;

/** Load the collection if it is installed; Home Assistant itself only does that on dashboards. */
export async function loadBrands(hass) {
  if (hasBrands()) return;
  try {
    const found = (await hass.callWS({ type: 'lovelace/resources' })).find(({ url }) => /\/custom-brand-icons\.js(\?|$)/.test(url));
    if (found) await import(new URL(found.url, location.origin).href);
  } catch { /* Without it the services are shown with the icons of Home Assistant or by name. */ }
}

/** The icon for a service: from the collection, else from Home Assistant; the others are shown by name. */
export function serviceIcon(name, brands = hasBrands()) {
  const brand = brands && BRANDS.find(([known]) => known.test(name));
  const own = name.match(/^(Netflix|Apple|YouTube|Hulu|Plex|Google Play)\b/)?.[0].toLowerCase().replace(' ', '-');
  return brand ? `phu:${brand[1]}` : own && `mdi:${own}`;
}

export const shortDate = date => new Date(date).toLocaleDateString(locale(), { day: 'numeric', month: 'short', timeZone: 'UTC', ...(date.slice(0, 4) === dayOf(Date.now()).slice(0, 4) ? {} : { year: 'numeric' }) });
export const longDate = date => new Date(date).toLocaleDateString(locale(), { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });

/** Readable text with its key facts beside it; long text starts shortened. */
export function about(app, entry, text, details) {
  const long = text.length > 400;
  return html`<div class="about">
    <div><p id="about" class="prose ${long && !entry.open ? 'clamp' : ''}">${text.trim().replace(/\s*\n\s*/g, '\n\n')}</p>
      ${long ? html`<button class="link" aria-expanded=${entry.open ? 'true' : 'false'} aria-controls="about" @click=${() => { entry.open = !entry.open; app.requestUpdate(); }}>${entry.open ? t('Weniger') : t('Mehr lesen')}${icon(entry.open ? 'chevron-up' : 'chevron-down')}</button>` : nothing}</div>
    <dl>${details.filter(([, value]) => value).map(([label, value]) => html`<div><dt>${label}</dt><dd>${value}</dd></div>`)}</dl></div>`;
}

function scrollRow(event, direction) {
  const list = event.currentTarget.closest('section').querySelector('.row');
  list.scrollBy({ left: direction * list.clientWidth * 0.9, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
}

export const row = (title, content) => html`<section>
  <div class="rowhead"><h2>${title}</h2>
    <button class="round arrow" aria-label=${t('Zurückblättern')} @click=${e => scrollRow(e, -1)}>${icon('chevron-left')}</button>
    <button class="round arrow" aria-label=${t('Weiterblättern')} @click=${e => scrollRow(e, 1)}>${icon('chevron-right')}</button></div>
  <div class="row">${content}</div></section>`;

export const bar = progress => html`<span class="bar" role="img" aria-label=${t('{0} % gesehen', Math.round(progress))}><span style="width:${Math.min(progress, 100)}%"></span></span>`;

/** Large picture with content on it; without a picture it is a plain card. */
export const stage = (item, content) => html`<div class="stage ${item.backdrop_path ? 'picture' : ''}">
  ${item.backdrop_path ? html`<img class="backdrop" src=${image(item.backdrop_path, 'w1280')} alt="">` : nothing}
  <div class="onstage">${content}</div></div>`;

/** What a click opens on Android TV, the title or only the app, as soon as that is known. */
export function opensLabel(app, item, service, tv) {
  if (tv.platform !== 'androidtv_remote') return service.label;
  const link = app.titleLink(service, item);
  return link ? t('Titel auf {0}', service.label) : link === null ? t('{0}-App', service.label) : service.label;
}

/** Buttons that open the title's service on the chosen TV or in the browser; compact shows only the first service. */
export function watchButtons(app, item, compact) {
  const services = app.config.services.filter(service => app.servicesOf(item).includes(service.name));
  const owned = ownedAs(app.flagsOf(item));
  const tv = app.target;
  // The card has no room for it; on a disc of your own it only starts the scene.
  const movieNight = service => tv?.movie_night && (!compact || app.screen)
    ? html`<button class="button" @click=${() => app.movieNight(tv, service, item)}>${icon('sofa')}${t('Filmabend')}</button>` : nothing;
  if (!services.length) return owned.length
    ? html`<span class="hint">${t('In deinem Besitz: {0}', owned.join(', '))}</span>${movieNight()}`
    : html`<span class="hint">${t('Derzeit bei keinem deiner Dienste')}</span>`;
  const names = list => list.map(service => service.label).join(', ');
  const openable = tv ? services.filter(service => app.canOpen(service, tv)).slice(0, compact ? 1 : undefined) : [];
  const others = compact && openable.length ? [] : services.filter(service => !openable.includes(service) && !(tv && app.canOpen(service, tv)));
  // Only here a title is large enough to ask for its links before the click; the requests are limited.
  if (!compact && tv?.platform === 'androidtv_remote' && app.config.prices && openable.some(service => service.titles) && !app.store[`links/${item.media_type}/${item.id}`]) app.loadLinks(item);
  const named = service => app.screen ? t('{0} öffnen', opensLabel(app, item, service, tv)) : `${opensLabel(app, item, service, tv)} · ${tv.name}`;
  let buttons;
  if (!tv) buttons = item.watch_link && !app.screen
    ? html`<a class="button main" href=${item.watch_link} target="_blank" rel="noopener">${icon('open-in-new')}${t('{0} im Browser', names(services))}</a>`
    : html`<span class="hint">${names(services)}</span>`;
  else buttons = html`${openable.map((service, i) => html`<button class="button ${i ? '' : 'main'}" @click=${() => app.launch(service, tv, item)}>${icon('play')}${named(service)}</button>`)}
    ${others.length ? html`<span class="hint">${names(others)}</span>` : nothing}`;
  return html`${buttons}${openable.length ? movieNight(openable[0]) : nothing}${app.config.tvs.length && !compact && !app.screen ? html`<select class="button" aria-label=${t('Öffnen auf')} @change=${e => app.setTarget(e.target.value)}>
    ${app.config.tvs.map(t => html`<option value=${t.entity_id} ?selected=${t === tv}>${t.name}</option>`)}
    <option value="browser" ?selected=${!tv}>Browser</option></select>` : nothing}`;
}

/** One button for the first service that can be opened here. */
export function playButton(app, item) {
  const services = app.config.services.filter(service => app.servicesOf(item).includes(service.name));
  const tv = app.target;
  const service = tv && services.find(service => app.canOpen(service, tv));
  if (service) return html`<button class="button main" title="${service.label} · ${tv.name}" aria-label="${service.label} · ${tv.name}" @click=${() => app.launch(service, tv, item)}>${icon('play')}${service.label}</button>`;
  return !tv && services.length && item.watch_link ? html`<a class="button main" href=${item.watch_link} target="_blank" rel="noopener">${icon('open-in-new')}${services[0].label}</a>` : nothing;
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

/** Seen titles have no business on the watchlist any more. */
export const setWatched = (app, item, changes) => changes.watched && app.flagsOf(item).watchlist
  ? app.change([item], { ...changes, watchlist: false }, t('Gesehen und von der Merkliste entfernt')) : app.setFlags(item, changes);

export const watchedButton = (app, item) => {
  const { watched } = app.flagsOf(item);
  return toggle(watched, 'eye-check', 'eye-outline', t('Gesehen'), () => setWatched(app, item, {
    watched: !watched, ...(item.seasons?.length ? { seasons: watched ? [] : airedSeasons(item) } : {}),
  }));
};

export const ratings = () => [['down', t('Nicht gut'), ['thumb-down']], ['neutral', t('Geht so'), ['thumbs-up-down']], ['up', t('Gut'), ['thumb-up']], ['double_up', t('Richtig gut'), ['thumb-up', 'thumb-up']]];

/** The user's own rating, offered once a title is watched. Pressing it again takes it back. */
export function ratingButtons(app, item) {
  const { watched, rating } = app.flagsOf(item);
  if (!watched) return nothing;
  return html`<div class="actions" role="group" aria-label=${t('Deine Bewertung')}><span class="facts">${t('Wie war’s?')}</span>${ratings().map(([id, label, thumbs]) => html`
    <button class="button thumb ${id}" aria-pressed=${rating === id ? 'true' : 'false'} aria-label=${label} title=${label}
      @click=${() => app.setFlags(item, { rating: rating === id ? null : id })}>${thumbs.map(name => icon(rating === id ? name : `${name}-outline`))}</button>`)}</div>`;
}

/** The day of a moment where the user is, as a date field writes it. */
export const dayOf = moment => {
  const date = new Date(moment);
  return new Date(date - date.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
};

/** When a title was watched; the day can be corrected, except on the TV. */
export function watchedOn(app, item) {
  const { watched, watched_at: at } = app.flagsOf(item);
  if (!watched || (app.screen && !at)) return nothing;
  if (app.screen) return html`<p class="facts">${t('Gesehen am')} ${longDate(dayOf(at))}</p>`;
  const change = ({ target }) => {
    // Half-typed years are dates too, so only take what is possible.
    if (at && target.value === dayOf(at)) return;
    if (target.value && target.checkValidity()) app.setFlags(item, { watched_at: new Date(`${target.value}T12:00`).toISOString() });
    else target.value = at ? dayOf(at) : '';
  };
  return html`<div class="actions"><label class="facts">${t('Gesehen am')} <input class="button" type="date" min="1900-01-01" max=${dayOf(Date.now())} .value=${at ? dayOf(at) : ''} @blur=${change}
    @change=${e => { if (e.target.checkValidity() && e.target.value) change(e); }}></label></div>`;
}

export function ownershipButton(app, item) {
  const owned = app.flagsOf(item).ownership || [];
  return html`<details class="menu"><summary class="button" aria-label=${t('Besitz')}>${icon(owned.length ? 'disc' : 'plus')}${ownedAs({ ownership: owned }).join(', ') || t('Besitz')}</summary>
    <div class="options">${ownerships().map(([id, label]) => html`<label><input type="checkbox" .checked=${owned.includes(id)}
      @change=${e => app.setFlags(item, { ownership: e.target.checked ? [...owned, id] : owned.filter(o => o !== id) })}>${label}</label>`)}</div></details>`;
}

/** For what cannot be watched yet; a saved movie is announced anyway. */
export function canNotify(app, item) {
  const { notify, watchlist, watched } = app.flagsOf(item);
  return app.config.notify && (notify || item.media_type === 'tv' || !(app.servicesOf(item).length || (watchlist && !watched)));
}

export function notifyButton(app, item) {
  const { notify } = app.flagsOf(item);
  if (!canNotify(app, item)) return nothing;
  return html`<button class="button" aria-pressed=${notify ? 'true' : 'false'} title=${t('Meldung, sobald der Titel oder eine neue Staffel bei deinen Diensten läuft')}
    @click=${() => app.setFlags(item, { notify: !notify })}>${icon(notify ? 'bell-check' : 'bell-outline')}${t('Bescheid geben')}</button>`;
}

export function seasonOwnershipButton(app, item, season, aired) {
  const flags = app.flagsOf(item);
  return html`<details class="menu"><summary class="round" title=${t('Besitz')} aria-label=${t('Besitz von Staffel {0}', season.number)}>${icon(seasonOwnedAs(flags, season.number).length ? 'disc' : 'plus')}</summary>
    <div class="options">${ownerships().map(([id, label]) => html`<label><input type="checkbox" .checked=${ownsSeason(flags, id, season.number)}
      @change=${e => app.setFlags(item, ownSeason(app.flagsOf(item), id, season.number, e.target.checked, aired))}>${label}</label>`)}</div></details>`;
}

export const chips = (label, options, current, change) => html`<div class="chips" role="group" aria-label=${label}>
  ${options.map(([value, text]) => html`<button class="chip" aria-pressed=${value === current ? 'true' : 'false'} @click=${() => change(value)}>${text}</button>`)}</div>`;
export const chip = (text, pressed, change) => html`<button class="chip" aria-pressed=${pressed ? 'true' : 'false'} @click=${() => change(!pressed)}>${text}</button>`;
export const types = () => [['all', t('Alle')], ['movie', t('Filme')], ['tv', t('Serien')]];

export const waiting = () => html`<div class="grid" role="status" aria-label=${t('Wird geladen')}>${Array.from({ length: 12 }, () => html`<span class="poster"><span class="art"></span></span>`)}</div>`;
export const message = (text, retry) => html`<div class="message" role="status"><p>${text}</p>${retry ? html`<button class="button" @click=${retry}>${t('Erneut versuchen')}</button>` : nothing}</div>`;
export const failed = retry => message(t('Das konnte nicht geladen werden. Prüfe die Verbindung und den TMDB-Schlüssel.'), retry);
