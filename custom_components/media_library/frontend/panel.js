import { LitElement, html, nothing } from './lit.js';
import { styles } from './styles.js';
import { discoverView, loadDiscover, newDiscover } from './discover.js';
import { homeView } from './home.js';
import { libraryView } from './library.js';
import { loadPerson, personView } from './person.js';
import { searchView } from './search.js';
import { titleView } from './title.js';
import { BASE, icon, keyOf } from './parts.js';

const TARGET_KEY = 'media-library-target';
const EMPTY = { services: [], tvs: [], genres: { movie: [], tv: [] } };
const NO_FLAGS = { watchlist: false, watched: false, ownership: [], seasons: [] };

class MediaLibraryPanel extends LitElement {
  static properties = { narrow: { type: Boolean }, route: { attribute: false } };
  static styles = styles;

  // Loaded responses by name: { value, error, loading }
  store = {};
  // Flags changed on this page; they win over the copies inside loaded responses.
  flags = new Map();
  // Services by title, for responses that come without them.
  services = new Map();
  discover = newDiscover();
  search = { q: '', type: 'all', hideWatched: false, results: null, error: false };
  library = { type: 'all', streamable: false, sort: 'added' };
  trailer = null;
  _scroll = new Map();
  _saves = new Map();

  // Home Assistant replaces `hass` on every state change in the house; only redraw for the TVs.
  set hass(hass) {
    const old = this._hass;
    this._hass = hass;
    if (!old) this.load('config', 'config');
    if (!old || old.dockedSidebar !== hass.dockedSidebar || this.config.tvs.some(tv => old.states[tv.entity_id] !== hass.states[tv.entity_id])) this.requestUpdate();
  }
  get hass() { return this._hass; }
  get config() { return this.store.config?.value || EMPTY; }
  get path() { return (this.route?.path || '').replace(/\/$/, ''); }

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
  appName(service) { return this.config.services.find(s => s.name === service)?.app || service; }

  /** Fetch the services of titles whose response did not include them. */
  async annotate(items) {
    const keys = [...new Set(items.filter(i => !i.services && !this.services.has(keyOf(i))).map(keyOf))];
    keys.forEach(key => this.services.set(key, []));
    for (let i = 0; i < keys.length; i += 40) {
      const part = keys.slice(i, i + 40);
      try {
        const found = await this.api(`availability?ids=${part.join(',')}`);
        part.forEach(key => found[key] ? this.services.set(key, found[key]) : this.services.delete(key));
      } catch { part.forEach(key => this.services.delete(key)); }
      this.requestUpdate();
    }
  }

  /** Save personal flags; shows them at once and goes back if saving fails. */
  async setFlags(item, changes) {
    const key = keyOf(item);
    const before = this.flagsOf(item);
    const run = {};
    this._saves.set(key, run);
    this.flags.set(key, { ...before, ...changes });
    this.requestUpdate();
    try {
      const saved = await this.hass.callApi('POST', `media_library/item/${item.media_type}/${item.id}`, changes);
      if (this._saves.get(key) === run) this.flags.set(key, saved);
    } catch {
      if (this._saves.get(key) === run) this.flags.set(key, before);
      this.notify('Speichern fehlgeschlagen.');
    }
    this.requestUpdate();
  }

  notify(message) {
    this.dispatchEvent(new CustomEvent('hass-notification', { detail: { message }, bubbles: true, composed: true }));
  }

  // --- where to watch ---
  get target() {
    const saved = localStorage.getItem(TARGET_KEY);
    const tvs = this.config.tvs;
    return saved === 'browser' ? null : tvs.find(tv => tv.entity_id === saved) || tvs[0] || null;
  }
  setTarget(value) { localStorage.setItem(TARGET_KEY, value); this.requestUpdate(); }
  isOn(tv) { return !['off', 'standby', 'unavailable', 'unknown', undefined].includes(this.hass.states[tv.entity_id]?.state); }

  async launch(app, tv) {
    try {
      await this.hass.callService('media_player', 'select_source', { source: app }, { entity_id: tv.entity_id }, false);
      this.notify(`${app} wird geöffnet: ${tv.name}`);
    } catch {
      this.notify(`${app} konnte nicht geöffnet werden: ${tv.name}`);
    }
  }

