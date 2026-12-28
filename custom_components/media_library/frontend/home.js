import { historyRows } from './history.js';
import { t } from './i18n.js';
import { html, nothing } from './lit.js';
import { coverRow } from './cover.js';
import { facts, failed, hrefOf, icon, keyOf, message, stage, waiting, watchButtons } from './parts.js';

const CHOICE_KEY = 'media-library-tonight';

/** Today's title; only "Anderer Vorschlag" changes it, also after a reload. */
export function pick(suggestions, date, saved) {
  if (saved?.date !== date) return suggestions[0];
  return suggestions.find(item => keyOf(item) === saved.key) || suggestions[0];
}

const savedChoice = () => { try { return JSON.parse(localStorage.getItem(CHOICE_KEY)); } catch { return null; } };

/** The title for tonight, shared by the page and the dashboard card. */
export function tonightOf(app, home) {
  const suggestions = home.suggestions.filter(item => !app.flagsOf(item).watched);
  const tonight = pick(suggestions, home.date, savedChoice());
  const next = suggestions.length > 1 && (() => {
    const item = suggestions[(suggestions.indexOf(tonight) + 1) % suggestions.length];
    localStorage.setItem(CHOICE_KEY, JSON.stringify({ date: home.date, key: keyOf(item) }));
    app.requestUpdate();
  });
  return { tonight, next };
}

export function homeView(app) {
  const { value: home, error } = app.store.home || {};
  if (!home) return error ? failed(() => app.load('home', 'home')) : waiting();
  const open = item => !app.flagsOf(item).watched;
  const { tonight, next } = tonightOf(app, home);
  const rows = home.rows
    .map(row => ({ ...row, items: row.items.filter(item => open(item) && (row.id !== 'watchlist' || app.flagsOf(item).watchlist) && (row.id !== 'tips' || (app.flagsOf(item).tip && !app.flagsOf(item).watchlist))) }))
    .filter(row => row.items.length);
  const from = new Set(home.rows.find(row => row.id === 'tips')?.items.map(item => item.flags.tip.from));
  const titles = {
    tips: from.size === 1 && [...from][0] ? t('Tipps von {0}', [...from][0]) : t('Tipps für dich'),
    watchlist: t('Merkliste, jetzt streambar'), popular: t('Beliebt bei deinen Diensten'),
    new: t('Neu erschienen'), similar: t('Weil du „{0}“ gesehen hast', home.last_seen),
  };
  const { started, played } = historyRows(app);
  if (!tonight && !rows.length && !started && !played) return message(t('Noch keine Vorschläge. Suche einen Titel und merke ihn dir.'));
  return html`${tonight ? stage(tonight, html`<div class="words">
      <p class="eyebrow">${home.from_watchlist ? t('Von deiner Merkliste') : t('Beliebt bei deinen Diensten')}</p>
      <h1>${tonight.title}</h1><p class="facts">${facts(tonight)}</p>
      <div class="actions">${watchButtons(app, tonight, app.screen)}<a class="button" href=${hrefOf(tonight)}>${icon('information-outline')}${t('Details')}</a>
        ${next ? html`<button class="button" @click=${next}>${icon('shuffle-variant')}${t('Anderer Vorschlag')}</button>` : nothing}</div></div>`) : nothing}
    ${started || nothing}
    ${rows.map(row => coverRow(app, titles[row.id], row.items, { list: row.id, note: row.id === 'tips' ? item => item.flags.tip.text : undefined }))}
    ${played || nothing}`;
}
