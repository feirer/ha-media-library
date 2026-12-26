import { MediaLibraryApp } from './app.js';
import { tonightOf } from './home.js';
import { t } from './i18n.js';
import { css, html, nothing } from './lit.js';
import { BASE, facts, hrefOf, icon, image, message, watchButtons } from './parts.js';
import { styles } from './styles.js';

const REFRESH = 30 * 60 * 1000;

/** Tonight's title for any dashboard. */
class MediaLibraryCard extends MediaLibraryApp {
  static styles = [styles, css`
    :host{--round:var(--fluvy-radius-card,var(--ha-card-border-radius,12px));height:100%;min-height:0;background:none}
    .box{container-type:inline-size;height:100%}
    .stage,.stage.picture{height:100%;min-height:220px;overflow:hidden}.onstage{padding:16px}
    .words{gap:4px;width:100%}.eyebrow,.facts{font-size:13px}h2{font-size:20px;line-height:1.25;text-wrap:balance}
    h2 a::after{content:"";position:absolute;inset:0}h2 a:focus-visible{outline:none}.stage:has(h2 a:focus-visible){outline:3px solid var(--accent);outline-offset:2px}
    .actions{position:relative;margin-top:8px;flex-wrap:nowrap;pointer-events:none}.actions>*{pointer-events:auto}.actions>.hint{flex:1;pointer-events:none}
    .actions .button{min-width:0}.actions .round{margin-left:auto;padding:0;border-radius:50%}
    .stage:not(.picture) .message{flex:1}
    @container(max-width:260px){h2{font-size:17px}.actions{flex-wrap:wrap}.actions .button:not(.round){padding:4px 14px;font-size:13px;line-height:1.25}.actions .main ha-icon{display:none}}
  `];

  setConfig(config) { this.config_ = config; }
  getCardSize() { return 4; }
  getGridOptions() { return { columns: 12, min_columns: 6 }; }
  static getStubConfig() { return {}; }

  start() { if (this.isConnected) this.refresh(); }
  refresh() {
    this.load('config', 'config');
    this.load('home', 'home');
  }
  // Wall tablets stay open for days, so look for a new day now and then.
  connectedCallback() {
    super.connectedCallback();
    if (this.hass) this.refresh();
    this._timer = setInterval(() => this.refresh(), REFRESH);
  }
  disconnectedCallback() {
    super.disconnectedCallback();
    clearInterval(this._timer);
  }

  render() {
    const { value: home, error } = this.store.home || {};
    if (!home) return this.box(error ? message(t('Filmvorschlag nicht verfügbar.'), () => this.refresh()) : nothing);
    const { tonight, next } = tonightOf(this, home);
    if (!tonight) return this.box(html`<div class="message"><p>${t('Noch kein Vorschlag für heute.')}</p><a class="button" href="${BASE}/search">${icon('magnify')}${t('Titel suchen')}</a></div>`);
    return this.box(html`<div class="onstage"><div class="words">
      <p class="eyebrow">${t('Heute Abend')}</p>
      <h2><a href=${hrefOf(tonight)}>${tonight.title}</a></h2>
      <p class="facts">${facts(tonight)}</p>
      <div class="actions">${watchButtons(this, tonight, true)}
        ${next ? html`<button class="button round" aria-label=${t('Anderer Vorschlag')} title=${t('Anderer Vorschlag')} @click=${next}>${icon('shuffle-variant')}</button>` : nothing}</div>
    </div></div>`, tonight.backdrop_path);
  }
  box(content, picture) {
    return html`<div class="box" @click=${this.follow}><div class="stage ${picture ? 'picture' : ''}">
      ${picture ? html`<img class="backdrop" src=${image(picture, 'w780')} alt="">` : nothing}${content}</div></div>`;
  }
}

if (!customElements.get('media-library-card')) customElements.define('media-library-card', MediaLibraryCard);
(window.customCards ||= []).push({ type: 'media-library-card', get name() { return t('Film & Serien'); }, get description() { return t('Ein Vorschlag für heute Abend'); } });
