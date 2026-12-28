import { LitElement } from './lit.js';
import { setLanguage, t } from './i18n.js';
import { BASE, keyOf } from './parts.js';

const TARGET_KEY = 'media-library-target';
// Opening an app must not hang on a slow answer.
const LINK_WAIT = 4000;
const EMPTY = { services: [], tvs: [], genres: { movie: [], tv: [] } };
// What else changes together with a flag, so taking a change back restores all of it.
const RELATED = { watchlist: ['watchlist_at'], watched: ['watched_at', 'seasons', 'rating'], ownership: ['ownership_at', 'ownership_seasons'] };
const NO_FLAGS = { watchlist: false, watched: false, ownership: [], seasons: [] };

/** The changes that bring back how a title was marked before. */
export const undoOf = (before, changes) => Object.fromEntries(Object.keys(changes).flatMap(field => [field, ...(RELATED[field] || [])]).map(field => [field, before[field]]));

/** What the page and the dashboard card share: data, personal flags and opening services. */
export class MediaLibraryApp extends LitElement {
  // Loaded responses by name: { value, error, loading }
  store = {};
  // Flags changed on this page; they win over the copies inside loaded responses.
  flags = new Map();
  // Services by title, for responses that come without them.
  services = new Map();
  _saves = new Map();
  _links = new Map();

  // Home Assistant replaces `hass` on every state change in the house; only redraw for the TVs.
  set hass(hass) {
    const old = this._hass;
    this._hass = hass;
    setLanguage(hass.language);
    if (!old) this.ready = this.start();
    if (!old || old.language !== hass.language || old.dockedSidebar !== hass.dockedSidebar || this.config.tvs.some(tv => old.states[tv.entity_id] !== hass.states[tv.entity_id])) this.requestUpdate();
  }
  get hass() { return this._hass; }
  get config() { return this.store.config?.value || EMPTY; }
  start() { return this.load('config', 'config'); }

  // --- data ---
  api(path) { return this.hass.callApi('GET', `media_library/${path}`); }

  async load(name, path) {
    const entry = this.store[name] ??= {};
    const run = entry.run = {};
    entry.loading = true;
    try {
      const value = await this.api(path);
      if (entry.run !== run) return;
      Object.assign(entry, { value, error: false });
    } catch {
      if (entry.run !== run) return;
      entry.error = true;
    }
    entry.loading = false;
    this.requestUpdate();
  }

  flagsOf(item) { return this.flags.get(keyOf(item)) || item.flags || NO_FLAGS; }
  servicesOf(item) { return item.services || this.services.get(keyOf(item)) || []; }
  labelOf(service) { return this.config.services.find(s => s.name === service)?.label || service; }

  /** Fetch the services of titles whose response did not include them. */
  async annotate(items) {
    const keys = [...new Set(items.filter(i => !i.services && !this.services.has(keyOf(i))).map(keyOf))];
    keys.forEach(key => this.services.set(key, undefined));
    for (let i = 0; i < keys.length; i += 40) {
      const part = keys.slice(i, i + 40);
      try {
        const found = await this.api(`availability?ids=${part.join(',')}`);
        part.forEach(key => found[key] ? this.services.set(key, found[key]) : this.services.delete(key));
      } catch { part.forEach(key => this.services.delete(key)); }
      this.requestUpdate();
    }
  }

  /** Save personal flags; shows them at once and goes back if saving fails. Returns whether it worked. */
  async setFlags(item, changes) {
    const key = keyOf(item);
    const before = this.flagsOf(item);
    const run = {};
    this._saves.set(key, run);
    this.flags.set(key, { ...before, ...changes });
    this.requestUpdate();
    let done = true;
    try {
      const saved = await this.hass.callApi('POST', `media_library/item/${item.media_type}/${item.id}`, changes);
      if (this._saves.get(key) === run) this.flags.set(key, saved);
    } catch {
      if (this._saves.get(key) === run) this.flags.set(key, before);
      this.notify(t('Speichern fehlgeschlagen.'));
      done = false;
    }
    this.requestUpdate();
    return done;
  }

  /** Change titles and offer to take it back. */
  async change(items, changes, message) {
    const undo = items.map(item => [item, undoOf(this.flagsOf(item), changes)]);
    const done = await Promise.all(items.map(item => this.setFlags(item, changes)));
    const back = undo.filter((_, i) => done[i]);
    if (back.length) this.notify(message, { text: t('Rückgängig'), action: () => back.forEach(([item, before]) => this.setFlags(item, before)) });
  }

