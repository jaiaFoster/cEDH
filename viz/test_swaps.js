// node viz/test_swaps.js   Grouping by statistics, swaps, and the package numbers.
const assert = require('assert'), fs = require('fs'), zlib = require('zlib');
const {packTheme, GROUPINGS, regroup, put, lift_, buildOf, swapped, tally, clearly} = require('./src/swaps.js'), {overlayDeck, slugOf} = require('./src/shape.js');
const D = __dirname + '/dist/cloud/data/', gz = f => JSON.parse(zlib.gunzipSync(fs.readFileSync(D + f))), db = gz('cards.json.gz'), book = gz('combos.json.gz'), stats = gz('stats.json.gz');
const short = n => n.split(' // ')[0].replace(/ #\d+$/, ''), names = new Set(db.cards.map(c => short(c[0])));
for (const f of fs.readdirSync(D + 'decks')) { const d = JSON.parse(fs.readFileSync(D + 'decks/' + f)), S = stats.decks[slugOf(d.deck.commanders.map(c => c.name))]; assert(d.deck.format || S, f);
  for (const [k, G] of Object.entries(GROUPINGS)) { if (G.stats && !S) continue; assert(G.groups.length <= 9); const u = regroup(d, k, c => S && S.cards[short(c.name)]), o = overlayDeck(u, {cards: [], combos: []});
    for (const c of u.cards) assert(c.packages[0] === 'side' || G.groups[+c.packages[0].slice(1)], `${f} ${k} ${c.name} ${c.packages}`); // every card has a group
    assert.strictEqual(o.packs.filter(p => p.id !== 'lead').reduce((s, p) => s + p.a, 0), d.cards.length); } }
// Packages: only ones the deck runs whole, every card in one group, and room for all of them on the map
for (const f of [...fs.readdirSync(D + 'decks'), null]) { const d = f ? JSON.parse(fs.readFileSync(D + 'decks/' + f)) : require('./data/creature_factory.json'); if (d.deck.format) continue; const heads = d.deck.commanders.map(c => c.name || c), main = d.cards.map(c => short(c.name)), has = new Set([...main, ...heads.map(short)]), kind = stats.builds.find(k => k.lists === slugOf(heads));
  const T = packTheme([{main, has}], stats.packs, kind), u = regroup(d, 'pack', () => null, T), n = {}; assert(T.groups.length <= 12 && new Set(T.groups.map(g => g[0])).size === T.groups.length); for (const c of u.cards) { const g = T.groups[+c.packages[0].slice(1)]; assert(g, f + c.name); n[g[0]] = (n[g[0]] || 0) + 1; }
  for (const [g] of T.groups) { const p = stats.packs.find(p => p.name === g); if (p) assert(p.needs.every(x => has.has(x)) && n[g] >= 2, f + g); } }
// Pairs: real cards, ranges that miss zero
const pairs = gz('pairs.json.gz'); for (const [k, P] of Object.entries(pairs)) { assert(stats.decks[k] && P.names.every(n => names.has(n)), k); for (const [a, b, v, lo, hi, clear] of P.pairs) assert(P.names[a] && P.names[b] && a !== b && lo <= v && v <= hi && (lo > 0 || hi < 0) && (clear === 0 || clear === 1), k); }
// Each build has a list that is that build
const picks = require('./data/build_lists.json'), mox = require('./data/moxfield_lists.json').decks; for (const k of stats.builds) for (const b of k.builds) { const f = picks[k.lists][b.id], d = JSON.parse(fs.readFileSync(D + `decks/${f.slug}.json`)), has = new Set(d.cards.map(c => short(c.name))); assert.strictEqual(buildOf(k, n => has.has(n)), b, f.slug); }
for (const [k, l] of Object.entries(mox)) { const K = stats.builds.find(x => x.lists === k); assert(stats.decks[k]); for (const [b, x] of Object.entries(l)) { assert(K ? K.builds.some(y => y.id === b) : b === '', k + b); assert(x.every(y => /^[\w-]{6,}$/.test(y.id) && y.by && y.title)); } }
assert(!/"pid"|player/i.test(JSON.stringify([picks, pairs])));
assert.strictEqual(GROUPINGS.mana.by({type: 'Sorcery', cost: '{1}{G}'}), '2 mana');
// cedhstats numbers: sane, and mostly about cards we know
for (const [k, d] of Object.entries(stats.decks)) { assert(db.lists[k], k); const l = Object.entries(d.cards); assert(l.length > 80 && l.filter(([n]) => names.has(n)).length > .97 * l.length, k); for (const [n, s] of l) assert(s[0] > 0 && s[0] <= 100 && (s[1] === null || s[1] >= 0) && (s[4] === null || s[4] <= s[3] && s[3] <= s[5]), k + n); }
assert.deepStrictEqual([clearly([1, 1, 'core', .3, .1, .5]), clearly([1, 1, 'core', -.3, -.5, -.1]), clearly([1, 1, 'core', .3, -.1, .5]), clearly([1, 1, 'core', null, null, null])], [1, -1, 0, 0]);
assert.strictEqual(stats.packs.length, new Set(stats.packs.map(p => p.id)).size); for (const p of stats.packs) { assert([...p.needs, ...p.extra].every(n => names.has(n)) && p.needs.every(n => !p.extra.includes(n)), p.id); for (const w of Object.values(p.who)) assert(w[1] > 0 && w[1] <= 1 && (w.length === 2 || w[3] <= w[2] && w[2] <= w[4])); }
for (const k of stats.builds) { assert(db.lists[k.lists] && Math.abs(k.builds.reduce((s, b) => s + b.who[1], 0) - 1) < .01); assert(k.builds.every((b, i) => !b.marks.length === (i === k.builds.length - 1)), 'only the last build takes the rest'); assert.strictEqual(new Set(k.builds.map(b => b.id)).size, k.builds.length);
  k.builds.forEach((b, i) => { assert(b.id.startsWith('b-') && b.who[0] >= 20 && b.stats.ppg > .5 && b.stats.win < .6 && b.stats.land > 15 && b.stats.fast > 0, b.name); if (b.marks.length) assert.strictEqual(buildOf(k, n => b.marks.includes(n)), b, b.name); else assert.strictEqual(buildOf(k, () => false), b);
    const top = b.marks.filter(n => k.cards[n] && k.cards[n][i] > k.cards[n].reduce((s, x) => s + x) / k.builds.length); assert(top.length >= b.marks.length * .7, `${k.lists} ${b.name}: ${top}`); }); } // its defining cards are more common in it than in the average build
assert(!/player|"pid"/i.test(JSON.stringify(stats).replace('Assemble the Players', ''))); // a card
// swaps pair up, and undo cleanly
// Ability scores: every list lands on 1 to 20, more fast mana never lowers speed, and the page's own combos give the same sums as counting them again
const {ABILITY, sumsOf, scoreOf, piecesOf} = require('./src/scores.js'), A = stats.scores; assert(ABILITY.length === 5 && A.cuts.length === 5 && A.cuts.every(c => c.length === 19 && c.every((v, i) => !i || v >= c[i - 1])) && Object.keys(A.cards).every(n => names.has(n)));
const scored = {}; for (const f of [...fs.readdirSync(D + 'decks'), null]) { const d = f ? JSON.parse(fs.readFileSync(D + 'decks/' + f)) : require('./data/creature_factory.json'); if (d.deck.format) continue; const heads = d.deck.commanders.map(c => short(c.name || c)), main = d.cards.map(c => short(c.name)), at = sumsOf(new Set(main), heads, piecesOf(d.cards, d.combos), A), again = tally(new Map(main.map(n => [n, 1])), heads, db, book);
  assert.strictEqual(at[4], new Set(again.combos.flatMap(v => v.names)).size, f); const r = scored[f] = at.map((x, k) => scoreOf(A, k, x)); assert(r.every(x => x >= 1 && x <= 20), f + r); assert(A.usual[slugOf(heads)], f);
  assert(scoreOf(A, 0, sumsOf(new Set([...main, 'Lotus Petal', 'Dark Ritual', 'Chrome Mox']), heads, [], A)[0]) >= r[0]); }
let s = put(put([], 'out', 'A'), 'in', 'X'); assert.deepStrictEqual(s, [{out: 'A', in: 'X'}]); s = put(s, 'in', 'Y'); assert.deepStrictEqual(s[1], {out: null, in: 'Y'}); assert.deepStrictEqual(put(s, 'out', 'B')[1], {out: 'B', in: 'Y'}); assert.deepStrictEqual(lift_(s, 1, 'in'), [{out: 'A', in: 'X'}]);
assert.deepStrictEqual([...swapped(new Map([['A', 1], ['Forest', 3]]), [{out: 'A', in: 'X'}, {out: 'Forest', in: 'Forest'}, {out: 'Forest', in: null}])], [['Forest', 2], ['X', 1]]);
// Creature Factory without Swift Reconfiguration loses the Devoted Druid combo and nothing appears from nowhere
const home = require('./data/creature_factory.json'), list = new Map(); for (const c of home.cards) { const n = short(c.name); list.set(n, (list.get(n) || 0) + 1); } const cmd = home.deck.commanders, a = tally(list, cmd, db, book); assert.strictEqual(a.total, home.cards.length); assert.strictEqual(a.combos.length, home.combos.length);
const b = tally(swapped(list, [{out: 'Devoted Druid', in: 'Springheart Nantuko'}]), cmd, db, book); assert.strictEqual(b.total, a.total); assert(a.combos.some(v => v.names.includes('Devoted Druid')) && !b.combos.some(v => v.names.includes('Devoted Druid')));
assert.deepStrictEqual(tally(list, cmd, db, book).jobs, home.cards.reduce((m, c) => (m[c.packages[0]] = (m[c.packages[0]] || 0) + 1, m), {}));
console.log('ok', stats.packs.length, 'packages,', Object.keys(stats.decks).length, 'decks,', a.combos.length, 'combos before,', b.combos.length, 'after');
