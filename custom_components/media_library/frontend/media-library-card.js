class MediaLibraryCard extends HTMLElement {
  setConfig(config) { this.config = config || {}; this._render(); }
  set hass(hass) { this._hass = hass; if (!this._loaded) this._loadSaved(); }
  connectedCallback() { this._render(); }
  getCardSize() { return 8; }
  _render() {
    this.innerHTML = `<ha-card header="Film & Serien"><div class="wrap">
      <div class="search"><ha-textfield id="query" label="Filme und Serien suchen" placeholder="z. B. Herr der Ringe"></ha-textfield><mwc-button id="go" raised>Suchen</mwc-button></div>
      <div class="filters"><mwc-button id="all">Alle</mwc-button><mwc-button id="watch">Merkliste</mwc-button><mwc-button id="owned">In meiner Sammlung</mwc-button></div>
      <div id="status" class="status">Suche durch TMDB · Verfügbarkeit für Österreich</div><div id="results" class="results"></div>
    </div></ha-card>`;
    this.querySelector('#go').onclick = () => this._search();
    this.querySelector('#query').addEventListener('keydown', e => { if (e.key === 'Enter') this._search(); });
    this.querySelector('#all').onclick = () => this._show(this._results || []);
    this.querySelector('#watch').onclick = () => this._show((this._saved || []).filter(i => i.watchlist));
    this.querySelector('#owned').onclick = () => this._show((this._saved || []).filter(i => i.ownership));
  }
  async _api(method, path, body) { return this._hass.callApi(method, path, body); }
  async _loadSaved() { if (!this._hass) return; this._loaded=true; try { this._saved=(await this._api('GET','media_library/items')).items || []; } catch(e) { this._saved=[]; } }
  async _search() { const q=this.querySelector('#query').value.trim(); if(q.length<2) return; this._status('Suche läuft …'); try { this._results=(await this._api('GET',`media_library/search?q=${encodeURIComponent(q)}`)).results || []; this._show(this._results); } catch(e) { this._status('Suche fehlgeschlagen – TMDB-Key oder Verbindung prüfen.'); } }
  _status(text) { const el=this.querySelector('#status'); if(el) el.textContent=text; }
  _show(items) { const target=this.querySelector('#results'); if(!target) return; this._status(items.length ? `${items.length} Treffer` : 'Keine Treffer'); target.innerHTML=items.map(x=>`<article data-type="${x.media_type}" data-id="${x.id}"><img src="${x.poster_path ? 'https://image.tmdb.org/t/p/w342'+x.poster_path : ''}" alt=""><div><b>${this._esc(x.title)}</b><small>${x.media_type==='tv'?'Serie':'Film'} · ${(x.date||'').slice(0,4)} · ★ ${(x.vote_average||0).toFixed(1)}</small><p>${this._esc(x.overview||'')}</p><mwc-button class="watch">${x.flags?.watchlist?'Von Merkliste entfernen':'Merken'}</mwc-button><mwc-button class="bluray">${x.flags?.ownership==='blu_ray'?'Blu-ray ✓':'Blu-ray'}</mwc-button></div></article>`).join(''); target.querySelectorAll('article').forEach(el=>{ const item=items.find(x=>String(x.id)===el.dataset.id && x.media_type===el.dataset.type); el.querySelector('.watch').onclick=()=>this._flag(item,{watchlist:!item.flags?.watchlist}); el.querySelector('.bluray').onclick=()=>this._flag(item,{ownership:item.flags?.ownership==='blu_ray'?null:'blu_ray'}); }); }
  async _flag(item, change) { try { const f=await this._api('POST',`media_library/item/${item.media_type}/${item.id}`,change); item.flags=f; this._show(this._results || []); await this._loadSaved(); } catch(e) { this._status('Speichern fehlgeschlagen.'); } }
  _esc(s) { const d=document.createElement('div'); d.textContent=s; return d.innerHTML; }
  static get styles() { return ''; }
}
customElements.define('media-library-card', MediaLibraryCard);
window.customCards = window.customCards || [];
window.customCards.push({type:'media-library-card',name:'Media Library',description:'TMDB film and series search with personal lists'});
