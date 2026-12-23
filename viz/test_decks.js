// node viz/test_decks.js   Every built deck, the planner on each, and the list reader.
const assert = require('assert'), fs = require('fs'), zlib = require('zlib');
const {readDeckText, slugOf, overlayDeck, readLists} = require('./src/shape.js'), {planHand} = require('./src/plan.js');
const D = __dirname + '/dist/cloud/data/', db = JSON.parse(zlib.gunzipSync(fs.readFileSync(D + 'cards.json.gz')));
const short = n => n.split(' // ')[0]; let s = 42; const rnd = () => (s = (s * 1664525 + 1013904223) % 4294967296) / 4294967296;
for (const f of fs.readdirSync(D + 'decks')) {
  const {cards, deck, combos} = JSON.parse(fs.readFileSync(D + 'decks/' + f)); assert.strictEqual(cards.length + deck.commanders.length, 100, f);
  for (const c of cards) { assert(c.xyz.every(Number.isFinite) && Math.hypot(...c.xyz) <= 1.001 && c.packages.length && c.img.length, f + c.name); assert(c.near.every(i => cards[i])); }
  assert.strictEqual(new Set(cards.map(c => c.name)).size, cards.length); assert(combos.every(v => v.cards.every(i => cards[i])));
  let lines = 0; const goals = {}, ms = []; for (let i = 0; i < 120; i++) { const d = cards.slice(); for (let j = 0; j < 7; j++) { const k = j + Math.floor(rnd() * (d.length - j)); [d[j], d[k]] = [d[k], d[j]]; }
    const t = performance.now(), p = planHand(d.slice(0, 7), 7 - i % 3, cards, deck.commanders, false); ms.push(performance.now() - t); assert.strictEqual(p.bottom.length, i % 3);
    if (p.goal) { lines++; const g = `T${p.goal.turn} ${p.goal.title}`; goals[g] = (goals[g] || 0) + 1; } }
  console.log(f.slice(0, 24).padEnd(25), `line in ${Math.round(lines / 1.2)}%`, `slowest ${Math.max(...ms).toFixed(0)}ms`, Object.entries(goals).sort((a, b) => b[1] - a[1]).slice(0, 5).map(x => x.join(' x')).join(', '));
}
const nm = i => typeof i === 'number' ? db.cards[i][0].split(' // ')[0] : i, R = t => { const r = readDeckText(t, db); return {cmd: r.commanders.map(nm), guess: r.guess.map(nm), missing: r.missing, main: Object.fromEntries([...r.main].map(([k, v]) => [nm(k), v]))}; };
let r = R("1 Tymna the Weaver (CMR) 535 *F*\n1 Kraum, Ludevic's Opus (CMR) 5\n1x Sol Ring (LTC) 284\n6 Island\nLim-Dul's Vault\n1 Etali, Primal Conqueror / Etali, Primal Sickness (MOM) 137\n1 Not A Card");
assert.deepStrictEqual([r.cmd, r.guess.sort(), r.missing], [[], ["Kraum, Ludevic's Opus", 'Tymna the Weaver'], ['Not A Card']]);
assert(r.main['Sol Ring'] === 1 && r.main.Island === 6 && r.main["Lim-Dûl's Vault"] === 1 && r.main['Etali, Primal Conqueror'] === 1);
r = R('Commander (1)\n1 Kinnan, Bonder Prodigy\n\nDeck\n1 Basalt Monolith\n\nMaybeboard\n1 Black Lotus'); assert.deepStrictEqual([r.cmd, r.main], [['Kinnan, Bonder Prodigy'], {'Basalt Monolith': 1}]); // Moxfield / Arena headings
r = R('1 Basalt Monolith\n\nSIDEBOARD:\n1 Kinnan, Bonder Prodigy'); assert.deepStrictEqual(r.cmd, ['Kinnan, Bonder Prodigy']); // MTGO
r = R('1x Kinnan, Bonder Prodigy (iko) 192 [Commander{top}] ^Have,#37d67a^\n1x Basalt Monolith (3ed) 233 [Ramp]\n1x Mox Opal (som) 179 [Maybeboard{noDeck}{noPrice}]'); assert.deepStrictEqual([r.cmd, r.main], [['Kinnan, Bonder Prodigy'], {'Basalt Monolith': 1}]); // Archidekt
assert.strictEqual(slugOf(['Tymna the Weaver', "Kraum, Ludevic's Opus"]), 'kraum-ludevics-opus-tymna-the-weaver'); assert(db.lists['kraum-ludevics-opus-tymna-the-weaver']);
// Overlay: the deck underneath must not move, the other must keep its shape, and the sizes must match the yardstick.
const deckOf = n => n === 'home' ? {...require('./data/creature_factory.json')} : JSON.parse(fs.readFileSync(D + `decks/${n}.json`)), gap = (a, b) => Math.hypot(...a.xyz.map((v, k) => v - b.xyz[k]));
const raw = fs.readFileSync(D + 'lists/_all.bin'), field = readLists(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.length));
for (const [x, y] of [['home', 'kraum-tymna'], ['home', 'thrasios-tymna'], ['magda-brazen-outlaw', 'etali-primal-conqueror-etali-primal-sickness'], ['kinnan-bonder-prodigy', 'home'], ['home', 'home']]) {
  const a = deckOf(x), b = deckOf(y), t = performance.now(), u = overlayDeck(db, field, a, b), ms = performance.now() - t, n = a.cards.length, wide = l => { l = l.filter(c => c.copy === undefined); let s = 0; for (const p of l) for (const q of l) s += gap(p, q) ** 2; return Math.sqrt(s / l.length / (l.length - 1)); };
  a.cards.forEach((c, i) => assert.deepStrictEqual([u.cards[i].name, u.cards[i].xyz], [c.name, c.xyz])); assert.strictEqual(u.cards.length, n + b.cards.length);
  const r = gap(u.cards[n], u.cards[n + 1]) / gap(b.cards[0], b.cards[1]); for (let i = 0; i < b.cards.length; i++) for (let j = 0; j < i; j++) assert(Math.abs(gap(u.cards[n + i], u.cards[n + j]) - r * gap(b.cards[i], b.cards[j])) < .003, 'shape');
  assert(Math.abs(wide(u.cards.slice(n)) / wide(u.cards.slice(0, n)) - u.size[1] / u.size[0]) < .002, 'size');
  u.cards.forEach((c, i) => { for (const k of [...c.near, ...c.pairs.map(p => p.card)]) assert.strictEqual(u.cards[k].in, c.in); if (c.twin !== undefined) assert(u.cards[c.twin].twin === i && u.cards[c.twin].in !== c.in && short(u.cards[c.twin].name) === short(c.name)); });
  const two = u.cards.filter(c => c.in === 'a' && c.twin !== undefined), off = two.reduce((s, c) => s + gap(c, u.cards[c.twin]), 0) / two.length; if (x === y) assert(off < .001);
  console.log(`${y} over ${x}: ${two.length} shared, size ${(u.size[1] / u.size[0]).toFixed(3)}, shared cards ${off.toFixed(2)} apart, ${ms.toFixed(0)}ms`); }
console.log('ok');
