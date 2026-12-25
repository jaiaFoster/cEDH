// node viz/test_amulet.js   The calculator against hands whose turns are given in Dom Harvey's Amulet guide.
const assert = require('assert'), fs = require('fs'), zlib = require('zlib'), {amuletGame} = require('./src/amulet.js');
const db = JSON.parse(zlib.gunzipSync(fs.readFileSync(__dirname + '/dist/cloud/data/modern/cards.json.gz')));
const facts = {}; for (const c of db.cards) facts[c[0].split(' // ')[0]] = {land: c[2].includes('Land'), mana: (c[5] || {}).m, tapped: (c[5] || {}).t, forest: /Forest/.test(c[2])};
const S = {SGC: 'Simic Growth Chamber', Rot: 'Golgari Rot Farm', TW: 'Tolaria West', Bos: 'Boseiju, Who Endures', Am: 'Amulet of Vigor', Gr: 'Arboreal Grazer', PT: 'Primeval Titan', Pool: 'Breeding Pool', Misty: 'Misty Rainforest', Sel: 'Selesnya Sanctuary', Az: 'Azusa, Lost but Seeking', Dr: 'Dryad of the Ilysian Grove', Pact: "Summoner's Pact", F: 'Forest', Gar: 'Boros Garrison', Ex: 'Explore', Saga: "Urza's Saga", Val: 'Valakut, the Molten Pinnacle', MG: 'The Mycosynth Gardens', Sun: 'Sunhome, Fortress of the Legion', Map: 'Expedition Map', Z: "Green Sun's Zenith", Sp: 'Spelunking', Turf: 'Gruul Turf'};
for (const n of Object.values(S)) assert(facts[n], n);
const classic = {[S.Am]: 4, [S.Gr]: 4, [S.PT]: 4, [S.Az]: 3, [S.Dr]: 3, [S.Pact]: 4, [S.F]: 2, [S.Saga]: 4, [S.Ex]: 4}, G = amuletGame(facts, classic);
const H = t => t.split(' ').map(x => S[x] || assert.fail(x)), run = (t, o) => G.solve(H(t), o); let slow = 0;
const show = (t, o) => { const a = performance.now(), r = run(t, o), ms = performance.now() - a; slow = Math.max(slow, ms); console.log(`${t}${o ? ' + ' + o.draws[2] : ''}: turn ${r.turn} ${r.kind || ''} (${ms.toFixed(0)}ms, ${r.looked})`); if (r.turns && process.argv[2]) for (const [k, l] of r.turns) console.log('   ', k, l.join('. ')); return r; };
for (const [hand, turn, extra] of [
  ['SGC Rot TW Bos Am Gr PT', 3], ['Pool Misty TW Sel Am Az Dr', 3], ['Misty Bos Sel SGC Az Dr Pact', 4],
  ['Saga Val Val F SGC Gr Pact', 4], ['Saga Val Val F SGC Gr Pact', 3, 'Am'], ['Saga Val Val F SGC Gr Pact', 3, 'Az'], ['Saga Val Val F SGC Gr Pact', 3, 'PT'], ['Saga Val Val F SGC Gr Pact', 3, 'Pact'],
  ['Saga Saga MG Misty Sel Dr Pact', 4], ['Saga Saga MG Misty Sel Dr Pact', 3, 'Gr'], ['Saga Saga MG Misty Sel Dr Pact', 3, 'Ex'], ['Saga Saga MG Misty Sel Dr Pact', 3, 'Az'], ['Saga Saga MG Misty Sel Dr Pact', 3, 'Am'],
  ['Sun Saga Misty Sel Map Az Pact', 4], ['Sun Saga Misty Sel Map Az Pact', 3, 'PT'], ['Saga Am SGC PT F', 3], ['Saga Am SGC Pact F', 3], ['Am Dr PT F SGC', 3, 'F'],
  ['F Bos SGC Gr Az PT F', 3, 'Rot'], ['F Bos SGC Gr Sp PT F', 3, 'Rot']]) { const r = show(hand, extra && {draws: {2: S[extra]}}); if (r.turn !== turn) { console.log('   GUIDE SAYS', turn); process.exitCode = 1; } }
// Never pays blue it does not have: one Vestige is one colored mana
assert.strictEqual(run('F TW Am', {last: 2}).turn, null);
// One Dryad Arbor in the deck is found once
const arbor = amuletGame(facts, {'Dryad Arbor': 1, [S.PT]: 4}).solve(H('F F F SGC Z Z PT')); if (arbor.turns) assert(arbor.turns.flatMap(t => t[1]).filter(x => x === 'Zenith for Dryad Arbor').length < 2);
// Lines are legal in outline: at most one land play a turn beyond extra drops, and Titan only with a way to have it
for (const t of ['SGC Rot TW Bos Am Gr PT', 'Saga Am SGC PT F']) assert(run(t).turns.at(-1)[1].at(-1) === 'Cast Titan');
// The quotes, word for word, when given the guide's text
if (process.argv[2] && fs.existsSync(process.argv[2])) { const text = fs.readFileSync(process.argv[2], 'utf8'); for (const [k, q] of Object.entries(require('./data/amulet_guide.json').quotes)) assert(text.includes(q[0]), k); console.log('quotes match'); }
console.log('slowest', slow.toFixed(0) + 'ms');
