class MediaLibraryCard extends HTMLElement {
  setConfig(config) { this.config = config || {}; this._render(); }
  set hass(hass) { this._hass = hass; if (!this._loaded) this._loadSaved(); }
  connectedCallback() { this._render(); }
  getCardSize() { return 8; }
  _render() {
    this.innerHTML = `<ha-card header="Film & Serien"><style>
      .wrap{padding:16px}.search{display:flex;gap:8px;align-items:center}.search input{flex:1;min-width:0;padding:10px 12px;border:1px solid var(--divider-color);border-radius:8px;background:var(--card-background-color);color:var(--primary-text-color);font:inherit}.filters{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0}.ml-button{padding:8px 12px;border:0;border-radius:8px;background:var(--primary-color);color:var(--text-primary-color);font:inherit;cursor:pointer}.filters .ml-button{background:var(--secondary-background-color);color:var(--primary-text-color)}.status{color:var(--secondary-text-color);margin:8px 0}.results{display:grid;gap:12px}.results article{display:grid;grid-template-columns:74px 1fr;gap:12px;border-top:1px solid var(--divider-color);padding-top:12px}.results img{width:74px;height:111px;object-fit:cover;border-radius:6px;background:var(--secondary-background-color)}.results b,.results small{display:block}.results small{color:var(--secondary-text-color);margin-top:3px}.results p{margin:7px 0;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}.results article .ml-button{margin:2px 6px 2px 0;padding:6px 9px;font-size:.9em}@media(max-width:500px){.search{flex-wrap:wrap}.search input{width:100%}.results article{grid-template-columns:58px 1fr}.results img{width:58px;height:87px}}</style>
      <div class="wrap"><div class="search"><input id="query" type="search" placeholder="Filme und Serien suchen, z. B. Herr der Ringe" aria-label="Filme und Serien suchen"><button class="ml-button" id="go">Suchen</button></div>
      <div class="filters"><button class="ml-button" id="all">Alle</button><button class="ml-button" id="watch">Merkliste</button><button class="ml-button" id="owned">In meiner Sammlung</button></div>
      <div id="status" class="status">Suche durch TMDB · Verfügbarkeit für Österreich</div><div id="results" class="results"></div></div></ha-card>`;
    this.querySelector('#go').onclick = () => this._search();
    this.querySelector('#query').addEventListener('keydown', e => { if (e.key === 'Enter') this._search(); });
    this.querySelector('#all').onclick = () => this._show(this._results || []);
    this.querySelector('#watch').onclick = async () => { await this._loadSaved(); this._show((this._saved || []).filter(i => i.flags?.watchlist)); };
    this.querySelector('#owned').onclick = async () => { await this._loadSaved(); this._show((this._saved || []).filter(i => i.flags?.ownership)); };
  }
  async _api(method, path, body) { return this._hass.callApi(method, path, body); }
  async _loadSaved() { if (!this._hass) return []; this._loaded=true; try { this._saved=(await this._api('GET','media_library/items')).items || []; } catch(e) { this._saved=[]; } return this._saved; }
  async _search() { const q=this.querySelector('#query').value.trim(); if(q.length<2) { this._status('Bitte mindestens zwei Zeichen eingeben.'); return; } this._status('Suche läuft …'); try { this._results=(await this._api('GET',`media_library/search?q=${encodeURIComponent(q)}`)).results || []; this._show(this._results); } catch(e) { this._status('Suche fehlgeschlagen – TMDB-Key oder Verbindung prüfen.'); } }
  _status(text) { const el=this.querySelector('#status'); if(el) el.textContent=text; }
  _show(items) { const target=this.querySelector('#results'); if(!target) return; this._status(items.length ? `${items.length} Treffer` : 'Keine Treffer'); target.innerHTML=items.map(x=>`<article data-type="${x.media_type}" data-id="${x.id}"><img src="${x.poster_path ? 'https://image.tmdb.org/t/p/w342'+x.poster_path : ''}" alt=""><div><b>${this._esc(x.title)}</b><small>${x.media_type==='tv'?'Serie':'Film'} · ${(x.date||'').slice(0,4)} · ★ ${(x.vote_average||0).toFixed(1)}</small><p>${this._esc(x.overview||'')}</p><button class="ml-button watch">${x.flags?.watchlist?'Von Merkliste entfernen':'Merken'}</button><button class="ml-button bluray">${x.flags?.ownership==='blu_ray'?'Blu-ray ✓':'Blu-ray'}</button></div></article>`).join(''); target.querySelectorAll('article').forEach(el=>{ const item=items.find(x=>String(x.id)===el.dataset.id && x.media_type===el.dataset.type); el.querySelector('.watch').onclick=()=>this._flag(item,{watchlist:!item.flags?.watchlist}); el.querySelector('.bluray').onclick=()=>this._flag(item,{ownership:item.flags?.ownership==='blu_ray'?null:'blu_ray'}); }); }
  async _flag(item, change) { try { const f=await this._api('POST',`media_library/item/${item.media_type}/${item.id}`,change); item.flags=f; this._show(this._results || []); await this._loadSaved(); } catch(e) { this._status('Speichern fehlgeschlagen.'); } }
  _esc(s) { const d=document.createElement('div'); d.textContent=s; return d.innerHTML; }
}
customElements.define('media-library-card', MediaLibraryCard);
window.customCards = window.customCards || [];
window.customCards.push({type:'media-library-card',name:'Media Library',description:'TMDB film and series search with personal lists'});
