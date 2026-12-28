import { locale, t } from './i18n.js';
import { html, nothing } from './lit.js';
import { cover, coverBody, coverRow, grid } from './cover.js';
import { bar, duration, icon, keyOf, message, waiting, year } from './parts.js';

const PROVIDERS = { netflix: 'Netflix', prime: 'Prime Video' };
const label = provider => PROVIDERS[provider] || provider;
const day = date => new Date(date).toLocaleDateString(locale(), { day: 'numeric', month: 'long' });
// Percent; less is a trailer or a wrong click.
const STARTED = 5;

/** Titles without an assignment, one entry for all episodes of a series. */
export function groups(review) {
  const found = new Map();
  for (const item of review) {
    const name = item.media_type === 'movie' ? item.title : item.show_title;
    if (!item.media_type || !name) continue;
    const key = JSON.stringify([item.provider, item.media_type, name]);
    if (!found.has(key)) found.set(key, { key, provider: item.provider, media_type: item.media_type, name, count: 0 });
    found.get(key).count += 1;
  }
  return [...found.values()];
}

const episodeOf = item => item.season === null ? '' : t('Staffel {0}, Folge {1}', item.season, item.episode);

/** What the start page shows of the history: one poster per title, newest first. */
export function recent(value) {
  const started = new Map();
  const newest = [...value.in_progress].sort((a, b) => (b.ended_at || '').localeCompare(a.ended_at || ''));
  for (const item of newest) if (item.id && item.progress >= STARTED && !started.has(keyOf(item))) started.set(keyOf(item), item);
  return { started: [...started.values()], played: value.played.slice(0, 20) };
}

/** The history as rows; empty while it loads or if VOD Tracker cannot be reached. */
export function historyRows(app) {
  const value = app.config.history && app.store.history?.value;
  if (!value) return {};
  const { started, played } = recent(value);
  const open = started.filter(item => !app.flagsOf(item).watched);
  return {
    started: open.length ? coverRow(app, t('Angefangen'), open, { list: 'started', view: 'wide', note: item => startedOf(app, item)?.text }) : null,
    played: played.length ? coverRow(app, t('Zuletzt gesehen'), played, { list: 'history', note: item => [episodeOf(item), day(item.ended_at)].filter(Boolean).join(' · ') }) : null,
  };
}

/** Where the user stopped in a title that is not finished, with a short text for it. */
export function startedOf(app, item) {
  const value = app.config.history && app.store.history?.value;
  const last = value && !app.flagsOf(item).watched && recent(value).started.find(started => keyOf(started) === keyOf(item));
  if (!last) return null;
  const left = item.media_type === 'movie' && item.runtime ? t('noch {0}', duration(Math.round(item.runtime * (1 - last.progress / 100)))) : '';
  return { ...last, left, text: episodeOf(last) || left || `${Math.round(last.progress)} %` };
}

/** How far the user got with a title, for its own page. */
export function progressOf(app, item) {
  const last = startedOf(app, item);
  if (!last) return nothing;
  const { left } = last;
  return html`<div class="progress">${bar(last.progress)}<p class="facts">${[episodeOf(last) || t('Angefangen'), `${Math.round(last.progress)} %`, left,
    label(last.provider), last.ended_at && day(last.ended_at)].filter(Boolean).join(' · ')}</p></div>`;
}

export const loadHistory = app => app.load('history', 'history');

async function send(app, path, data) {
  const state = app.history;
  if (state.busy) return false;
  let done = false;
  state.busy = true;
  app.requestUpdate();
  try {
    await app.hass.callApi('POST', `media_library/${path}`, data);
    done = true;
    state.open = null;
    await Promise.all([loadHistory(app), app.load('items', 'items')]);
    // The loaded titles carry the new marks.
    app.flags.clear();
  } catch {
    app.notify(t('Speichern fehlgeschlagen.'));
  }
  state.busy = false;
  app.requestUpdate();
  return done;
}

async function assign(app, group) {
  const state = app.history;
  state.open = state.open === group.key ? null : group.key;
  state.found = null;
  app.requestUpdate();
  if (!state.open) return;
  let results = [];
  try {
    // Additions such as "(2025)" or "(Extended Edition)" are not part of the title at TMDB.
    const query = group.name.replace(/\s*\([^)]*\)\s*$/, '') || group.name;
    ({ results } = await app.api(`search?q=${encodeURIComponent(query)}`));
  } catch { app.notify(t('Das konnte nicht geladen werden. Prüfe die Verbindung und den TMDB-Schlüssel.')); }
  if (state.open !== group.key) return;
  state.found = results.filter(item => item.media_type === group.media_type).slice(0, 8);
  app.requestUpdate();
}

const link = (app, { provider, media_type, name }, tmdb_id) => send(app, 'history/link', { provider, media_type, name, tmdb_id });

/** Titles that are switched off are skipped, now and later. */
export const chosen = (titles, off) => titles.map(item => ({ media_type: item.media_type, tmdb_id: item.id, take: !off.has(keyOf(item)) }));

async function take(app, titles, off) {
  if (await send(app, 'history', { titles: chosen(titles, off) })) for (const item of titles) app.history.off.delete(keyOf(item));
}

function toggle(app, item) {
  const { off } = app.history;
  if (!off.delete(keyOf(item))) off.add(keyOf(item));
  app.requestUpdate();
}