  // --- navigation ---
  go(href) {
    history.pushState(null, '', href);
    window.dispatchEvent(new CustomEvent('location-changed', { detail: { replace: false } }));
  }
  back() {
    // Opened directly, there is no page of ours to go back to.
    if (this._moved) history.back(); else this.go(BASE);
  }
  _closeMenus(keep = []) {
    this.renderRoot.querySelectorAll('.menu[open]').forEach(menu => { if (!keep.includes(menu)) menu.open = false; });
  }
  _click(event) {
    this._closeMenus(event.composedPath());
    if (event.defaultPrevented || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const link = event.composedPath().find(el => el.localName === 'a');
    const href = link?.getAttribute('href');
    if (!href?.startsWith(BASE) || link.target) return;
    event.preventDefault();
    this.go(href);
  }
  get _scroller() {
    for (let el = this; el; el = el.assignedSlot || el.parentNode || el.host) {
      if (el instanceof Element && el.scrollHeight > el.clientHeight && /auto|scroll/.test(getComputedStyle(el).overflowY)) return el;
    }
    return document.scrollingElement;
  }

  willUpdate(changed) {
    if (!this.hass || (!changed.has('route') && this._entered)) return;
    if (this._entered && this._path === this.path) return;
    if (this._entered) { this._scroll.set(this._path, this._scroller.scrollTop); this._moved = true; }
    this._entered = this._restore = true;
    this._path = this.path;
    this.trailer = null;
    const [view, id] = this.path.split('/').filter(Boolean);
    if (!view) this.load('home', 'home');
    else if (view === 'library') this.load('items', 'items');
    else if (view === 'discover') { if (!this.discover.items) loadDiscover(this); }
    else if (view === 'person' && /^\d+$/.test(id)) loadPerson(this);
    else if ((view === 'movie' || view === 'tv') && /^\d+$/.test(id)) this.load(this.path, `item/${view}/${id}`).then(() => {
      const item = this.store[`/${view}/${id}`].value;
      if (item) this.annotate([...item.related, ...(item.collection?.parts || [])]);
    });
  }

  updated() {
    if (this._restore) {
      this._restore = false;
      this._scroller.scrollTop = this._scroll.get(this._path) || 0;
      const focus = this.renderRoot.querySelector('[data-focus]') || this.renderRoot.querySelector('main');
      focus?.focus({ preventScroll: true });
    }
    const trailer = this.renderRoot.querySelector('#trailer');
    if (trailer && !trailer.open) trailer.showModal();
  }

  render() {
    if (!this.hass) return nothing;
    const [view = '', id] = this.path.split('/').filter(Boolean);
    const isDetail = ['movie', 'tv', 'person'].includes(view);
    const views = { '': homeView, discover: discoverView, library: libraryView, search: searchView, movie: titleView, tv: titleView, person: personView };
    const tab = (name, label) => html`<a href="${BASE}${name && `/${name}`}" aria-current=${view === name ? 'page' : nothing}>${label}</a>`;
    return html`<div class="app" @click=${this._click} @keydown=${e => { if (e.key === 'Escape') this._closeMenus(); }}>
      <header>
        ${isDetail ? html`<button class="round" aria-label="Zurück" @click=${this.back}>${icon('arrow-left')}</button>` : nothing}
        ${!isDetail && (this.narrow || this.hass.dockedSidebar === 'always_hidden')
          ? html`<button class="round" aria-label="Menü" @click=${() => this.dispatchEvent(new CustomEvent('hass-toggle-menu', { bubbles: true, composed: true }))}>${icon('menu')}</button>` : nothing}
        <nav aria-label="Film & Serien">${tab('', 'Heute Abend')}${tab('discover', 'Entdecken')}${tab('library', 'Bibliothek')}</nav>
        <a class="round" href="${BASE}/search" aria-label="Suche" aria-current=${view === 'search' ? 'page' : nothing}>${icon('magnify')}</a>
      </header>
      <main tabindex="-1">${(views[view] || homeView)(this, view, id)}</main>
      <footer><a href="https://www.themoviedb.org" target="_blank" rel="noopener"><img src="/media_library/tmdb.svg" alt="TMDB"></a>
        <p>Filmdaten und Bilder von TMDB, Verfügbarkeit von <a href="https://www.justwatch.com" target="_blank" rel="noopener">JustWatch</a>.
          <span lang="en">This product uses TMDB and the TMDB APIs but is not endorsed, certified, or otherwise approved by TMDB.</span></p></footer>
      ${this.trailer ? html`<dialog id="trailer" aria-label="Trailer" @close=${() => { this.trailer = null; this.requestUpdate(); }}>
        <form method="dialog"><button class="round" aria-label="Trailer schließen">${icon('close')}</button></form>
        <iframe src="https://www.youtube-nocookie.com/embed/${this.trailer}?autoplay=1" title="Trailer" allow="autoplay; fullscreen; encrypted-media" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe>
      </dialog>` : nothing}
    </div>`;
  }
}
customElements.define('media-library-panel', MediaLibraryPanel);
