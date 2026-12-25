import assert from 'node:assert/strict';
import test from 'node:test';

let Card;
globalThis.HTMLElement = class {};
globalThis.window = {};
globalThis.customElements = { define: (_tag, element) => { Card = element; } };
await import('../custom_components/media_library/frontend/media-library-card.js');

const owned = { ownership: ['blu_ray'] };
const title = (id, flags) => ({ id, media_type: 'movie', flags });

function card(view, reply) {
  const el = new Card();
  el._view = view;
  el._results = [title(9, {}), title(1, { watchlist: true })];
  el._saved = [title(1, { watchlist: true }), title(2, { watchlist: true })];
  el._api = async () => reply;
  el._status = text => { throw new Error(text); };
  el._show = items => { el.shown = items.map(i => i.id); };
  return el;
}

test('removing a title keeps the watchlist open and updates the search results', async () => {
  const el = card('watch', { watchlist: false });
  await el._flag(el._saved[0], { watchlist: false });
  assert.deepEqual(el.shown, [2]);
  assert.equal(el._results[1].flags.watchlist, false);
});

test('changing a title in the search keeps the search results open', async () => {
  const el = card('all', { watchlist: true });
  await el._flag(el._results[0], { watchlist: true });
  assert.deepEqual(el.shown, [9, 1]);
});

test('the collection lists only owned titles', () => {
  const el = card('owned', {});
  el._saved = [title(1, owned), title(2, { ownership: [] })];
  el._showView();
  assert.deepEqual(el.shown, [1]);
});
