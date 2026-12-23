// node viz/test_keep_rule.js
const assert = require('assert'), {judgeHand} = require('./src/keep_rule.js');
const deck = require('./data/creature_factory.json').cards;
const H = (...ns) => ns.map(n => deck.find(c => c.name === n) || assert.fail('not in deck: ' + n));
const R = (mana, keep, ...ns) => {
  const r = judgeHand(H(...ns)), got = parseInt(r.checks[1].text);
  assert.strictEqual(got, mana, ns + ' -> ' + got + ' ' + r.checks[1].line); assert.strictEqual(r.keep, keep, String(ns));
};
const filler = ['Force of Will', 'Mindbreak Trap', 'Fierce Guardianship'];
R(2, false, 'Bayou', 'Tundra', 'Rhystic Study', ...filler, 'Swan Song');               // two lands only
R(3, true, 'Bayou', 'Tundra', 'Birds of Paradise', 'Rhystic Study', ...filler);        // dork turn 1
R(2, false, 'Tundra', 'Scrubland', 'Birds of Paradise', 'Rhystic Study', ...filler);   // no green for the dork
R(3, false, 'Bayou', 'Tundra', 'Birds of Paradise', 'Swan Song', ...filler);           // nothing to do with it
R(3, true, 'Bayou', 'Sol Ring', 'Rhystic Study', ...filler, 'Swan Song');              // one land, ring
R(0, false, 'Sol Ring', 'Mana Vault', 'Rhystic Study', ...filler, 'Swan Song');        // no land
R(3, true, 'Ancient Tomb', 'Bayou', 'Rhystic Study', ...filler, 'Swan Song');
R(4, true, 'City of Traitors', 'Bayou', 'Lotus Petal', 'Rhystic Study', ...filler);    // tap Traitors before the second land
R(4, true, 'Bayou', 'Mana Vault', 'Rhystic Study', ...filler, 'Swan Song');            // vault held to turn 2
R(1, false, 'Bayou', 'Mox Diamond', 'Rhystic Study', ...filler, 'Swan Song');          // Diamond eats the only land
R(3, true, 'Bayou', 'Tundra', 'Mox Diamond', 'Savannah', 'Rhystic Study', 'Force of Will', 'Swan Song');
R(2, false, 'Bayou', 'Mox Amber', 'Lotus Petal', 'Rhystic Study', ...filler);          // Amber not counted
R(3, true, 'Tundra', 'Scrubland', 'Chrome Mox', 'Rhystic Study', ...filler);             // Mox exiles filler, keeps the engine
R(2, false, 'Tundra', 'Scrubland', 'Chrome Mox', 'Rhystic Study', 'Marsh Flats', 'Mana Confluence', 'City of Brass'); // only the engine to exile
let s = 42; const rnd = () => (s = (s * 1664525 + 1013904223) % 4294967296) / 4294967296;
let keep = 0; const N = 5000, why = [0, 0, 0], t0 = Date.now();
for (let i = 0; i < N; i++) {
  const d = deck.slice(); for (let j = 0; j < 7; j++) { const k = j + Math.floor(rnd() * (98 - j)); [d[j], d[k]] = [d[k], d[j]]; }
  const r = judgeHand(d.slice(0, 7)); keep += r.keep; r.checks.forEach((c, j) => why[j] += c.ok);
}
console.log('ok; keep rate', (keep / N).toFixed(3), 'land/mana/payoff pass', why.map(x => (x / N).toFixed(3)).join(' '), ((Date.now() - t0) / N).toFixed(2) + 'ms per hand');
