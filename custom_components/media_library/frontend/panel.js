import { MediaLibraryApp } from './app.js';
import { html, nothing } from './lit.js';
import { styles } from './styles.js';
import { discoverView, loadDiscover, newDiscover } from './discover.js';
import { homeView } from './home.js';
import { libraryView } from './library.js';
import { loadPerson, personView } from './person.js';
import { searchView } from './search.js';
import { titleView } from './title.js';
import { BASE, icon } from './parts.js';

class MediaLibraryPanel extends MediaLibraryApp {
  static properties = { narrow: { type: Boolean }, route: { attribute: false } };
  static styles = styles;

  discover = newDiscover();
  search = { q: '', type: 'all', hideWatched: false, results: null, error: false };
  library = { type: 'all', streamable: false, sort: 'added' };
  trailer = null;
  _scroll = new Map();

  get path() { return (this.route?.path || '').replace(/\/$/, ''); }

  // --- navigation ---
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
