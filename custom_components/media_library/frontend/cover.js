import { startedOf } from './history.js';
import { t } from './i18n.js';
import { html, nothing } from './lit.js';
import { bar, canNotify, dayOf, facts, hrefOf, icon, image, longDate, ownedAs, ownedShort, playButton, ratingButtons, ratings, row, serviceIcon, setWatched, shortDate, year } from './parts.js';

// The one card for titles. At rest it answers the question of the list it is in; the pointer, the focus on a TV or
// "more" on a touch screen shows everything. There is a single open card per page, because rows cut off what is larger.

const VIEW_KEY = 'media-library-view';
const views = () => [['poster', t('Poster'), 'view-grid-outline'], ['wide', t('Breit'), 'view-agenda-outline'], ['strip', t('Zeilen'), 'view-list-outline']];
const viewOf = app => app.screen ? 'poster' : views().find(([id]) => id === localStorage.getItem(VIEW_KEY))?.[0] || 'poster';

/** How the lists are shown, remembered on this device. */
export const viewSwitch = app => app.screen ? nothing : html`<div class="views" role="group" aria-label=${t('Ansicht')}>${views().map(([id, label, name]) => html`
  <button aria-pressed=${viewOf(app) === id ? 'true' : 'false'} aria-label=${label} title=${label} @click=${() => { localStorage.setItem(VIEW_KEY, id); app.requestUpdate(); }}>${icon(name)}</button>`)}</div>`;

const thumbsOf = rating => {
  const [, label, thumbs] = ratings().find(([id]) => id === rating) || [];
  return label ? html`<span class="thumbs" role="img" aria-label=${label}>${thumbs.map(icon)}</span>` : nothing;
};
const seasonsText = (item, seasons) => {
  const all = item.season_count || item.seasons?.length;
  return all ? t('{0} von {1} Staffeln', seasons.length, all) : seasons.length === 1 ? t('{0} Staffel gesehen', 1) : t('{0} Staffeln gesehen', seasons.length);
};
const owned = flags => ownedShort(flags).map(([text, name]) => html`${icon(name)}<span class="word">${text}</span>`);

/** Where a title can be watched, as icons; services without one are named. */
function services(app, item, names) {
  const found = item.services || app.services.get(`${item.media_type}:${item.id}`);
  if (!found) return nothing;
  if (!found.length) return html`<span>${t('Nicht im Abo')}</span>`;
  return found.map(name => {
    const label = app.labelOf(name);
    const symbol = serviceIcon(name);
    return names ? html`<span class="service">${symbol ? html`<ha-icon icon=${symbol} aria-hidden="true"></ha-icon>` : nothing}${label}</span>`
      : symbol ? html`<ha-icon class="logo" icon=${symbol} role="img" aria-label=${label} title=${label}></ha-icon>` : html`<span>${label}</span>`;
  });
}

/** The one line below the title. */
function answer(app, item, list) {
  const flags = app.flagsOf(item);
  const { seasons = [] } = flags;
  if (list === 'watched') return flags.watched
    ? html`${icon('check')}<span>${flags.watched_at ? shortDate(dayOf(flags.watched_at)) : t('Gesehen')}</span>${thumbsOf(flags.rating)}` : html`<span>${seasonsText(item, seasons)}</span>`;
  if (list === 'ownership') return owned(flags);
  return html`${list === 'watchlist' || !year(item) ? nothing : html`<span>${year(item)}</span>`}${services(app, item)}
    ${flags.notify ? html`<ha-icon icon="mdi:bell" role="img" aria-label=${t('Du bekommst Bescheid')} title=${t('Du bekommst Bescheid')}></ha-icon>` : nothing}`;
}

/** How far a title was watched, at the lower edge of its picture. */
function progress(app, item, list) {
  const { watched, seasons = [] } = app.flagsOf(item);
  if (watched || list === 'ownership') return nothing;
  const started = startedOf(app, item);
  if (started && (list === 'started' || !seasons.length)) return bar(started.progress);
  const all = item.season_count || item.seasons?.length;
  return seasons.length && all ? html`<span class="bar steps" role="img" aria-label=${seasonsText(item, seasons)}>${Array.from({ length: all }, (_, i) => html`<span class=${i < seasons.length ? 'on' : ''}></span>`)}</span>` : nothing;
}

