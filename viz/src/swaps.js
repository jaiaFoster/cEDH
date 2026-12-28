// Grouping cards by a statistic, and working out what a set of swaps changes. No page code here, so test_swaps.js can run it.
// A card's numbers from cedhstats: [share of lists %, lift, group, points-per-game change, 90% low, 90% high]. The last three can be null.
if (typeof require === 'function' && typeof mvOf === 'undefined') Object.assign(globalThis, require('./shape.js'));
const RANK = {locked: 'Locked core', core: 'Core shell', edge: 'Shell edge', signature: 'Signature', flex: 'Flex', spice: 'Spice', deep: 'Deep cut'};
const clearly = s => !s || s[3] === null || s[4] === null ? 0 : s[4] > 0 ? 1 : s[5] < 0 ? -1 : 0;
const typeOf = c => { const t = c.type.split(' // ')[0]; return ['Land', 'Creature', 'Instant', 'Sorcery', 'Enchantment', 'Artifact'].find(k => t.includes(k)) || 'Other'; };
const tint_ = c => { const k = [...'WUBRG'].filter(k => c.cost.split(' // ')[0].includes(k)); return typeOf(c) === 'Land' ? 'Land' : k.length > 1 ? 'Two or more' : k.length ? {W: 'White', U: 'Blue', B: 'Black', R: 'Red', G: 'Green'}[k[0]] : 'Colorless'; };
const HUE = {green: '#0aac23', blue: '#338ced', gold: '#d28e05', violet: '#9887ef', red: '#eb6263', pink: '#e24d8b', teal: '#00a888', gray: '#a9b5b3', orange: '#e76624', white: '#efe6c4', black: '#8f7d9d'};
const [t_, d_, s_, r_, v_, x_, p_, o_, h_] = ['tri', 'diamond', 'square', 'ring', 'down', 'star', 'plus', 'dot', 'hex'];
const step = (v, l) => l.find(([min]) => v >= min)[1];
// by: which group a card is in, from the card, its numbers and the share of lists that play it. groups: [name, color, shape] in order.
const GROUPINGS = {
  rank: {name: 'Core or flex', stats: true, by: (c, s) => s ? RANK[s[2]] : 'Rarely played', groups: [['Locked core', 'gold', s_], ['Core shell', 'green', t_], ['Shell edge', 'teal', p_], ['Signature', 'pink', x_], ['Flex', 'blue', d_], ['Spice', 'red', v_], ['Deep cut', 'violet', r_], ['Rarely played', 'gray', o_]]},
  ppg: {name: 'Results with it', stats: true, by: (c, s) => !s || s[3] === null ? 'No reading' : clearly(s) > 0 ? 'Clearly better' : clearly(s) < 0 ? 'Clearly worse' : s[3] >= 0 ? 'Leans better' : 'Leans worse', groups: [['Clearly better', 'green', t_], ['Leans better', 'teal', p_], ['Leans worse', 'orange', h_], ['Clearly worse', 'red', v_], ['No reading', 'gray', o_]]},
  lift: {name: 'How special to this deck', stats: true, by: (c, s) => !s ? 'Rarely played' : s[1] === null ? 'No reading' : step(s[1], [[10, '10x the field or more'], [3, '3x to 10x'], [1.5, '1.5x to 3x'], [0, 'Played everywhere']]), groups: [['10x the field or more', 'pink', x_], ['3x to 10x', 'violet', r_], ['1.5x to 3x', 'blue', d_], ['Played everywhere', 'gold', s_], ['Rarely played', 'red', v_], ['No reading', 'gray', o_]]},
  play: {name: 'How often played', by: (c, s, share) => step(share, [[.95, '95% or more'], [.75, '75 to 95%'], [.5, '50 to 75%'], [.25, '25 to 50%'], [.1, '10 to 25%'], [0, 'Under 10%']]), groups: [['95% or more', 'gold', s_], ['75 to 95%', 'green', t_], ['50 to 75%', 'teal', p_], ['25 to 50%', 'blue', d_], ['10 to 25%', 'violet', r_], ['Under 10%', 'red', v_]]},
  mana: {name: 'Mana value', by: c => typeOf(c) === 'Land' ? 'Lands' : mvOf(c.cost) >= 5 ? '5 mana or more' : mvOf(c.cost) + ' mana', groups: [['Lands', 'gray', o_], ['0 mana', 'gold', s_], ['1 mana', 'green', t_], ['2 mana', 'teal', p_], ['3 mana', 'blue', d_], ['4 mana', 'violet', r_], ['5 mana or more', 'red', v_]]},
  type: {name: 'Card type', by: c => typeOf(c), groups: [['Land', 'gray', o_], ['Creature', 'green', t_], ['Instant', 'blue', d_], ['Sorcery', 'red', v_], ['Enchantment', 'violet', r_], ['Artifact', 'gold', s_], ['Other', 'pink', x_]]},
  color: {name: 'Color', by: tint_, groups: [['White', 'white', p_], ['Blue', 'blue', d_], ['Black', 'black', r_], ['Red', 'red', v_], ['Green', 'green', t_], ['Two or more', 'gold', x_], ['Colorless', 'orange', s_], ['Land', 'gray', o_]]}};
