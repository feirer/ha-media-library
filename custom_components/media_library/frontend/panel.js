import { MediaLibraryApp } from './app.js';
import { t } from './i18n.js';
import { html, nothing } from './lit.js';
import { styles } from './styles.js';
import { closePeek, openCard, placePeek } from './cover.js';
import { discoverView, loadDiscover, newDiscover } from './discover.js';
import { loadHistory } from './history.js';
import { homeView } from './home.js';
import { libraryView } from './library.js';
import { loadPerson, personView } from './person.js';
import { nextBox } from './remote.js';
import { searchView } from './search.js';
import { titleView } from './title.js';
import { BASE, icon, loadBrands } from './parts.js';

const SCREEN = '/screen';
const EDITS_TEXT = ['ArrowLeft', 'ArrowRight', 'Backspace'];

class MediaLibraryPanel extends MediaLibraryApp {
  static properties = { narrow: { type: Boolean }, route: { attribute: false } };
  static styles = styles;

  discover = newDiscover();
  search = { q: '', type: 'all', hideWatched: false, results: null, error: false };
  library = { type: 'all', streamable: false, sort: 'added', rating: 'all' };
  history = { open: null, found: null, busy: false, off: new Set() };
  trailer = null;
  _scroll = new Map();
  // Position of the focused element by page, for the way back in TV mode.
  _focus = new Map();

  get _route() { return (this.route?.path || '').replace(/\/$/, ''); }
  get _screenPath() { return this._route === SCREEN || this._route.startsWith(`${SCREEN}/`); }
  get path() { return this._screenPath ? this._route.slice(SCREEN.length) : this._route; }

  // --- TV mode: the same pages, operated with a remote ---
  get screen() { return this._screenPath || !!this.config.tv_user; }
  // shortcut: with several Android TV devices this is always the first, add a choice if a second one is used.
  get target() {
    const { tvs } = this.config;
    return this.screen ? tvs.find(tv => tv.platform === 'androidtv_remote') || tvs[0] || null : super.target;
  }
  playTrailer(id) {
    if (this.screen) this.launch({ label: 'YouTube', link: `https://www.youtube.com/watch?v=${id}` }, this.target);
    else { this.trailer = id; this.requestUpdate(); }
  }
  async start() {
    loadBrands(this.hass).then(() => this.requestUpdate());
    await super.start();
    if (!this.config.tv_user) return;
    // Home Assistant's settings do not offer this page as the first one, so the TV's user gets it here.
    const data = { key: 'core' };
    const { value } = await this.hass.callWS({ type: 'frontend/get_user_data', ...data });
    if (!value?.default_panel) this.hass.callWS({ type: 'frontend/set_user_data', ...data, value: { ...value, default_panel: BASE.slice(1) } });
  }
  connectedCallback() {
    super.connectedCallback();
    window.addEventListener('keydown', this._remote);
  }
  disconnectedCallback() {
    super.disconnectedCallback();
    window.removeEventListener('keydown', this._remote);
    this._kiosk(false);
    closePeek(this);
  }
  /** Hide the sidebar of Home Assistant. */
  _kiosk(enable) {
    if (enable === !!this._kioskOn) return;
    this._kioskOn = enable;
    window.dispatchEvent(new CustomEvent('hass-kiosk-mode', { detail: { enable } }));
  }
  _reachable(area) {
    return [...this.renderRoot.querySelectorAll(`${area} :is(a[href], button:not([disabled]), input:not([disabled]))`)].filter(el => el.getClientRects().length);
  }
  _remote = event => {
    if (!this.screen || event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey) return;
    // Leave keys alone that belong to a dialog of Home Assistant.
    if (!event.composedPath().includes(this) && event.composedPath()[0] !== document.body) return;
    const { key } = event;
    const current = this._focused;
    if (current?.type === 'search' && EDITS_TEXT.includes(key)) return;
    if (key === 'Enter' && current?.type === 'checkbox') current.click();
    else if (['Escape', 'Backspace', 'GoBack', 'BrowserBack'].includes(key)) { if (this.path) this.back(); }
    else if (key.startsWith('Arrow')) {
      const elements = [...this._reachable('header'), ...this._reachable('main')];
      const boxes = elements.map(el => el.getBoundingClientRect());
      const next = current ? elements[boxes.indexOf(nextBox(key, boxes[elements.indexOf(current)] || current.getBoundingClientRect(), boxes))] : this._reachable('main')[0];
      next?.focus({ preventScroll: true });
      next?.scrollIntoView({ block: 'center', inline: 'center', behavior: event.repeat ? 'auto' : 'smooth' });
    } else return;
    event.preventDefault();
  };
  // The page itself has the focus until it is known that this is the TV.
  get _focused() {
    const element = this.renderRoot.activeElement;
    return element?.localName === 'main' ? null : element;
  }
  _placeFocus() {
    if (!this._place && this._focused) return;
    const elements = this._reachable('main');
    // While loading there is nothing to focus; the next update tries again.
    if (!elements.length) return;
    this._place = false;
    const element = elements[this._focus.get(this._path)] || elements[0];
    element.focus({ preventScroll: true });
    element.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }

