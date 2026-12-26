import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import test from 'node:test';

globalThis.HTMLElement = class {};
globalThis.document = { createTreeWalker: () => ({}), createComment: () => ({}) };
const base = '../custom_components/media_library/frontend/';
const { discoverQuery, newDiscover, periods } = await import(`${base}discover.js`);
const { pick, tonightOf } = await import(`${base}home.js`);
const { ENGLISH, locale, setLanguage, t } = await import(`${base}i18n.js`);
const { nextBox } = await import(`${base}remote.js`);
const { select } = await import(`${base}library.js`);
const { age, lifeFacts, selectTitles } = await import(`${base}person.js`);
const { airedSeasons, facts } = await import(`${base}parts.js`);
setLanguage('de');

test('the choice for tonight only counts for the same day', () => {
  const items = [{ media_type: 'movie', id: 1 }, { media_type: 'tv', id: 2 }];
  assert.equal(pick(items, '2026-12-26', { date: '2026-12-26', key: 'tv:2' }).id, 2);
  assert.equal(pick(items, '2026-12-27', { date: '2026-12-26', key: 'tv:2' }).id, 1);
  assert.equal(pick(items, '2026-12-26', { date: '2026-12-26', key: 'tv:9' }).id, 1);
  assert.equal(pick([], '2026-12-26', null), undefined);
});

test('another suggestion skips watched titles, starts over at the end and is remembered', () => {
  const saved = {};
  globalThis.localStorage = { getItem: key => saved[key] ?? null, setItem: (key, value) => { saved[key] = value; } };
  const suggestions = [1, 2, 3].map(id => ({ media_type: 'movie', id }));
  const app = { flagsOf: item => ({ watched: item.id === 2 }), requestUpdate() {} };
  const home = { date: '2026-12-26', suggestions };
  const seen = [1, 2, 3].map(() => { const { tonight, next } = tonightOf(app, home); next(); return tonight.id; });
  assert.deepEqual(seen, [1, 3, 1]);
  assert.equal(tonightOf(app, { ...home, suggestions: suggestions.slice(0, 1) }).next, false);
});

test('the library sorts by when a title was added and keeps undated ones last', () => {
  const item = (id, title, flags, media_type = 'movie') => ({ id, title, media_type, flags, services: id === 2 ? ['Netflix'] : [] });
  const items = [
    item(1, 'Alt', { watchlist: true, watchlist_at: null }), item(2, 'Neu', { watchlist: true, watchlist_at: '2026-02-01' }),
    item(3, 'Mitte', { watchlist: true, watchlist_at: '2026-01-01' }, 'tv'), item(4, 'Weg', { watchlist: false }),
  ];
  const ids = state => select(items, 'watchlist', { type: 'all', streamable: false, sort: 'added', ...state }, i => i.flags).map(i => i.id);
  assert.deepEqual(ids({}), [2, 3, 1]);
  assert.deepEqual(ids({ sort: 'title' }), [1, 3, 2]);
  assert.deepEqual(ids({ type: 'tv' }), [3]);
  assert.deepEqual(ids({ streamable: true }), [2]);
});

test('discover sends only the filters in use', () => {
  assert.equal(discoverQuery(newDiscover(), 1), 'type=all&sort=popular&page=1');
  const query = new URLSearchParams(discoverQuery({ ...newDiscover(), period: '1990-1999', services: ['Netflix', 'Disney Plus'] }, 2));
  assert.deepEqual([query.get('from'), query.get('to'), query.get('services')], ['1990-01-01', '1999-12-31', 'Netflix,Disney Plus']);
  assert.deepEqual(periods(2026).slice(2, 5).map(p => p[0]), ['2024-2024', '2020-2029', '2010-2019']);
});

test('only released seasons count as watchable', () => {
  assert.deepEqual(airedSeasons({ seasons: [{ number: 1, date: '2020-01-01' }, { number: 2, date: '2999-01-01' }, { number: 3, date: null }] }), [1]);
});

