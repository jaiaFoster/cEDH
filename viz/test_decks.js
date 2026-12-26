// node viz/test_decks.js   Every built deck, the planner on each, and the list reader.
const assert = require('assert'), fs = require('fs'), zlib = require('zlib');
const {readDeckText, slugOf, overlayDeck} = require('./src/shape.js'), {planHand} = require('./src/plan.js');
const D = __dirname + '/dist/cloud/data/', db = JSON.parse(zlib.gunzipSync(fs.readFileSync(D + 'cards.json.gz')));
const short = n => n.split(' // ')[0]; let s = 42; const rnd = () => (s = (s * 1664525 + 1013904223) % 4294967296) / 4294967296;
const files = fs.readdirSync(D + 'decks'), isSixty = f => /^(modern|legacy)-/.test(f);
for (const f of files.filter(f => !isSixty(f))) {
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
// Overlay: cloud area is the card count, every card is counted once, sits inside its own cloud, and no two packages touch.
const deckOf = n => n === 'home' ? {...require('./data/creature_factory.json')} : JSON.parse(fs.readFileSync(D + `decks/${n}.json`)), every = ['home', ...files.filter(f => !isSixty(f)).map(f => f.slice(0, -5))];
const reps_ = new Set(require('./data/reps.json').decks.map(d => d.slug)), extra = new Set(every.filter(n => n !== 'home' && !reps_.has(n))); // the other builds, each laid over home and under it
let pairs = 0, tight = 9, worst = 1; for (const x of every) for (const y of every) { if ((extra.has(x) || extra.has(y)) && x !== 'home' && y !== 'home') continue; const a = deckOf(x), b = deckOf(y), u = overlayDeck(a, b), sum = k => u.packs.reduce((s, p) => s + (p.id === 'lead' ? 0 : p[k]), 0), n = s => u.cards.filter(c => !c.lead && c.in === s).length; pairs++;
  a.cards.forEach((c, i) => assert.strictEqual(u.cards[i].name, c.name)); assert.strictEqual(sum('a'), a.cards.length); assert.strictEqual(sum('b'), b.cards.length); assert.strictEqual(n('b') + n('ab'), b.cards.length); if (x === y) assert.strictEqual(n('ab'), a.cards.length);
  const per = u.packs.find(p => p.a).ra ** 2 / u.packs.find(p => p.a).a;
  for (const p of u.packs) { assert(Math.abs(p.ra ** 2 - per * p.a) < 1e-9 && Math.abs(p.rb ** 2 - per * p.b) < 1e-9);
    for (const i of p.m) { const c = u.cards[i], r = Math.hypot(...c.xyz.map((v, k) => v - p.xyz[k])), room = Math.min(c.in.includes('a') ? p.ra : 9, c.in.includes('b') ? p.rb : 9); assert(r <= room + 1e-9, `${x} ${y} ${c.name} ${r} ${room}`); }
    for (const q of u.packs) if (p !== q) tight = Math.min(tight, Math.hypot(p.xyz[0] - q.xyz[0], p.xyz[1] - q.xyz[1]) - Math.max(p.ra, p.rb) - Math.max(q.ra, q.rb)); }
  // sphere: everything on the surface, nothing sharing a place, and almost every card beside one from its own package
  let kin = 0; const flat = u.cards.filter(c => !c.lead); assert(u.cards.slice(flat.length).every(c => c.lead && Math.hypot(...c.home) < .2)); flat.forEach((c, i) => { assert(Math.abs(Math.hypot(...c.home) - 1) < 1e-9); let best = 9, who; flat.forEach((o, j) => { if (i === j) return; const d = Math.hypot(...c.home.map((v, k) => v - o.home[k])); assert(d > .05); if (d < best) { best = d; who = o; } }); kin += who.packages[0] === c.packages[0]; }); worst = Math.min(worst, kin / flat.length);
  for (const l of u.links) { const [p, q] = [u.cards[l.i], u.cards[l.j]]; assert(p && q && p !== q && !q.lead); for (const w of l.in) assert(p.in.includes(w) && q.in.includes(w), p.name + q.name); }
  for (const c of u.cards) for (const q of c.pairs) assert(u.cards[q.card]); for (const v of u.combos) assert(v.cards.every(i => u.cards[i])); }
assert(tight > .01 && worst > .6); console.log(`${pairs} overlays checked, closest two clouds ${tight.toFixed(3)} apart, sphere patches ${Math.round(worst * 100)}% whole at worst`);
// Lines: every one must be a real Commander Spellbook pair, and a bright one a combo the deck holds
const book = JSON.parse(zlib.gunzipSync(fs.readFileSync(D + 'combos.json.gz'))), {interactions, gets, mvOf} = require('./src/shape.js');
for (const x of every) { const d = deckOf(x), heads = d.deck.commanders.map(c => c.name || c), made = JSON.parse(JSON.stringify(interactions(db, book, d.cards, d.combos, heads))), {links, seek} = made, stored = x === 'home' ? require('./data/creature_factory_links.json') : d;
  for (const k of ['links', 'seek']) assert.deepStrictEqual(made[k], stored[k], x + k);
  for (const [k, [words, l]] of Object.entries(seek)) assert(words && (l === 'any' || l.every(i => d.cards[i] && i !== +k)));
  for (const [i, j, n, full] of links) { const [p, q] = [i, j].map(k => short(d.cards[k].name)); assert(i < j && n > 0); assert.strictEqual(!!full, d.combos.some(v => v.cards.includes(i) && v.cards.includes(j)), p + q);
    if (!full) assert.strictEqual(book.combos.filter(([, l]) => [p, q].every(m => l.some(c => short(db.cards[c < 0 ? -c - 1 : c][0]) === m))).length, n, p + q); }
  console.log(`${x}: ${links.length} lines, ${links.filter(l => l[3]).length} bright, ${links.filter(([i, j]) => d.cards[i].packages[0] !== d.cards[j].packages[0]).length} between packages`); }
// Tutors: what the rules-text reader makes of cards with known answers
const card = n => db.cards.find(c => short(c[0]) === n), can = (t, n) => gets(card(t)[5].f[1], card(n));
for (const [t, yes, no] of [['Enlightened Tutor', ['Smothering Tithe', 'Mana Vault', 'Birthing Pod'], ['Seedborn Muse', 'Force of Will']], ['Mystical Tutor', ['Force of Will', 'Ad Nauseam'], ['Mana Vault', 'Island']], ['Ranger-Captain of Eos', ['Esper Sentinel', 'Birds of Paradise'], ['Seedborn Muse', 'Mana Vault']],
  ["Green Sun's Zenith", ['Badgermole Cub'], ['Esper Sentinel', 'Sylvan Library']], ["Urza's Saga", ['Sol Ring', 'Mana Vault', 'Lotus Petal'], ['Grim Monolith', 'Esper Sentinel']], ['Spellseeker', ['Demonic Tutor', 'Brain Freeze'], ['Force of Will', 'Ad Nauseam']], ['Imperial Recruiter', ['Esper Sentinel'], ['Hullbreaker Horror']],
  ['Crop Rotation', ["Gaea's Cradle"], ['Mox Diamond']], ['Demonic Tutor', ["Gaea's Cradle", 'Ad Nauseam'], []], ['Sisay, Weatherlight Captain', ['Mox Amber', 'Bloom Tender'].slice(0, 1), ['Bloom Tender']], ['Magda, Brazen Outlaw', ['Clock of Omens'], ['Seedborn Muse']], ['Dizzy Spell', ['Sol Ring', 'Vampiric Tutor'], ['Mox Opal', 'Demonic Tutor']], ['Solve the Equation', ['Ad Nauseam'], ['Island']]])
  { for (const n of yes) assert(can(t, n), `${t} should get ${n}`); for (const n of no) assert(!can(t, n), `${t} should not get ${n}`); }
for (const t of ['Misty Rainforest', 'Prismatic Vista', 'Path to Exile', "Assassin's Trophy", 'Boseiju, Who Endures', 'Opposition Agent', 'Aven Mindcensor']) assert(!((card(t) || [])[5] || {}).f, t);
// Creatures that keep making mana are engines, one-shot ones are fast mana
for (const n of ['Birds of Paradise', 'Llanowar Elves', 'Devoted Druid', 'Bloom Tender']) assert.strictEqual(card(n)[3].split(' ')[0], 'manaeng', n);
for (const n of ['Tinder Wall', 'Elvish Spirit Guide', 'Simian Spirit Guide', 'Wild Cantor', 'Sol Ring', 'Lotus Petal']) assert.strictEqual(card(n)[3].split(' ')[0], 'fast', n);
for (const c of deckOf('home').cards) assert.strictEqual(c.packages[0], deckOf('thrasios-tymna').cards.find(o => o.name === c.name && o.packages[0] !== 'combo')?.packages[0] ?? c.packages[0], c.name);
// Modern and Legacy: 60 or more cards, up to 15 in the sideboard, the main deck and sideboard kept apart, and overlays that compare copies
for (const fmt of ['modern', 'legacy']) {
const M = JSON.parse(zlib.gunzipSync(fs.readFileSync(D + fmt + '/cards.json.gz'))), MB = JSON.parse(zlib.gunzipSync(fs.readFileSync(D + fmt + '/combos.json.gz'))), meta = require(`./data/${fmt}.json`), {closest} = require('./src/shape.js');
const known60 = new Set(require('./packages_60.json').packages.map(p => p.id)), sixty = meta.decks.map(r => [r, JSON.parse(fs.readFileSync(D + `decks/${r.slug}.json`))]); assert.strictEqual(sixty.length, files.filter(f => f.startsWith(fmt + '-')).length);
assert(!/player|loginid/i.test(JSON.stringify(meta))); assert(meta.from > meta.since && meta.decks.every(d => d.date > meta.since)); assert(M.cards.length < 32768);
for (const [r, d] of sixty) { const sum = o => Object.values(o).reduce((a, b) => a + b, 0), main = d.cards.filter(c => !c.side), side = d.cards.filter(c => c.side); assert(d.deck.format === fmt && main.length === sum(r.main) && main.length >= 60 && side.length === sum(r.side) && side.length <= 15, r.slug);
  for (const c of d.cards) { assert(c.xyz.every(Number.isFinite) && Math.hypot(...c.xyz) <= 1.001 && c.packages.every(p => known60.has(p)) && c.img.length && c.lists <= d.tournaments.lists, c.name); assert.strictEqual(c.packages[0] === 'side', !!c.side, c.name); if (c.copy === undefined) assert(c.lists > 0, c.name); }
  for (const [i, j] of d.links) assert(!d.cards[i].side && !d.cards[j].side);
  assert.deepStrictEqual(JSON.parse(JSON.stringify(interactions(M, MB, d.cards, d.combos, []))), {v: d.v, links: d.links, seek: d.seek});
  const L = o => Object.entries(o).map(([n, q]) => `${q} ${n}`).join('\n'); for (const t of [`Deck\n${L(r.main)}\n\nSideboard\n${L(r.side)}`, `${L(r.main)}\n\n${L(r.side)}`, `${L(r.main)}\n\nSIDEBOARD:\n${L(r.side)}`, `${L(r.main)}\n${Object.entries(r.side).map(([n, q]) => `SB: ${q} ${n}`).join('\n')}`]) { const x = readDeckText(t, M); assert.deepStrictEqual([sum(Object.fromEntries(x.main)), sum(Object.fromEntries(x.side)), x.missing], [main.length, side.length, []], r.slug + t.slice(-40)); { const [a, b] = closest(x.main, M); assert(a[0] === r.lists || b[0] === r.lists && a[1] - b[1] < .1, r.lists + ' is taken for ' + a); } /* sister decks such as Jeskai and Azorius Midrange can be a close call; the import offers both */ } }
for (const [, a] of sixty) for (const [, b] of sixty) { const u = overlayDeck(a, b), n = s => u.cards.filter(c => c.in.includes(s)).length; assert.strictEqual(n('a'), a.cards.length); assert.strictEqual(n('b'), b.cards.length); if (a === b) assert(u.cards.every(c => c.in === 'ab'));
  const many = d => { const m = {}; for (const c of d.cards) { const k = short(c.name).replace(/ #\d+$/, '') + !!c.side; m[k] = (m[k] || 0) + 1; } return m; }, x = many(a), y = many(b); assert.strictEqual(u.cards.filter(c => c.in === 'ab').length, Object.keys(x).reduce((s, k) => s + Math.min(x[k], y[k] || 0), 0)); }
console.log(`${sixty.length} ${fmt} decks checked`); }
console.log('ok');