const picture = (item, wide) => {
  const path = wide ? item.backdrop_path || item.poster_path : item.poster_path;
  return path ? html`<img src=${image(path, wide ? 'w780' : 'w342')} alt="" loading="lazy">` : html`<span class="noart">${icon(item.media_type === 'tv' ? 'television-classic' : 'movie-open-outline')}</span>`;
};

/** Picture, title and one line. What was watched steps back where the question is what to watch next. */
export function coverBody(app, item, { list, note, view = 'poster' } = {}) {
  const { watchlist, watched } = app.flagsOf(item);
  const done = watched && !['watched', 'ownership', 'history'].includes(list);
  return html`<span class="art ${done ? 'done' : ''}">${picture(item, view === 'wide')}
      ${done ? html`<span class="tick" role="img" aria-label=${t('Gesehen')}>${icon('check')}</span>` : nothing}
      ${watchlist && list !== 'watchlist' ? html`<span class="badge" role="img" aria-label=${t('Auf der Merkliste')}>${icon('bookmark')}</span>` : nothing}
      ${progress(app, item, list)}</span>
    <span class="text"><span class="name">${item.title}</span>${view === 'strip' ? html`<span class="sub">${facts(item)}</span>` : nothing}
      ${note ? html`<span class="sub note">${note}</span>` : html`<span class="answer">${answer(app, item, list)}</span>`}</span>`;
}

// Rows cut off what is larger than them, so posters only glow once their card is open.
const glow = item => item.poster_path ? html`<img class="glow" src=${image(item.poster_path, 'w342')} alt="" loading="lazy">` : nothing;

// --- the open card ---
const OPEN_AFTER = 380;
const TV_AFTER = 300;
const CLOSE_AFTER = 120;
const later = (app, run, delay) => { clearTimeout(app.peekTimer); app.peekTimer = setTimeout(run, delay); };
const show = (app, peek) => { app.peek = peek; app.requestUpdate(); };
export const closePeek = app => { clearTimeout(app.peekTimer); if (app.peek) show(app, null); };
const leave = app => later(app, () => closePeek(app), CLOSE_AFTER);

/** A title in a list. `extra` is one more button for the open card: [icon, label, click]. */
export function cover(app, item, { list, note, view = 'poster', extra } = {}) {
  const link = html`<a class="poster" href=${hrefOf(item)}>${coverBody(app, item, { list, note, view })}</a>`;
  if (app.screen) return html`<div class="item ${view === 'poster' ? '' : view}" @focusin=${e => { const el = e.currentTarget; later(app, () => show(app, { item, el, tv: true }), TV_AFTER); }} @focusout=${() => closePeek(app)}>${link}</div>`;
  const enter = e => { const el = e.currentTarget; if (e.pointerType === 'mouse' && view !== 'strip') later(app, () => show(app, { item, el, extra }), OPEN_AFTER); };
  const more = html`<button class="round dots" aria-label=${t('Mehr zu {0}', item.title)} title=${t('Mehr')} @click=${() => { closePeek(app); app.sheet = { item, extra }; app.requestUpdate(); }}>${icon('dots-horizontal')}</button>`;
  return html`<div class="item ${view === 'poster' ? '' : view}" @pointerenter=${enter} @pointerleave=${() => leave(app)}>
    ${view === 'strip' ? glow(item) : nothing}${link}${view === 'strip' ? html`<div class="tools">${playButton(app, item)}${tools(app, item, extra)}</div>` : nothing}${more}</div>`;
}

const tool = (name, label, pressed, click) => html`<button class="round tool" aria-pressed=${pressed ? 'true' : 'false'} aria-label=${label} title=${label} @click=${click}>${icon(name)}</button>`;

function tools(app, item, extra) {
  const { watchlist, watched, notify } = app.flagsOf(item);
  const change = (changes, done) => app.change([item], changes, `${done}: ${item.title}`);
  return html`${tool(watchlist ? 'bookmark' : 'bookmark-outline', t('Merken'), watchlist, () => change({ watchlist: !watchlist }, watchlist ? t('Von der Merkliste entfernt') : t('Auf der Merkliste')))}
    ${watched ? tool('check', t('Gesehen'), true, () => change({ watched: false, seasons: [] }, t('Nicht mehr gesehen')))
      // The seasons of a series are chosen on its page.
      : item.media_type === 'movie' ? tool('check', t('Gesehen'), false, () => setWatched(app, item, { watched: true })) : nothing}
    ${canNotify(app, item) ? tool(notify ? 'bell-check' : 'bell-outline', t('Bescheid geben'), notify, () => app.setFlags(item, { notify: !notify })) : nothing}
    ${extra ? html`<button class="round tool" aria-label=${extra[1]} title=${extra[1]} @click=${() => { app.sheet = null; closePeek(app); extra[2](); }}>${icon(extra[0])}</button>` : nothing}`;
}