function choice(app, group) {
  const { open, found, busy } = app.history;
  if (open !== group.key) return nothing;
  if (!found) return waiting();
  if (!found.length) return message(t('Keine Treffer.'));
  return html`<p class="sub">${t('Welcher Titel ist gemeint?')}</p><div class="grid">${found.map(item => html`<button class="poster pick" ?disabled=${busy}
    @click=${() => link(app, group, item.id)}>${coverBody(app, item, { list: 'history', note: year(item) })}</button>`)}</div>`;
}

export function historyView(app) {
  const { value, error } = app.store.history || {};
  if (!value) return error ? message(t('VOD Tracker ist nicht erreichbar.'), () => { loadHistory(app); app.requestUpdate(); }) : waiting();
  const { busy, off } = app.history;
  const where = item => [item.providers.map(label).join(', '), item.ended_at && day(item.ended_at)].filter(Boolean).join(' · ');
  const episode = item => [episodeOf(item), where(item)].filter(Boolean).join(' · ');
  const seasons = item => item.set.seasons ? t('Staffeln: {0}', item.set.seasons.join(', ')) : where(item);
  const fresh = new Set(value.changes.map(keyOf));
  const played = value.played.filter(item => !fresh.has(keyOf(item)));
  const count = value.changes.filter(item => !off.has(keyOf(item))).length;
  const open = groups(value.review);
  const started = value.in_progress.filter(item => item.progress >= STARTED);
  const hide = item => take(app, [item], new Set([keyOf(item)]));
  const line = (name, sub, action) => html`<div class="line"><span>${name}</span><span class="sub">${sub}</span>${action}</div>`;
  return html`
    ${value.changes.length ? html`<section><h2>${t('Neu als gesehen')}</h2>
      ${value.profiles.netflix > 1 || value.profiles.prime > 1 ? html`<p class="sub note">${t('Der Verlauf enthält mehrere Profile. Prüfe, ob alles von dir ist.')}</p>` : nothing}
      <p class="sub note">${t('Tippe auf ein Poster, um den Titel abzuwählen. Abgewählte Titel werden beim Übernehmen ausgeblendet.')}</p>
      <div class="grid">${value.changes.map(item => html`<button class="poster pick" aria-pressed=${off.has(keyOf(item)) ? 'false' : 'true'} ?disabled=${busy}
        @click=${() => toggle(app, item)}>${coverBody(app, item, { list: 'history', note: seasons(item) })}<span class="tick">${icon(off.has(keyOf(item)) ? 'circle-outline' : 'check-circle')}</span></button>`)}</div>
      <div class="actions"><button class="button main" ?disabled=${busy} @click=${() => take(app, value.changes, off)}>${icon(count ? 'eye-check' : 'eye-off')}${count ? t('{0} von {1} als gesehen übernehmen', count, value.changes.length) : t('Nichts davon übernehmen')}</button></div></section>` : nothing}
    ${open.length ? html`<section><h2>${t('Nicht zugeordnet')}</h2><div class="card">${open.map(group => html`
      ${line(group.name, [label(group.provider), group.media_type === 'tv' ? group.count === 1 ? t('{0} Folge', 1) : t('{0} Folgen', group.count) : t('Film')].join(' · '),
        html`<button class="button" aria-expanded=${app.history.open === group.key ? 'true' : 'false'} @click=${() => assign(app, group)}>${t('Zuordnen')}</button>`)}
      ${choice(app, group)}`)}</div></section>` : nothing}
    ${played.length ? html`<section><h2>${t('Zuletzt gesehen')}</h2><div class="grid">${played.map(item => cover(app, item, { list: 'history', note: episode(item), extra: ['eye-off', t('Ausblenden'), () => hide(item)] }))}</div></section>` : value.played.length || value.skipped.length ? nothing : message(t('Noch kein Verlauf.'))}
    ${value.skipped.length ? html`<section><h2>${t('Ausgeblendet')}</h2><div class="card">${value.skipped.map(item => line(item.title, seasons(item),
      html`<button class="button" ?disabled=${busy} @click=${() => take(app, [item], new Set())}>${Object.keys(item.set).length ? t('Doch übernehmen') : t('Wieder anzeigen')}</button>`))}</div></section>` : nothing}
    ${value.conflicts.length ? html`<section><h2>${t('Von dir entfernt, bleibt so')}</h2>${grid(app, value.conflicts, { list: 'history', note: where })}</section>` : nothing}
    ${started.length ? html`<section><h2>${t('Angefangen')}</h2><div class="card">${started.map(item => line(item.show_title || item.title,
      html`${[label(item.provider), episodeOf(item)].filter(Boolean).join(' · ')}${bar(item.progress)}`,
      item.id ? html`<button class="button" aria-label=${t('{0} ausblenden', item.show_title || item.title)} ?disabled=${busy} @click=${() => hide(item)}>${t('Ausblenden')}</button>` : nothing))}</div></section>` : nothing}
    ${value.links.length ? html`<section><h2>${t('Von dir zugeordnet')}</h2><div class="card">${value.links.map(saved => line(saved.name, label(saved.provider),
      html`<button class="button" ?disabled=${busy} @click=${() => link(app, saved, null)}>${t('Lösen')}</button>`))}</div></section>` : nothing}
    ${value.limit_reached ? html`<p class="sub">${t('Der Verlauf ist länger als 500 Einträge, ältere fehlen.')}</p>` : nothing}`;
}