  // --- navigation ---
  go(href) {
    super.go(this._screenPath ? href.replace(BASE, BASE + SCREEN) : href);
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
    this.follow(event);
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
    if (this._entered && this.screen) this._focus.set(this._path, this._reachable('main').indexOf(this.renderRoot.activeElement));
    if (this._entered) { this._scroll.set(this._path, this._scroller.scrollTop); this._moved = true; }
    this._entered = this._restore = true;
    this._path = this.path;
    this.trailer = this.sheet = null;
    closePeek(this);
    const [view, id] = this.path.split('/').filter(Boolean);
    // Posters show how far a title was watched.
    if (view) this.ready.then(() => { if (this.config.history && !this.store.history) loadHistory(this); });
    if (!view) {
      this.load('home', 'home');
      this.ready.then(() => { if (this.config.history) loadHistory(this); });
    }
    else if (view === 'library') { this.load('items', 'items'); if (id === 'history') loadHistory(this); }
    else if (view === 'discover') { if (!this.discover.items) loadDiscover(this); }
    else if (view === 'person' && /^\d+$/.test(id)) loadPerson(this);
    else if ((view === 'movie' || view === 'tv') && /^\d+$/.test(id)) {
      this.load(this.path, `item/${view}/${id}`).then(() => {
        const item = this.store[`/${view}/${id}`].value;
        if (item) this.annotate([...item.related, ...(item.collection?.parts || [])]);
      });
    }
  }

  updated() {
    this._kiosk(this.screen);
    if (this._restore) {
      this._restore = false;
      this._scroller.scrollTop = this._scroll.get(this._path) || 0;
      this._place = this.screen;
      const focus = !this.screen && (this.renderRoot.querySelector('[data-focus]') || this.renderRoot.querySelector('main'));
      if (focus) focus.focus({ preventScroll: true });
    }
    if (this.screen) this._placeFocus();
    this._loadMore();
    if (this.peek?.el.isConnected) placePeek(this.renderRoot, this.peek);
    const more = this.renderRoot.querySelector('#more');
    if (more && !more.open) more.showModal();
    const trailer = this.renderRoot.querySelector('#trailer');
    if (trailer && !trailer.open) trailer.showModal();
  }

  // A row that moves takes its title away from under the open card; on the TV the card follows.
  _scrolled = { capture: true, passive: true, handleEvent: () => { if (this.peek?.tv) placePeek(this.renderRoot, this.peek); else if (this.peek) closePeek(this); } };

  /** Press "load more" shortly before the end of the list comes into view, once per page. */
  _loadMore() {
    const button = this.renderRoot.querySelector('[data-more]:not([disabled])');
    const page = button?.dataset.more;
    if (page === this._more) return;
    this._more = page;
    this._end?.disconnect();
    if (!button) return;
    this._end = new IntersectionObserver(([entry]) => { if (entry.isIntersecting && !button.disabled) button.click(); }, { rootMargin: '600px' });
    this._end.observe(button);
  }