test('the age counts full years and stops at death', () => {
  assert.equal(age('1980-06-15', '2026-06-14'), 45);
  assert.equal(age('1980-06-15', '2026-06-15'), 46);
  const [born, died, place] = lifeFacts({ birthday: '1930-08-25', deathday: '2020-10-31' }, '2026-01-01');
  assert.deepEqual([born[1].includes('Jahre'), died[1].endsWith('(90\u00a0Jahre)'), place[1]], [false, true, undefined]);
});

test('a person\'s titles can be filtered and sorted without losing the original order', () => {
  const titles = [{ id: 1, media_type: 'movie', date: '2001-01-01' }, { id: 2, media_type: 'tv', date: null }, { id: 3, media_type: 'movie', date: '2020-01-01' }];
  const ids = state => selectTitles(titles, state).map(t => t.id);
  assert.deepEqual(ids({ sort: 'newest' }), [3, 1, 2]);
  assert.deepEqual(ids({ type: 'movie' }), [1, 3]);
  assert.deepEqual(ids({}), [1, 2, 3]);
});

test('arrow keys stay in the line sideways and reach the nearest line up and down', () => {
  const box = (name, left, top, width = 100, height = 150) => ({ name, left, top, right: left + width, bottom: top + height });
  const boxes = [
    box('tab', 0, 0, 80, 44), box('play', 20, 200, 160, 44), box('details', 190, 200, 120, 44),
    box('a1', 0, 300), box('a2', 110, 300), box('a3', 1300, 300), box('b1', 0, 500), box('b2', 110, 500),
  ];
  const go = (name, key) => nextBox(key, boxes.find(b => b.name === name), boxes)?.name;
  assert.deepEqual([go('play', 'ArrowRight'), go('play', 'ArrowDown'), go('details', 'ArrowDown')], ['details', 'a1', 'a2']);
  assert.deepEqual([go('a2', 'ArrowRight'), go('a3', 'ArrowRight'), go('a1', 'ArrowLeft')], ['a3', undefined, undefined]);
  assert.deepEqual([go('b2', 'ArrowUp'), go('a2', 'ArrowUp'), go('play', 'ArrowUp'), go('tab', 'ArrowUp')], ['a2', 'play', 'tab', undefined]);
});

test('every text has an English version, and none is left over', () => {
  const folder = new URL(base, import.meta.url);
  const code = readdirSync(folder).filter(name => name.endsWith('.js') && !['i18n.js', 'lit.js'].includes(name)).map(name => readFileSync(new URL(name, folder), 'utf8')).join('\n');
  const used = new Set([...code.matchAll(/\bt\('([^']+)'/g)].map(match => match[1]));
  assert.deepEqual([...used].filter(text => !(text in ENGLISH)), []);
  assert.deepEqual(Object.keys(ENGLISH).filter(text => !used.has(text)), []);
});

test('German profiles get German, all others English', () => {
  const item = { media_type: 'movie', vote_average: 8.04 };
  assert.deepEqual([t('{0} öffnen', 'Netflix'), facts(item), locale()], ['Netflix öffnen', 'Film · ★\u00a08,0', 'de-AT']);
  setLanguage('en-GB');
  assert.deepEqual([t('{0} öffnen', 'Netflix'), facts(item)], ['Open Netflix', 'Movie · ★\u00a08.0']);
  setLanguage('de');
});

test('the symbol in the sidebar exists', async () => {
  globalThis.window = globalThis;
  globalThis.customElements = { whenDefined: () => new Promise(() => {}) };
  await import(`${base}loader.js`);
  const python = readFileSync(new URL('../custom_components/media_library/__init__.py', import.meta.url), 'utf8');
  const [, set, name] = python.match(/sidebar_icon="([^:]+):([^"]+)"/);
  assert.match((await window.customIcons[set].getIcon(name)).path, /^M/);
});