  notify(message, action) {
    this.dispatchEvent(new CustomEvent('hass-notification', { detail: { message, ...(action ? { action, duration: 8000 } : {}) }, bubbles: true, composed: true }));
  }

  // --- where to watch ---
  get target() {
    const saved = localStorage.getItem(TARGET_KEY);
    const tvs = this.config.tvs;
    return saved === 'browser' ? null : tvs.find(tv => tv.entity_id === saved) || tvs[0] || null;
  }
  setTarget(value) { localStorage.setItem(TARGET_KEY, value); this.requestUpdate(); }
  isOn(tv) { return !['off', 'standby', 'unavailable', 'unknown', undefined].includes(this.hass.states[tv.entity_id]?.state); }

  /** Whether we know how to open a service on this TV. */
  canOpen(service, tv) { return !!(tv.platform === 'androidtv_remote' ? service.link : service.app); }
  /** Load the links that open a title at its services; the answer is kept. */
  async loadLinks(item) {
    const name = `links/${item.media_type}/${item.id}`;
    if (!this.store[name]?.value) await (this._links.get(name) || this._links.set(name, this.load(name, name).finally(() => this._links.delete(name))).get(name));
    return this.store[name].value;
  }
  /** The link that opens a title itself: undefined while that is not known, null if there is only the app. */
  titleLink(service, item) {
    if (!service.titles || !this.config.prices) return null;
    const { value, error } = this.store[`links/${item.media_type}/${item.id}`] || {};
    return value ? value[service.name] || null : error ? null : undefined;
  }

  /** Open a service only after an explicit click, on Android TV with the title if there is a link to it. Wake webOS first when needed. */
  async launch(service, tv, item) {
    const { label, app } = service;
    const android = tv.platform === 'androidtv_remote';
    try {
      let title = null;
      if (android && item && service.titles && this.config.prices) {
        await Promise.race([this.loadLinks(item), new Promise(resolve => setTimeout(resolve, LINK_WAIT))]);
        title = this.titleLink(service, item);
      }
      const link = title || service.link;
      if (android && !link) throw new Error('nothing to open');
      if (!this.isOn(tv)) {
        await this.hass.callService('media_player', 'turn_on', {}, { entity_id: tv.entity_id }, false);
        this.notify(t('{0} wird eingeschaltet …', tv.name));
        const deadline = Date.now() + 75000;
        while (!this.isOn(tv) && Date.now() < deadline) await new Promise(resolve => setTimeout(resolve, 1000));
        if (!this.isOn(tv)) { this.notify(t('{0} reagiert nicht.', tv.name)); return; }
        // webOS reports on slightly before its app launcher is ready.
        await new Promise(resolve => setTimeout(resolve, 2000));
      }
      const [action, data] = android
        ? ['play_media', { media_content_type: 'url', media_content_id: link }] : ['select_source', { source: app }];
      await this.hass.callService('media_player', action, data, { entity_id: tv.entity_id }, false);
      this.notify(t('{0} wird geöffnet: {1}', title ? `${item.title} · ${label}` : label, tv.name));
    } catch {
      this.notify(t('{0} konnte nicht geöffnet werden: {1}', label, tv.name));
    }
  }

  /** Start the scene chosen for the TV, together with a service if there is one to open. */
  async movieNight(tv, service, item) {
    if (service) this.launch(service, tv, item);
    try {
      await this.hass.callService(tv.movie_night.split('.')[0], 'turn_on', {}, { entity_id: tv.movie_night }, false);
    } catch {
      this.notify(t('{0} konnte nicht gestartet werden.', t('Filmabend')));
    }
  }

  go(href) {
    history.pushState(null, '', href);
    window.dispatchEvent(new CustomEvent('location-changed', { detail: { replace: false } }));
  }
  /** Open links to our own pages without reloading Home Assistant. */
  follow(event) {
    if (event.defaultPrevented || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const link = event.composedPath().find(el => el.localName === 'a');
    const href = link?.getAttribute('href');
    if (!href?.startsWith(BASE) || link.target) return;
    event.preventDefault();
    this.go(href);
  }
}
