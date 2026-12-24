// node viz/test_plan.js
const assert = require('assert'), {planHand} = require('./src/plan.js');
const {deckCards, commanders} = require('./load_deck.js'), deck = deckCards();
const R = (size, want, names, d = deck) => {
  const r = planHand(names.map(n => d.find(c => c.name === n) || assert.fail('not in deck: ' + n)), size, d, commanders);
  const got = (r.keep ? 'keep ' : 'ship ') + (r.goal ? `T${r.goal.turn} ${r.goal.title}` : 'none');
  assert.strictEqual(got, want, names.join() + ' -> ' + got + ' ' + r.grade); return r;
};
const F = ['Force of Will', 'Swan Song', 'Mindbreak Trap'], TITHE = ['Underground Sea', 'Tundra', 'Vampiric Tutor', 'Smothering Tithe'];
// The owner's example, with Mana Vault and with Dark Ritual in its place
let r = R(7, 'keep T2 Smothering Tithe', [...TITHE, ...F]);
assert.deepStrictEqual(r.turns, [[1, ['Underground Sea', 'Vampiric Tutor for Mana Vault']], [2, ['Tundra', 'Mana Vault', 'Smothering Tithe']]]);
r = R(7, 'keep T2 Smothering Tithe', [...TITHE, ...F], [...deck.filter(c => c.name !== 'Mana Vault'), {name: 'Dark Ritual', cost: '{B}', type: 'Instant', packages: ['fast']}]);
assert(r.turns[0][1][1].endsWith('for Dark Ritual'));
r = R(7, 'keep T2 Faerie Mastermind', ['Tropical Island', 'Underground Sea', 'Vampiric Tutor', 'Smothering Tithe', ...F]); // no white for Tithe
R(7, 'keep T2 Abhorrent Oculus', ['Bayou', 'Tropical Island', 'Birds of Paradise', 'Eldritch Evolution', ...F]);
R(7, 'keep T2 Rhystic Study', ['Bayou', 'Tropical Island', 'Crop Rotation', 'Rhystic Study', ...F]);
R(7, "keep T2 Thassa's Oracle win", ['Bayou', 'Birds of Paradise', 'Neoform', 'Demonic Consultation', 'Tundra', 'Swan Song', 'Silence']);
R(7, 'keep T3 Infinite mana with Thrasios', ['Bayou', 'Tundra', 'Devoted Druid', 'Swift Reconfiguration', ...F]);
R(7, 'ship T3 Rhystic Study', ['Bayou', 'Tropical Island', 'Rhystic Study', 'Silence', ...F]);      // needs a third land
R(7, 'ship none', ['Bayou', 'Tropical Island', 'Savannah', 'Silence', ...F]);                        // mana and answers only
R(7, 'ship none', ['Mana Vault', 'Sol Ring', 'Smothering Tithe', 'Silence', ...F]);                  // no land
r = R(5, 'keep T2 Rhystic Study', ['Bayou', 'Tundra', 'Savannah', 'Scrubland', 'Tropical Island', 'Sol Ring', 'Rhystic Study']);
assert(r.bottom.length === 2 && r.bottom.every(i => i < 5)); // bottoms spare lands, not the plan
// A fetch would shuffle away a card on top, so a turn-2 fetch is only cracked after drawing it
r = R(7, 'keep T2 Smothering Tithe', ['Underground Sea', 'Windswept Heath', 'Vampiric Tutor', 'Smothering Tithe', ...F]);
assert(r.turns[0][1][0] === 'Underground Sea' && r.turns[1][1][0].startsWith('Windswept Heath'));

// Going second or later, Gemstone Caverns may start in play for an exiled card
const CAVE = ['Gemstone Caverns', 'Tropical Island', 'Faerie Mastermind', 'Silence', ...F], hand_ = CAVE.map(n => deck.find(c => c.name === n));
R(7, 'keep T2 Faerie Mastermind', CAVE); r = planHand(hand_, 7, deck, commanders, true, true);
assert.strictEqual(r.goal.turn, 1); assert(r.turns[0][1][0].startsWith('Gemstone Caverns starts in play, exiling ')); assert.strictEqual(planHand(hand_, 6, deck, commanders, true, true).bottom.length, 1);

let s = 42; const rnd = () => (s = (s * 1664525 + 1013904223) % 4294967296) / 4294967296;
const N = 500, kept = {7: 0, 6: 0, 5: 0}, ms = [], cave = [];
for (let i = 0; i < N; i++) {
  const d = deck.slice(); for (let j = 0; j < 7; j++) { const k = j + Math.floor(rnd() * (98 - j)); [d[j], d[k]] = [d[k], d[j]]; }
  for (const size in kept) { const t = performance.now(), p = planHand(d.slice(0, 7), +size, deck, commanders); ms.push(performance.now() - t); if (i % 5 === 0 && d.slice(0, 7).some(c => c.name === 'Gemstone Caverns')) { const t = performance.now(); planHand(d.slice(0, 7), +size, deck, commanders, true, true); cave.push(performance.now() - t); }
    kept[size] += p.keep; assert.strictEqual(p.bottom.length, 7 - size); }
}
ms.sort((a, b) => a - b);
console.log('ok; keep rate', Object.entries(kept).reverse().map(([k, v]) => `${k}: ${(v / N).toFixed(2)}`).join(', '), `median ${ms[ms.length >> 1].toFixed(1)}ms, slowest ${ms.at(-1).toFixed(0)}ms, with Caverns ${Math.max(...cave).toFixed(0)}ms over ${cave.length}`);