  // --- an update waits for a restart ---
  async _restart() {
    this._restarting = true;
    this.requestUpdate();
    // The new page is only there after the restart.
    this.hass.connection.addEventListener('ready', () => location.reload());
    try {
      await this.hass.callService('homeassistant', 'restart', {}, undefined, false);
    } catch (error) {
      // Losing the connection is what a restart looks like; anything else kept it from happening.
      if (error?.code === 3) return;
      this._restarting = false;
      this.requestUpdate();
      this.notify(t('Der Neustart ging nicht: {0}', error?.message || ''));
    }
  }
  _update() {
    const version = this.config.waiting_version;
    return version && !this.screen ? html`<div class="card tip" role="status"><p>${t('WatchDB {0} ist installiert und läuft nach einem Neustart von Home Assistant.', version)}</p>
      <button class="button" ?disabled=${this._restarting} @click=${this._restart}>${icon('restart')}${this._restarting ? t('Startet neu …') : t('Jetzt neu starten')}</button></div>` : nothing;
  }

  render() {
    if (!this.hass) return nothing;
    const [view = '', id] = this.path.split('/').filter(Boolean);
    const isDetail = ['movie', 'tv', 'person'].includes(view);
    const views = { '': homeView, discover: discoverView, library: libraryView, search: searchView, movie: titleView, tv: titleView, person: personView };
    const tab = (name, label) => html`<a href="${BASE}${name && `/${name}`}" aria-current=${view === name ? 'page' : nothing}>${label}</a>`;
    return html`<div class="app ${this.screen ? 'tv' : ''}" @click=${this._click} @scroll=${this._scrolled} @keydown=${e => { if (e.key === 'Escape') { this._closeMenus(); closePeek(this); } }}>
      <header>
        ${isDetail && !this.screen ? html`<button class="round" aria-label=${t('Zurück')} @click=${this.back}>${icon('arrow-left')}</button>` : nothing}
        ${!isDetail && !this.screen && (this.narrow || this.hass.dockedSidebar === 'always_hidden')
          ? html`<button class="round" aria-label=${t('Menü')} @click=${() => this.dispatchEvent(new CustomEvent('hass-toggle-menu', { bubbles: true, composed: true }))}>${icon('menu')}</button>` : nothing}
        <nav aria-label="WatchDB">${this.screen
          ? html`${tab('', t('Heute Abend'))}${tab('library', t('Merkliste'))}${tab('discover', t('Entdecken'))}${tab('search', t('Suche'))}`
          : html`${tab('', t('Heute Abend'))}${tab('discover', t('Entdecken'))}${tab('library', t('Bibliothek'))}`}</nav>
        ${this.screen ? nothing : html`<a class="round" href="${BASE}/search" aria-label=${t('Suche')} aria-current=${view === 'search' ? 'page' : nothing}>${icon('magnify')}</a>`}
      </header>
      <main tabindex="-1">${this._update()}${(views[view] || homeView)(this, view, id)}</main>
      <footer><a href="https://www.themoviedb.org" target="_blank" rel="noopener"><img src="/media_library/tmdb.svg" alt="TMDB"></a>
        <p>${t('Filmdaten und Bilder von TMDB, Verfügbarkeit von')} <a href="https://www.justwatch.com" target="_blank" rel="noopener">JustWatch</a>.${this.config.prices ? html` ${t('Preise und Titel-Links von')} <a href="https://www.movieofthenight.com/about/api" target="_blank" rel="noopener">Movie of the Night</a>.` : nothing}
          <span lang="en">This product uses TMDB and the TMDB APIs but is not endorsed, certified, or otherwise approved by TMDB.</span></p></footer>
      ${openCard(this)}
      ${this.trailer ? html`<dialog id="trailer" aria-label="Trailer" @close=${() => { this.trailer = null; this.requestUpdate(); }}>
        <form method="dialog"><button class="round" aria-label=${t('Trailer schließen')}>${icon('close')}</button></form>
        <iframe src="https://www.youtube-nocookie.com/embed/${this.trailer}?autoplay=1" title="Trailer" allow="autoplay; fullscreen; encrypted-media" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe>
      </dialog>` : nothing}
    </div>`;
  }
}
// After an update an open tab still has the old page until it is reloaded.
if (!customElements.get('media-library-panel')) customElements.define('media-library-panel', MediaLibraryPanel);