/** Everything known about a title for this user, as [icon, text]. */
export function known(app, item) {
  const flags = app.flagsOf(item);
  const { watched, watched_at: at, seasons = [], notify, tip } = flags;
  const started = startedOf(app, item);
  return [
    watched ? ['check', at ? `${t('Gesehen am')} ${longDate(dayOf(at))}` : t('Gesehen')] : seasons.length ? ['check', seasonsText(item, seasons)] : null,
    started && ['play', `${t('Angefangen')}: ${started.text}`],
    flags.ownership?.length && ['disc', t('In deinem Besitz: {0}', ownedAs(flags).join(', '))],
    notify && ['bell', t('Du bekommst Bescheid')],
    tip && !watched && ['message-text', `${tip.from ? t('Tipp von {0}', tip.from) : t('Tipp')}: ${tip.text}`],
  ].filter(Boolean);
}

const scene = (app, item) => html`${picture(item, true)}<span class="title">${item.title}</span>${progress(app, item, 'started')}`;
const about = (app, item) => html`<p class="sub">${facts(item)}</p><div class="services">${services(app, item, true)}</div>
  ${known(app, item).map(([name, text]) => html`<p class="fact">${icon(name)}<span>${text}</span></p>`)}`;
const everything = (app, { item, extra }) => html`<a class="scene" href=${hrefOf(item)}>${scene(app, item)}</a>
  <div class="inside"><div class="tools">${playButton(app, item)}${tools(app, item, extra)}</div>${about(app, item)}${ratingButtons(app, item)}</div>`;

/** The open card, above the page or as a sheet for touch and keyboard. */
export function openCard(app) {
  const { peek, sheet } = app;
  const close = () => { app.sheet = null; app.requestUpdate(); };
  return html`${!peek ? nothing : peek.tv
      ? html`<div class="peek screen" aria-hidden="true"><span class="scene">${scene(app, peek.item)}</span><div class="inside">${about(app, peek.item)}</div></div>`
      : html`<div class="peek" @pointerenter=${() => clearTimeout(app.peekTimer)} @pointerleave=${() => leave(app)}>${glow(peek.item)}<div class="open">${everything(app, peek)}</div></div>`}
    ${sheet ? html`<dialog id="more" class="sheet" aria-label=${sheet.item.title} @close=${close} @click=${e => { if (e.target === e.currentTarget) e.currentTarget.close(); }}>
      <div class="card-open">${everything(app, sheet)}<form method="dialog"><button class="button">${t('Fertig')}</button></form></div></dialog>` : nothing}`;
}

/** Put the open card over the one it belongs to, inside the page and the window. */
export function placePeek(root, peek) {
  const card = root.querySelector('.peek');
  if (!card) return;
  const page = root.querySelector('.app').getBoundingClientRect();
  const from = (peek.tv ? peek.el.querySelector('.art') : peek.el).getBoundingClientRect();
  if (peek.tv) Object.assign(card.style, { height: `${from.height}px`, width: `${from.height * 16 / 9}px` });
  const { offsetWidth: width, offsetHeight: height } = card;
  const left = Math.max(page.left + 12, Math.min(peek.tv ? from.left : from.left + (from.width - width) / 2, page.right - 12 - width));
  const top = peek.tv ? from.top : Math.max(72, Math.min(from.top - 24, innerHeight - 12 - height));
  Object.assign(card.style, { left: `${left - page.left}px`, top: `${top - page.top}px`, transformOrigin: `${from.left + from.width / 2 - left}px ${from.top + from.height / 2 - top}px`, visibility: 'visible' });
}

// --- lists ---
export const grid = (app, items, options = {}) => {
  const view = viewOf(app);
  return html`<div class="grid ${view === 'poster' ? '' : view}">${items.map(item => cover(app, item, { ...options, view, note: options.note?.(item), extra: options.extra?.(item) }))}</div>`;
};
export const coverRow = (app, title, items, { note, ...options } = {}) => {
  const content = row(title, items.map(item => cover(app, item, { ...options, note: note?.(item) })));
  return options.view === 'wide' ? html`<div class="scenes">${content}</div>` : content;
};
