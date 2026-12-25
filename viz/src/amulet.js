// Amulet Titan: the earliest turn a hand casts its payoff, from the cards you can see. No draws are assumed.
// It plays out every sequence of land drops and ramp, with Amulet, Spelunking, bouncelands, Urza's Saga and transmute.
// Mana in the pool: g green, u blue, f green or blue, c anything else. Lands tap as soon as they can, because mana floats until the end of the main phase.
const BOUNCE = {'Simic Growth Chamber': 'gu', 'Gruul Turf': 'gc', 'Selesnya Sanctuary': 'gc', 'Golgari Rot Farm': 'gc', 'Boros Garrison': 'cc', 'Azorius Chancery': 'uc', 'Dimir Aqueduct': 'uc', 'Izzet Boilerworks': 'uc', 'Orzhov Basilica': 'cc', 'Rakdos Carnarium': 'cc'};
const CREATURE = {'Arboreal Grazer': [0, 1], 'Primeval Titan': [4, 2], 'Azusa, Lost but Seeking': [2, 1], 'Dryad of the Ilysian Grove': [2, 1], 'Cultivator Colossus': [4, 3], 'Sakura-Tribe Scout': [0, 1]}; // generic, green
const DROPS = {'Azusa, Lost but Seeking': 2, 'Dryad of the Ilysian Grove': 1}, FETCH = /^(Misty Rainforest|Verdant Catacombs|Windswept Heath|Wooded Foothills|Prismatic Vista)$/;
const NICK = {'Primeval Titan': 'Titan', 'Amulet of Vigor': 'Amulet', 'Arboreal Grazer': 'Grazer', "Green Sun's Zenith": 'Zenith', "Summoner's Pact": 'Pact', "Urza's Saga": 'Saga', 'Boseiju, Who Endures': 'Boseiju', 'Otawara, Soaring City': 'Otawara', 'Yavimaya, Cradle of Growth': 'Yavimaya', 'Azusa, Lost but Seeking': 'Azusa', 'Dryad of the Ilysian Grove': 'Dryad', 'Simic Growth Chamber': 'Growth Chamber', 'Sakura-Tribe Scout': 'Scout', 'The Mycosynth Gardens': 'Mycosynth Gardens'};
const LEGEND = /^(Boseiju, Who Endures|Otawara, Soaring City|Yavimaya, Cradle of Growth|Urborg, Tomb of Yawgmoth)$/;
const PLAIN = /^(Crumbling Vestige|The Mycosynth Gardens|Cavern of Souls|Urza's Cave|Gemstone Caverns)$/; // tap for colorless, whatever else they can do
const nick = n => NICK[n] || n;
const without = (l, x) => { const i = l.indexOf(x), o = l.slice(); o.splice(i, 1); return o; }, each = l => [...new Set(l)];

// facts: name -> {land, mana, tapped} for every card in the deck. lib: the library as {name: copies}.
function amuletGame(facts, lib) {
  const land = n => !!(facts[n] && facts[n].land), has = n => (lib[n] || 0) > 0;
  const prod = (n, s) => { if (n === 'Vesuva' || n === 'none') return ''; if (BOUNCE[n]) return BOUNCE[n]; const m = FETCH.test(n) ? 'G' : PLAIN.test(n) ? 'C' : (facts[n] || {}).mana || 'C', ya = s.bf.some(l => l.as === 'Yavimaya, Cradle of Growth') || s.dryad, g = m.includes('G') || ya, u = m.includes('U') || s.dryad; return g && u ? 'f' : g ? 'g' : u ? 'u' : 'c'; };
  const forest = s => s.dryad || s.bf.some(l => /^(Forest|Dryad Arbor|Yavimaya, Cradle of Growth)$/.test(l.as) || (facts[l.as] || {}).forest);
  const add = (s, m, times = 1) => { for (let i = 0; i < times; i++) for (const k of m) s[k]++; };
  const pay = (s, n, g = 0, u = 0) => { // colored first, then the least useful mana for the rest
    if (s.g + s.f < g || s.u + s.f < u || s.g + s.u + s.f < g + u || s.g + s.u + s.f + s.c < n + g + u) return null; const o = {...s};
    for (const [k, need] of [['g', g], ['u', u]]) { const a = Math.min(o[k], need); o[k] -= a; o.f -= need - a; } if (o.f < 0) return null;
    for (const k of o.hand.includes('Tolaria West') ? ['c', 'g', 'u', 'f'] : ['c', 'u', 'g', 'f']) { const a = Math.min(o[k], n); o[k] -= a; n -= a; } return o; };
  const say = (s, t) => ({...s, log: [...s.log, t]});
  // A land arrives. forced: a card put it in tapped. Returns every way it can go: what a copy copies, and what a bounceland returns.
  function enter(s, n, words, forced) { const out = [], forms = [n];
    if (n === 'Vesuva') { forms.pop(); forms.push(...each(s.bf.map(l => l.as)).filter(x => x !== 'none')); if (!forms.length) forms.push('none'); }
    if (n === 'Echoing Deeps') forms.push(...each(s.grave));
    for (const as of forms) { const o = {...s, bf: s.bf.slice()}, copy = as !== n && as !== 'none', printed = copy || !!BOUNCE[as] || (as === 'Shifting Woodland' || as === 'Castle Garenbrig' ? !forest(s) : !!(facts[as] || {}).tapped);
      if (LEGEND.test(as)) o.bf = o.bf.filter(l => l.as !== as); // a second copy replaces the first
      const me = {n, as, ch: as === "Urza's Saga" ? 1 : 0}; o.bf.push(me); const taps = as === 'Dryad Arbor' ? 0 : printed ? Math.max(o.A, o.S) : forced ? o.S || o.A : 1;
      add(o, prod(as, o), taps); if (as === 'Crumbling Vestige') o.f++; const what = nick(n) + (copy ? ` as ${nick(as)}` : '');
      if (!BOUNCE[as]) { out.push(say(o, words(what))); continue; }
      for (const back of each(o.bf.map(l => l.n))) { const i = o.bf.findLastIndex(l => l.n === back && (l !== me || o.bf.filter(q => q.n === back).length === 1)), b = o.bf.filter((_, k) => k !== i); out.push(say({...o, bf: b, hand: [...o.hand, back].sort()}, `${words(what)}, returning ${back === n && o.bf[i] === me ? 'itself' : nick(back)}`)); } }
    return out; }
  const drop = (s, words, forced) => each(s.hand.filter(land)).flatMap(n => enter({...s, hand: without(s.hand, n)}, n, w => words(w), forced));
  const spell = (s, n, ...cost) => { const o = s.hand.includes(n) && pay(s, ...cost); return o && {...o, hand: without(o.hand, n)}; };
  function arrive(s, n, how) { // a creature that is not the payoff
    if (n === 'Arboreal Grazer') { const l = drop(s, w => `${how}, putting in ${w}`, true); return l.length ? l : [say(s, how)]; }
    const o = say({...s, extra: s.extra + (DROPS[n] || 0), drops: s.drops + (DROPS[n] || 0), scout: s.scout + (n === 'Sakura-Tribe Scout' ? 1 : 0)}, how); if (n.startsWith('Dryad of')) o.dryad = true; return [o]; }
  const effect = s => s.A > 0 || s.S > 0;
  function wins(s) { const out = [], win = (o, kind, t) => o && out.push({...say(o, t), kind});
    win(spell(s, 'Primeval Titan', 4, 2), 'Primeval Titan', 'Cast Titan'); if (has('Primeval Titan')) win(spell(s, "Green Sun's Zenith", 6, 1), 'Primeval Titan', 'Zenith for Titan');
    win(spell(s, 'Cultivator Colossus', 4, 3), 'Cultivator Colossus', 'Cast Cultivator Colossus');
    if (effect(s) && (s.bf.length >= 4 || s.A >= 2 && s.bf.length >= 3)) { win(spell(s, 'Scapeshift', 2, 2), 'Scapeshift', `Cast Scapeshift with ${s.bf.length} lands`); if (s.device) win(pay(s, 3, 2), 'Genesis Device', `Sacrifice Genesis Device with ${s.bf.length} lands`); }
    return out; }
  function next(s) { const out = []; let o;
    if (s.drops > 0) out.push(...drop({...s, drops: s.drops - 1}, w => `Play ${w}`, false));
    if ((o = spell(s, 'Amulet of Vigor', 1))) out.push(say({...o, A: o.A + 1}, 'Cast Amulet'));
    if ((o = spell(s, 'Spelunking', 2, 1))) { o.S = 1; const l = drop(o, w => `Cast Spelunking, putting in ${w}`, false); out.push(...l.length ? l : [say(o, 'Cast Spelunking')]); }
    if ((o = spell(s, 'Explore', 1, 1))) out.push(say({...o, drops: o.drops + 1}, 'Cast Explore'));
    if (!s.device && has('Forest') && (o = spell(s, 'Genesis Device', 2, 1))) out.push(...enter({...o, device: true}, 'Forest', () => 'Cast Genesis Device for Forest', true));
    for (const n of Object.keys(CREATURE)) if (n !== 'Primeval Titan' && n !== 'Cultivator Colossus') { const [a, g] = CREATURE[n]; if ((o = spell(s, n, a, g))) out.push(...arrive(o, n, 'Cast ' + nick(n))); if (has(n) && (o = spell(s, "Green Sun's Zenith", a + g, 1))) out.push(...arrive(o, n, 'Zenith for ' + nick(n))); }
    if (has('Dryad Arbor') && !s.hand.includes('Dryad Arbor') && !s.bf.some(l => l.n === 'Dryad Arbor') && (o = spell(s, "Green Sun's Zenith", 0, 1))) out.push(...enter(o, 'Dryad Arbor', () => 'Zenith for Dryad Arbor', false));
    if (s.hand.includes("Summoner's Pact")) for (const n of Object.keys(CREATURE)) if (has(n)) out.push(say({...s, hand: [...without(s.hand, "Summoner's Pact"), n].sort(), pact: s.pact + 1}, `Pact for ${nick(n)}`));
    if (has("Summoner's Pact") && !s.hand.includes("Summoner's Pact") && (o = spell(s, 'Tolaria West', 1, 0, 2))) out.push(say({...o, hand: [...o.hand, "Summoner's Pact"].sort(), grave: [...o.grave, 'Tolaria West']}, 'Transmute Tolaria West for Pact'));
    if (s.A && s.bf.some(l => l.as === 'The Mycosynth Gardens') && (o = pay(s, 2))) { const i = o.bf.findIndex(l => l.as === 'The Mycosynth Gardens'); out.push(say({...o, A: o.A + 1, bf: o.bf.filter((_, k) => k !== i)}, 'Turn Mycosynth Gardens into a second Amulet')); }
    return out; }
  const at = (l, i) => l.as + (l.ch || '') + (l.n === l.as ? '' : '<' + l.n), board = s => [s.hand.join('|'), s.bf.map(at).sort().join('|'), s.A, s.S, s.extra, s.scout, +s.device, +s.dryad, s.found, s.grave.slice().sort().join('|')].join(';'), all = s => [board(s), s.g, s.u, s.f, s.c, s.drops, s.pact].join(';');
  function begin(s, draw) { // untap, draw, Saga chapters, then every land taps
    let o = {...s, g: 0, u: 0, c: 0, f: 0, drops: 1 + s.extra, bf: s.bf.map(l => ({...l, ch: l.ch ? l.ch + 1 : 0})), hand: draw ? [...s.hand, draw].sort() : s.hand, log: []};
    for (const l of o.bf) add(o, prod(l.as, o)); for (const l of o.bf.filter(l => l.ch >= 3)) { o = {...o, bf: o.bf.filter(x => x !== l), grave: [...o.grave, l.n]}; if ((lib['Amulet of Vigor'] || 0) - o.found > 0) o = say({...o, A: o.A + 1, found: o.found + 1}, 'Saga finds Amulet'); }
    let l = [o]; for (let i = 0; i < s.scout; i++) l = l.flatMap(x => { const d = drop(x, w => `Scout puts in ${w}`, false); return d.length ? d : [x]; }); return l; }
  const worth = s => ({'Primeval Titan': 4, 'Cultivator Colossus': 3, Scapeshift: 3, 'Genesis Device': 2})[s.kind] + (effect(s) ? 3 : 0) - s.pact - .05 * (s.log.length + s.turns.flatMap(t => t[1]).length) + .02 * (s.g + s.u + s.f + s.c);
  // The first turn that lands a payoff, and the best way to do it. draws: {turn: card drawn}.
  function solve(hand, {last = 4, draws = {}} = {}) {
    let states = [{hand: hand.slice().sort(), bf: [], A: 0, S: 0, extra: 0, scout: 0, device: false, dryad: false, grave: [], pact: 0, found: 0, log: [], turns: []}], looked = 0;
    for (let t = 1; t <= last; t++) { let best = null; const ends = new Map(), seen = new Set(), todo = states.flatMap(s => begin(s, draws[t]));
      while (todo.length) { const s = todo.pop(), k = all(s); if (seen.has(k)) continue; seen.add(k); looked++;
        const w = wins(s); for (const x of w) if (!best || worth(x) > worth(best)) best = x; if (w.length) continue;
        const moves = next(s); todo.push(...moves);
        if (!s.pact && (!s.drops || !s.hand.some(land))) { const b = board(s), old = ends.get(b); if (!old || old.log.length > s.log.length) ends.set(b, s); } }
      if (best) return {turn: t, kind: best.kind, turns: [...best.turns, [t, best.log]], amulets: best.A, spelunking: best.S, pact: best.pact > 0, lands: best.bf.length, score: worth(best), looked};
      states = [...ends.values()].map(s => ({...s, turns: [...s.turns, [t, s.log]]})); }
    return {turn: null, looked}; }
  return {solve};
}
// What the hand holds of the guide's four ingredients
const PARTS = [['amulet', 'Amulet', ['Amulet of Vigor', "Urza's Saga", 'Spelunking']], ['ramp', 'Other ramp', ['Arboreal Grazer', "Green Sun's Zenith", 'Spelunking', 'Explore', 'Azusa, Lost but Seeking', 'Dryad of the Ilysian Grove', 'Genesis Device', 'Sakura-Tribe Scout']], ['bounce', 'Bounceland or Vestige', [...Object.keys(BOUNCE), 'Crumbling Vestige']], ['payoff', 'Payoff', ['Primeval Titan', "Summoner's Pact", "Green Sun's Zenith", 'Scapeshift', 'Cultivator Colossus', 'Tolaria West']]];
const ingredients = hand => PARTS.map(([id, name, l]) => ({id, name, have: each(hand.filter(n => l.includes(n)))}));
// Which of the guide's lines fit this hand, most telling first
function quotesFor(hand, r) { const h = n => hand.includes(n), part = Object.fromEntries(ingredients(hand).map(p => [p.id, p.have.length > 0])), out = [], amulet = h('Amulet of Vigor');
  if (amulet && h("Urza's Saga") && part.bounce && (h('Primeval Titan') || h("Summoner's Pact"))) out.push('saga_amulet');
  if (!part.payoff) out.push('no_payoff'); if (!part.amulet) out.push(h('Arboreal Grazer') && r.turn === 3 ? 'grazer' : 'no_amulet'); if (amulet && !part.bounce) out.push('no_bounce'); if (amulet && part.bounce && !part.ramp) out.push('no_ramp');
  if (!amulet && h("Urza's Saga")) out.push('saga'); if (r.turn === 4 && !r.amulets && !r.spelunking) out.push('slow'); if (r.kind === 'Scapeshift') out.push('shift');
  if (out.length < 2 && amulet && r.turn && r.turn <= 3) out.push('amulet'); if (!out.length) out.push('weigh'); return out.slice(0, 3); }
const isAmulet = l => ['Amulet of Vigor', 'Primeval Titan'].every(n => l.some(c => !c.side && c.name === n));
// The line for a hand of `size` out of the drawn cards, then the cards that would make it a turn faster. Yields so a phone stays responsive.
async function planAmulet(drawn, size, own, onDraw, tell, alive = () => true, budget = 6000) { const front = c => c.name.split(' // ')[0].replace(/ #\d+$/, ''), main = own.filter(c => !c.side), facts = {}, rest = new Map(), rest_ = new Set(drawn), wait = () => new Promise(r => setTimeout(r));
  for (const c of main) { facts[front(c)] = {land: c.type.includes('Land'), mana: c.mana, tapped: c.tapped, forest: /Forest/.test(c.type)}; if (!rest_.has(c)) rest.set(front(c), (rest.get(front(c)) || 0) + 1); }
  const picks = []; (function go(from, l) { if (l.length === drawn.length - size) return picks.push(l); for (let i = from; i < drawn.length; i++) go(i + 1, [...l, i]); })(0, []);
  const seen = new Set(); let best = null; for (const bottom of picks) { const hand = drawn.filter((_, i) => !bottom.includes(i)).map(front), k = hand.slice().sort().join(); if (seen.has(k)) continue; seen.add(k); await wait(); if (!alive()) return;
    const lib = Object.fromEntries(rest); for (const i of bottom) lib[front(drawn[i])] = (lib[front(drawn[i])] || 0) + 1; const game = gone => amuletGame(facts, gone.reduce((l, n) => ({...l, [n]: l[n] - 1}), lib)), /* the library without the cards drawn from it */ r = game([]).solve(hand), parts = ingredients(hand).filter(p => p.have.length).length;
    const v = r.turn ? 100 - 20 * r.turn + r.score : parts + Math.min(3, hand.filter(n => facts[n].land).length); if (!best || v > best.v) best = {v, r, hand, bottom, game}; }
  const {r, hand, bottom, game} = best, p = {goal: r.turn ? {turn: r.turn, title: r.kind, turns: r.turns} : null, turns: r.turns, r, bottom, hand, facts, stuck: [], outs: null, left: main.length - drawn.length}; tell(p);
  const outs = []; if (r.turn !== 2) for (const [n, copies] of rest) { await wait(); if (!alive()) return; const t = game([n]).solve(hand, {last: r.turn ? r.turn - 1 : 4, draws: {[onDraw ? 1 : 2]: n}}).turn; if (t) outs.push([n, copies, t]); }
  p.outs = outs.sort((a, b) => a[2] - b[2] || b[1] - a[1]); tell(p);
  if (r.turn && r.turn <= 3) return; // already there without help
  // Then play the hand out with random draws. It sees them coming when it picks a line, so this runs a little high.
  const deck = [...rest].flatMap(([n, k]) => Array(k).fill(n)), by = {2: 0, 3: 0, 4: 0}, N = 100, until = Date.now() + budget; for (let g = 1; g <= N; g++) { await wait(); if (!alive()) return;
    const l = deck.slice(), draws = {}; for (let t = onDraw ? 1 : 2; t <= 4; t++) draws[t] = l.splice(Math.floor(Math.random() * l.length), 1)[0]; const t = game(Object.values(draws)).solve(hand, {draws}).turn; for (const k of [2, 3, 4]) if (t && t <= k) by[k]++;
    if (g === N || g >= 25 && Date.now() > until) { p.odds = {3: by[3] / g, 4: by[4] / g, games: g}; return tell(p); } } }
// As a worker, so the search never makes the page stutter
if (typeof document === 'undefined' && typeof postMessage === 'function' && typeof module === 'undefined') onmessage = e => { const {at, size, own, onDraw} = e.data; planAmulet(at.map(i => own[i]), size, own, onDraw, p => postMessage({goal: p.goal, turns: p.turns, r: p.r, bottom: p.bottom, hand: p.hand, stuck: [], outs: p.outs, left: p.left, odds: p.odds})); };
if (typeof module !== 'undefined') module.exports = {ingredients, quotesFor, isAmulet, planAmulet, amuletGame, nick, BOUNCE};
