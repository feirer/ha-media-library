import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import test from 'node:test';

globalThis.HTMLElement = class {};
globalThis.document = { createTreeWalker: () => ({}), createComment: () => ({}) };
const base = '../custom_components/media_library/frontend/';
const { known } = await import(`${base}cover.js`);
const { discoverQuery, newDiscover, periods } = await import(`${base}discover.js`);
const { chosen, groups, recent } = await import(`${base}history.js`);
const { pick, tonightOf } = await import(`${base}home.js`);
const { ENGLISH, locale, setLanguage, t } = await import(`${base}i18n.js`);
const { nextBox } = await import(`${base}remote.js`);
const { select } = await import(`${base}library.js`);
const { age, lifeFacts, selectTitles } = await import(`${base}person.js`);
const { airedSeasons, dayOf, duration, elsewhere, facts, ownSeason, ownedAs, opensLabel, ownedShort, serviceIcon } = await import(`${base}parts.js`);
const { MediaLibraryApp, undoOf } = await import(`${base}app.js`);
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

test('episodes without an assignment are grouped by series and service', () => {
  const episode = (provider, show_title, n) => ({ provider, media_type: 'tv', show_title, title: `Folge ${n}` });
  const found = groups([episode('prime', 'A', 1), episode('prime', 'A', 2), episode('netflix', 'A', 1), { provider: 'prime', media_type: 'movie', title: 'A' }, { provider: 'prime', media_type: null, title: 'B' }, { provider: 'prime', media_type: 'tv', show_title: null }]);
  assert.deepEqual(found.map(g => [g.provider, g.media_type, g.name, g.count]), [['prime', 'tv', 'A', 2], ['netflix', 'tv', 'A', 1], ['prime', 'movie', 'A', 1]]);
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

test('a season is owned on its own, and a whole series can lose one', () => {
  const one = ownSeason({}, 'amazon_digital', 1, true, [1, 2, 3]);
  assert.deepEqual(one, { ownership: ['amazon_digital'], ownership_seasons: { amazon_digital: [1] } });
  assert.deepEqual(ownedAs(one), ['Amazon Prime Video – digital gekauft · Staffel 1']);
  assert.deepEqual(ownSeason(one, 'amazon_digital', 1, false, [1, 2, 3]), { ownership: [], ownership_seasons: {} });
  assert.deepEqual(ownSeason({ ownership: ['blu_ray'] }, 'blu_ray', 2, false, [1, 2, 3]).ownership_seasons, { blu_ray: [1, 3] });
  const offers = { stream: [], rent: ['A'], buy: ['A', 'B'] };
  assert.equal(elsewhere(offers), 'Leihen: A · Kaufen: A, B');
  assert.equal(elsewhere(offers, { buy: { amount: 9.9, currency: 'EUR', service: 'B' } }).replace(/\s/g, ' '), 'Leihen: A · Kaufen ab € 9,90 bei B');
});

test('badges are short and use icons only where Home Assistant has one', () => {
  const services = ['Netflix', 'Apple TV Plus', 'YouTube Premium', 'Amazon Prime Video', 'Disney Plus', 'Joyn'];
  const flags = { ownership: ['blu_ray', 'amazon_digital'], ownership_seasons: { amazon_digital: [1, 3], other: [2] } };
  assert.deepEqual(ownedShort(flags), [['Blu-ray', 'disc'], ['Digital · S1, 3', 'tag']]);
  assert.deepEqual(ownedShort({}), []);
  assert.deepEqual(services.map(name => serviceIcon(name, false)), ['mdi:netflix', 'mdi:apple', 'mdi:youtube', undefined, undefined, undefined]);
  assert.deepEqual(services.map(name => serviceIcon(name, true)), ['phu:netflix', 'phu:apple-tv', 'mdi:youtube', 'phu:prime-video', 'phu:disney-plus', undefined]);
});

test('the open card tells everything known about a title, and nothing else', () => {
  const app = { config: {}, flagsOf: item => item.flags };
  const texts = (flags, more) => known(app, { media_type: 'tv', id: 1, flags, ...more }).map(([, text]) => text);
  assert.deepEqual(texts({}), []);
  assert.deepEqual(texts({ watched: true, watched_at: '2026-07-02T12:00:00Z', tip: { text: 'Schau!' } }), ['Gesehen am 2. Juli 2026']);
  assert.deepEqual(texts({ seasons: [1, 2], ownership: ['blu_ray'], notify: true, tip: { from: 'Jasper', text: 'Schau!' } }, { season_count: 4 }),
    ['2 von 4 Staffeln', 'In deinem Besitz: Blu-ray', 'Du bekommst Bescheid', 'Tipp von Jasper: Schau!']);
});

test('taking a change back restores everything that went with it', () => {
  const before = { watchlist: true, watchlist_at: 'a', watched: true, watched_at: 'b', seasons: [1], rating: 'up', notify: true };
  assert.deepEqual(undoOf(before, { watched: false, seasons: [] }), { watched: true, watched_at: 'b', seasons: [1], rating: 'up' });
  assert.deepEqual(undoOf(before, { watchlist: false }), { watchlist: true, watchlist_at: 'a' });
});

test('the day a title was watched is the one where the user is', () => {
  const zone = process.env.TZ;
  process.env.TZ = 'Europe/Vienna';
  assert.equal(dayOf('2026-07-01T22:30:00+00:00'), '2026-07-02');
  assert.equal(dayOf(new Date('2026-07-02T12:00').toISOString()), '2026-07-02');
  if (zone === undefined) delete process.env.TZ; else process.env.TZ = zone;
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

test('titles that were switched off are sent as left out', () => {
  assert.deepEqual(chosen([{ media_type: 'movie', id: 1, title: 'A' }, { media_type: 'tv', id: 1 }], new Set(['tv:1'])), [
    { media_type: 'movie', tmdb_id: 1, take: true }, { media_type: 'tv', tmdb_id: 1, take: false },
  ]);
});

test('watched titles can be filtered by the own rating', () => {
  const item = (id, flags) => ({ id, title: String(id), media_type: 'movie', flags });
  const items = [item(1, { watched: true, rating: 'up' }), item(2, { watched: true }), item(3, { seasons: [1] }), item(4, { watched: true, rating: 'down', ownership: ['other'] })];
  const ids = (rating, part = 'watched') => select(items, part, { type: 'all', streamable: false, sort: 'title', rating }, i => i.flags).map(i => i.id);
  assert.deepEqual([ids('all'), ids('up'), ids('none'), ids('up', 'ownership')], [[1, 2, 3, 4], [1], [2], [4]]);
});

test('a duration is shown in hours and minutes', () => {
  assert.deepEqual([45, 60, 115].map(duration), ['45 min', '1 h 0 min', '1 h 55 min']);
});

test('the start page shows each started title once', () => {
  const started = (id, ended_at, progress = 40) => ({ media_type: 'tv', id, ended_at, progress });
  const found = recent({
    in_progress: [started(1, '2026-12-01'), started(1, '2026-12-03'), started(2, '2026-12-04'), started(3, '2026-12-05', 2), started(undefined, '2026-12-06')],
    played: [{ media_type: 'movie', id: 1 }],
  });
  assert.deepEqual(found.started.map(i => [i.id, i.ended_at]), [[2, '2026-12-04'], [1, '2026-12-03']]);
  assert.deepEqual(found.played.map(i => i.id), [1]);
});

// The page without a browser: what it asks our API for and which actions it calls.
function onTv(links, { platform = 'androidtv_remote', prices = true } = {}) {
  const tv = { entity_id: 'media_player.tv', name: 'TV', platform };
  const app = Object.create(MediaLibraryApp.prototype);
  const log = { asked: [], played: [], said: [] };
  Object.assign(app, {
    store: { config: { value: { services: [], tvs: [tv], prices } } }, _links: new Map(), requestUpdate() {}, notify: text => log.said.push(text),
    api: async path => { log.asked.push(path); if (!links) throw new Error('502'); return links; },
  });
  app._hass = { states: { 'media_player.tv': { state: 'on' } }, callService: async (domain, action, data) => { log.played.push([action, data.media_content_id || data.source]); } };
  return { app, tv, log };
}
const NETFLIX = { name: 'Netflix', label: 'Netflix', app: 'Netflix', link: 'netflix://', titles: true };
const DUNE = { media_type: 'movie', id: 1, title: 'Dune' };
const TITLE = 'https://www.netflix.com/title/123?source=30';

test('Android TV opens the title if there is a link to it, and asks for it once', async () => {
  const { app, tv, log } = onTv({ Netflix: TITLE });
  assert.equal(opensLabel(app, DUNE, NETFLIX, tv), 'Netflix');
  await Promise.all([app.loadLinks(DUNE), app.launch(NETFLIX, tv, DUNE)]);
  assert.deepEqual([log.played, log.asked], [[['play_media', TITLE]], ['links/movie/1']]);
  assert.deepEqual([opensLabel(app, DUNE, NETFLIX, tv), log.said], ['Titel auf Netflix', ['Dune · Netflix wird geöffnet: TV']]);
});

test('without a link to the title the app opens as before', async () => {
  for (const [links, options] of [[{}, {}], [null, {}], [{ Netflix: TITLE }, { prices: false }]]) {
    const { app, tv, log } = onTv(links, options);
    await app.launch(NETFLIX, tv, DUNE);
    assert.deepEqual([log.played, opensLabel(app, DUNE, NETFLIX, tv)], [[['play_media', 'netflix://']], 'Netflix-App']);
  }
});

test('a slow answer does not keep the app from opening', async t => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  const { app, tv, log } = onTv({});
  app.api = () => new Promise(() => {});
  const opened = app.launch(NETFLIX, tv, DUNE);
  t.mock.timers.tick(4000);
  await opened;
  assert.deepEqual(log.played, [['play_media', 'netflix://']]);
});

test('a service without any link is not sent to the TV', async () => {
  const { app, tv, log } = onTv({});
  const unknown = { name: 'Joyn', label: 'Joyn', app: null, link: null, titles: false };
  assert.equal(app.canOpen(unknown, tv), false);
  await app.launch(unknown, tv, DUNE);
  assert.deepEqual([log.played, log.asked, log.said], [[], [], ['Joyn konnte nicht geöffnet werden: TV']]);
});

test('LG TVs still get the app and no links are asked for', async () => {
  const { app, tv, log } = onTv({ Netflix: TITLE }, { platform: 'webostv' });
  await app.launch(NETFLIX, tv, DUNE);
  assert.deepEqual([log.played, log.asked, opensLabel(app, DUNE, NETFLIX, tv)], [[['select_source', 'Netflix']], [], 'Netflix']);
});