// The same deck with its cards sorted into the groups of one of these. numbersOf: card -> its cedhstats numbers.
function regroup(d, by, numbersOf, G = GROUPINGS[by]) { if (!G) return d; const at = new Map(G.groups.map((g, i) => [g[0], 'g' + i]));
  return {...d, cards: d.cards.map(c => { const s = numbersOf(c); return {...c, jobs: c.packages, packages: [c.side ? 'side' : at.get(G.by(c, s, s ? s[0] / 100 : c.lists / d.tournaments.lists))]}; })}; }

// Grouping by package: the known packages these decks run whole, then the cards of the first deck's build, then the rest by how common they are.
// lists: [{has: every name in the deck with its commanders, main: its cards' names}]. A card goes to one package only: one that needs it before one it often joins.
const PACK_LOOK = [['green', t_], ['blue', d_], ['violet', r_], ['pink', x_], ['orange', h_], ['teal', p_], ['red', v_]];
function packTheme(lists, packs, kind) { const main = new Set(lists.flatMap(l => l.main)), at = new Map(), count = p => [...at.values()].filter(n => n === p.name).length; let runs = packs.filter(p => lists.some(l => p.needs.every(n => l.has.has(n))));
  for (;;) { at.clear(); for (const part of ['needs', 'extra']) for (const p of runs) for (const n of p[part]) if (main.has(n) && !at.has(n)) at.set(n, p.name);
    const least = runs.reduce((a, b) => !a || count(b) < count(a) ? b : a, null); if (least && (count(least) < 2 || runs.length > PACK_LOOK.length)) runs = runs.filter(p => p !== least); else break; }
  const build = kind && buildOf(kind, n => lists[0].has.has(n)), k = build && kind.builds.indexOf(build), its = build && build.name + ' build', own = n => { const s = build && kind.cards[n]; return !!s && s[k] >= .4 && s[k] - Math.max(...s.filter((_, i) => i !== k)) >= .2; };
  return {by: (c, s, share) => { const n = c.name.split(' // ')[0].replace(/ #\d+$/, ''); return at.get(n) || (own(n) ? its : typeOf(c) === 'Land' ? 'Other lands' : share >= .75 ? 'Core cards' : 'Flex cards'); },
    groups: [...runs.map((p, i) => [p.name, ...PACK_LOOK[i]]), ...(build ? [[its, 'white', s_]] : []), ['Core cards', 'gold', s_], ['Flex cards', 'black', d_], ['Other lands', 'gray', o_]]}; }

// swaps: [{out: name or null, in: name or null}]. Puts a card where a swap still has room, so cutting one package and adding another pairs them up.
const put = (swaps, side, name) => { const free = swaps.findIndex(s => !s[side]); return free < 0 ? [...swaps, {out: null, in: null, [side]: name}] : swaps.map((s, i) => i === free ? {...s, [side]: name} : s); };
const lift_ = (swaps, k, side) => swaps.map((s, i) => i === k ? {...s, [side]: null} : s).filter(s => s.out || s.in);
// deck: Map of name -> copies. Cuts a copy for every 'out', adds one for every 'in'.
function swapped(deck, swaps) { const m = new Map(deck); for (const s of swaps) { if (s.out) { const n = (m.get(s.out) || 0) - 1; n > 0 ? m.set(s.out, n) : m.delete(s.out); } if (s.in) m.set(s.in, (m.get(s.in) || 0) + 1); } return m; }
// Which known build a list is: the first one with enough of its defining cards. The last has none and takes the rest.
const buildOf = (kind, has) => kind.builds.find(b => !b.marks.length || b.marks.filter(has).length >= b.least);
// What a list adds up to: cards, lands, mana, jobs and whole combos
function tally(list, commanders, db, book) { const ids = numbers(db), num = n => ids.get(plain(n)), have = [...list].map(([n, q]) => [num(n), q, n]), at = new Map(have.map(([id], i) => [id, i])), zone = new Set(commanders.map(num));
  const cards = have.map(([id, , n]) => id === undefined ? {name: n, cost: '', type: '', packages: []} : {...cardOf(db.cards[id]), packages: db.cards[id][3] ? db.cards[id][3].split(' ') : []}), found = [];
  for (const [id, l, res] of book.combos) { const all = l.map(i => i < 0 ? -i - 1 : i); if (all.every((c, k) => at.has(c) && l[k] >= 0 || zone.has(c)) && all.some(c => at.has(c))) found.push({id, names: all.map(c => db.cards[c][0].split(' // ')[0]), cards: all.filter(c => at.has(c)).map(c => at.get(c)), result: res.map(r => book.results[r])}); }
  settlePackages(cards, found, db.format); const jobs = {}; let lands = 0, mana = 0, spells = 0, total = 0;
  cards.forEach((c, i) => { const q = have[i][1]; total += q; jobs[c.packages[0]] = (jobs[c.packages[0]] || 0) + q; if (typeOf(c) === 'Land') lands += q; else { spells += q; mana += q * mvOf(c.cost); } });
  return {total, lands, mana: spells ? mana / spells : 0, jobs, combos: found}; }
const CLOSE = 30;
// The lists most like this one. A card few lists play says more than one they all play. lists: sets of card numbers. mine: this deck's.
function closeTo(lists, mine, n = CLOSE) { const count = new Map(); for (const l of lists) for (const i of l) count.set(i, (count.get(i) || 0) + 1); const w = i => Math.log(1 / Math.max(.02, Math.min(.995, count.get(i) / lists.length))); const take = Math.max(8, Math.min(n, Math.floor(lists.length / 4)));
  const near = lists.map(l => { let both = 0, size = 0, same = 0; for (const i of l) { const v = w(i); size += v; if (mine.has(i)) { both += v; same++; } } return {l, by: same === l.size && same === mine.size ? -1 : both / Math.sqrt(size + 1e-9)}; }).filter(x => x.by >= 0).sort((a, b) => b.by - a.by).slice(0, take); // the deck itself is no advice
  const has = new Map(); for (const {l} of near) for (const i of l) if (!mine.has(i)) has.set(i, (has.get(i) || 0) + 1); return {n: near.length, has, count}; }
// How alike a list is to some average ones, 0 to 1. A card that only few of them play says the most. main: Map of names. cols: [{name: share of lists}]
function likeness(main, cols) { const w = new Map(), of = n => w.get(n) ?? w.set(n, Math.log(1 / Math.max(.02, Math.min(.98, cols.reduce((s, c) => s + (c[n] || 0), 0) / cols.length)))).get(n); let mine = 0; for (const [n] of main) mine += of(n);
  return cols.map(c => { let both = 0, its = 0; for (const [n, s] of Object.entries(c)) { const v = of(n); its += v * s * s; if (main.has(n)) both += v * s; } return both / Math.sqrt(mine * its + 1e-9); }); }
if (typeof module !== 'undefined') module.exports = {likeness, closeTo, packTheme, GROUPINGS, RANK, HUE, clearly, typeOf, regroup, put, lift_, swapped, tally, buildOf};
