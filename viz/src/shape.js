// Turns any decklist into the data the page draws. Used at build time for the meta decks and in the
// browser for imported ones, so both get the same kind of map. Same method as viz/build_layout.py:
//   distance = 75% how rarely two cards share a list (1 - phi, shrunk when few lists decide it) + 25% different package
//   then SMACOF to 3D, a minimum gap, and the widest axis across the screen.
// Mana value and colors from a printed cost such as '{X}{1}{G/W}'
const mvOf = cost => [...cost.split(' // ')[0].matchAll(/{([^}]+)}/g)].reduce((s, [, m]) => s + (/^\d+/.test(m) ? parseInt(m) : m === 'X' ? 0 : 1), 0);
// Can this tutor rule get this card? See finds() in build_cards.py for the rule's fields.
function gets(rule, row) { if (rule === 1) return true; const type = row[2].split(' // ')[0].toLowerCase(), e = row[5] || {}, mv = mvOf(row[1]), [pow, tou] = (e.p || '/').split('/').map(v => parseInt(v) || 0), front = row[1].split(' // ')[0];
  const is = w => w === 'permanent' ? !/instant|sorcery/.test(type) : type.split(/[^a-z']+/).includes(w);
  return rule.some(a => (a.t || []).every(w => w[0] === '!' ? !is(w.slice(1)) : is(w)) && !(mv > a.hi) && !(mv < a.lo) && (!a.cost || /^{[01]}$/.test(front)) && (!a.col || front.includes(a.col)) && !(a.pow !== undefined && (!e.p || pow > a.pow)) && !(a.tou !== undefined && (!e.p || tou > a.tou)) && (!a.mana || !!e.m)); }
const ORDER = ['land', 'oracle', 'tutor', 'cardeng', 'manaeng', 'fast', 'toolbox', 'combo', 'answer', 'threat', 'disrupt', 'side', ...Array.from({length: 12}, (_, i) => 'g' + i)]; // every format's packages; the order only settles cEDH's main package
const SIDEBOARD = 32768; // added to a card's number in lists when it is in the sideboard
const readLists = buf => { const a = new Uint16Array(buf), out = []; for (let i = 0; i < a.length; i += a[i] + 1) out.push(a.subarray(i + 1, i + 1 + a[i])); return out; };
const imageOf = id => { const k = id.replace('+', ''), u = f => `https://cards.scryfall.io/normal/${f}/${k[0]}/${k[1]}/${k}.jpg`; return id.endsWith('+') ? [u('front'), u('back')] : [u('front')]; };
const cardOf = r => { const e = r[5] || {}; return {name: r[0], cost: r[1], type: r[2], mana: e.m, tapped: e.t, dork: e.d, rock: e.r, colors: e.c}; };

// Combo pieces join that package too, then the first match in ORDER leads
function settlePackages(cards, found, format) {
  for (const v of found) for (const i of v.cards) if (!cards[i].packages.includes('combo') && !cards[i].packages.includes('oracle')) cards[i].packages.push('combo');
  if (format) { for (const c of cards) { if (!c.packages.length) c.packages = ['toolbox']; if (c.side && c.packages[0] !== 'side') c.packages.unshift('side'); } return; } // the card table already puts the main job first
  for (const c of cards) { const spell = !c.type.split(' // ')[0].includes('Land'), l = ORDER.filter(p => c.packages.includes(p));
    c.packages = l.length ? spell && l[0] === 'land' && l.length > 1 ? [...l.slice(1), 'land'] : l : ['toolbox']; } }

// main: [[card number or an unknown name, copies, true if in the sideboard]]. cmd: card numbers of the commanders.
// Yields now and then so a phone stays responsive; run it with `await`.
async function shapeDeck(db, combos, lists, main, cmd, pause = () => null) {
  const n = main.length, at = new Map(main.map(([id, , side], i) => [side && typeof id === 'number' ? id + SIDEBOARD : id, i])), zone = new Set(cmd);
  const cards = main.map(([id, , side]) => typeof id === 'number' ? {...cardOf(db.cards[id]), ...side && {side}, packages: db.cards[id][3] ? db.cards[id][3].split(' ') : [], img: imageOf(db.cards[id][4])}
    : {name: id, ...side && {side}, cost: '', type: 'Not in the card data', packages: [], img: []});
  // combos this deck completes, commanders included
  const found = [];
  for (const [id, ids, res] of combos.combos) {
    let ok = true, mine = 0; const all = ids.map(i => i < 0 ? -i - 1 : i);
    for (let k = 0; k < ids.length && ok; k++) { if (at.has(all[k]) && ids[k] >= 0) mine++; else ok = zone.has(all[k]); }
    if (ok && mine) found.push({id, cards: all.filter(i => at.has(i)).map(i => at.get(i)), zone: all.filter(i => !at.has(i)).map(i => db.cards[i][0]), result: res.map(r => combos.results[r])});
  }
  settlePackages(cards, found, db.format);

  // how often cards share a list
  const N = lists.length, cnt = new Float64Array(n), both = Array.from({length: n}, () => new Float64Array(n));
  for (const l of lists) { const h = []; for (const id of l) { const i = at.get(id); if (i !== undefined) h.push(i); }
    for (const i of h) { cnt[i]++; for (const j of h) both[i][j]++; } }
  const phi = both.map((row, i) => Array.from(row, (b, j) => { if (i === j) return 1; const p = cnt[i] / N, q = cnt[j] / N, d = Math.sqrt(p * (1 - p) * q * (1 - q));
    const few = Math.min(cnt[i], N - cnt[i], cnt[j], N - cnt[j]); return d > 0 ? (b / N - p * q) / d * few / (few + 25) : 0; }));
  const vec = cards.map(c => { const v = ORDER.map(p => { const k = c.packages.indexOf(p); return k < 0 ? 0 : k ? .6 : 1; }), s = Math.hypot(...v); return v.map(x => x / s); });
  const D = phi.map((row, i) => row.map((f, j) => i === j ? 0 : .75 * (1 - f) + .25 * (1 - vec[i].reduce((s, x, k) => s + x * vec[j][k], 0))));

  // SMACOF from a few seeded starts, keep the best
  let seed = 7; const rnd = () => (seed = (seed * 1664525 + 1013904223) % 4294967296) / 4294967296 - .5;
  let best = null, tick = Date.now(); let sumD = 0; for (const r of D) for (const v of r) sumD += v * v;
  for (let s = 0; s < 6; s++) {
    let X = Float64Array.from({length: n * 3}, rnd), last = Infinity;
    for (let it = 0; it < 1200; it++) {
      const Y = new Float64Array(n * 3); let stress = 0;
      for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
        const dx = X[i * 3] - X[j * 3], dy = X[i * 3 + 1] - X[j * 3 + 1], dz = X[i * 3 + 2] - X[j * 3 + 2], d = Math.sqrt(dx * dx + dy * dy + dz * dz), w = D[i][j]; stress += 2 * (d - w) * (d - w);
        if (d > 1e-12) { const r = w / d / n; Y[i * 3] += r * dx; Y[i * 3 + 1] += r * dy; Y[i * 3 + 2] += r * dz; Y[j * 3] -= r * dx; Y[j * 3 + 1] -= r * dy; Y[j * 3 + 2] -= r * dz; } }
      stress /= sumD; if (last - stress < 1e-8) break; last = stress; X = Y;
      if (Date.now() - tick > 40) { await pause(); tick = Date.now(); }
    }
    if (!best || last < best.stress) best = {X, stress: last};
  }
  let P = Array.from({length: n}, (_, i) => [...best.X.slice(i * 3, i * 3 + 3)]);
  const center = () => { for (let k = 0; k < 3; k++) { const m = P.reduce((s, p) => s + p[k], 0) / n; for (const p of P) p[k] -= m; } };
  const unit = () => { const m = Math.max(...P.map(p => Math.hypot(...p))) || 1; for (const p of P) for (let k = 0; k < 3; k++) p[k] /= m; };
  center(); unit();
  for (let it = 0; it < 400; it++) { let worst = 0; const Q = P.map(p => p.slice()); // keep cards far enough apart to tap
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) { const v = P[i].map((x, k) => x - P[j][k]), d = Math.hypot(...v), push = .17 - d;
      if (push > 0) { worst = Math.max(worst, push); for (let k = 0; k < 3; k++) { const m = .5 * push * (d > 1e-9 ? v[k] / d : k === 0 ? 1 : 0); Q[i][k] += m; Q[j][k] -= m; } } }
    P = Q; if (worst < 1e-4) break; }
  center();
  // widest axis across: principal axes by power iteration
  const C = [0, 1, 2].map(a => [0, 1, 2].map(b => P.reduce((s, p) => s + p[a] * p[b], 0))), axes = [];
  for (let k = 0; k < 3; k++) { let v = [1, .7, .4]; for (let it = 0; it < 300; it++) { let w = C.map(r => r.reduce((s, x, i) => s + x * v[i], 0));
      for (const a of axes) { const d = w.reduce((s, x, i) => s + x * a[i], 0); w = w.map((x, i) => x - d * a[i]); }
      const m = Math.hypot(...w) || 1; v = w.map(x => x / m); }
    const big = v.reduce((a, b) => Math.abs(b) > Math.abs(a) ? b : a); axes.push(big < 0 ? v.map(x => -x) : v); }
  P = P.map(p => axes.map(a => a.reduce((s, x, i) => s + x * p[i], 0))); unit();

  cards.forEach((c, i) => {
    c.xyz = P[i].map(v => +v.toFixed(4)); c.lists = cnt[i];
    const o = cards.map((_, j) => j).filter(j => j !== i), dist = j => Math.hypot(...P[i].map((v, k) => v - P[j][k]));
    c.near = o.slice().sort((a, b) => dist(a) - dist(b)).slice(0, 4);
    c.pairs = o.filter(j => phi[i][j] >= .15).sort((a, b) => phi[i][b] - phi[i][a]).slice(0, 4).map(j => ({card: j, with: +(both[i][j] / cnt[i]).toFixed(3), phi: +phi[i][j].toFixed(3)}));
  });
  // Extra copies of a basic: same spot on the map, but their own card when drawing hands
  main.forEach(([, copies], i) => { for (let k = 2; k <= copies; k++) cards.push({...cards[i], name: `${cards[i].name} #${k}`, copy: i}); });
  return {cards, combos: found, ...interactions(db, combos, cards, found, cmd.map(i => db.cards[i][0])), stress: +Math.sqrt(best.stress).toFixed(3), commanders: cmd.map(i => ({...cardOf(db.cards[i]), img: imageOf(db.cards[i][4])}))};
}

// The two kinds of line.
// links, two cards share a combo (Commander Spellbook): [card, card, known combos holding both, 1 if this deck has every piece of one].
// seek, a tutor gets the card: {tutor: [its own words, 'any' or card list]}. A commander that tutors is stored as c0 or c1.
function interactions(db, book, cards, found, commanders) {
  const ids = numbers(db), of = n => ids.get(plain(n.split(' // ')[0])), at = new Map(), seen = new Map(), seek = {}, key = (i, j) => Math.min(i, j) + '-' + Math.max(i, j);
  cards.forEach((c, i) => { const id = of(c.name); if (c.copy === undefined && !c.side && id !== undefined) at.set(id, i); });
  for (const [, l] of book.combos) { const mine = [...new Set(l.map(i => i < 0 ? -i - 1 : i))].filter(i => at.has(i)).map(i => at.get(i));
    mine.forEach((i, k) => { for (const j of mine.slice(k + 1)) seen.set(key(i, j), (seen.get(key(i, j)) || 0) + 1); }); }
  const whole = new Set(); for (const v of found) v.cards.forEach((i, k) => { for (const j of v.cards.slice(k + 1)) if (i !== j) whole.add(key(i, j)); });
  const look = (id, name, self) => { const f = id !== undefined && (db.cards[id][5] || {}).f; if (f) seek[name] = [f[0], f[1] === 1 ? 'any' : [...at].filter(([t, i]) => i !== self && gets(f[1], db.cards[t])).map(([, i]) => i)]; };
  for (const [id, i] of at) look(id, i, i); commanders.map(of).forEach((id, k) => look(id, 'c' + k, -1));
  return {v: 3, links: [...new Set([...seen.keys(), ...whole])].map(k => [...k.split('-').map(Number), Math.max(seen.get(k) || 0, 1), +whole.has(k)]), seek};
}

// Two decks compared package by package. Every package has one cloud per deck, sharing a center; a cloud's area is its number of
// cards, so the bigger color puts more cards there. Each card counts once, in its main package. Returns a's cards first, in order.
// xyz is the exploded view, flat on with nothing hidden. home is the same cards on one sphere.
const SPOT = {land: [-.55, .55], cardeng: [.05, .85], fast: [.6, .5], answer: [-.05, -.25], tutor: [-.75, -.35], manaeng: [.75, -.2], lead: [.05, .2], combo: [-.4, -.85], oracle: [.1, -.8], toolbox: [.55, -.75], threat: [.7, -.15], disrupt: [.1, -.8], side: [.95, -.9]}; // g0 to g11 are the groups of swaps.js, set in a ring
for (let i = 0; i < 12; i++) SPOT['g' + i] = [.8 * Math.sin(i * .5236), .8 * Math.cos(i * .5236)];
function overlayDeck(a, b) {
  const key = c => plain(c.name.split(' // ')[0]) + (c.copy === undefined ? '' : c.name.match(/ #\d+$/)[0]) + (c.side ? ' side' : ''), cards = a.cards.map(c => ({...c, in: 'a', near: []})), at = new Map(cards.map((c, i) => [key(c), i])), to = [];
  b.cards.forEach((c, i) => { const j = at.get(key(c)); if (j !== undefined) { cards[j].in = 'ab'; cards[j].lists2 = c.lists; to[i] = j; } else { to[i] = cards.length; cards.push({...c, in: 'b', near: [], lists2: c.lists, from: i}); } });
  for (const c of cards) if (c.from !== undefined) { c.pairs = c.pairs.map(q => ({...q, card: to[q.card]})); if (c.copy !== undefined) c.copy = to[c.copy]; delete c.from; }
  // A shared card uses the open deck's label, so it can never count for two packages.
  const packs = ORDER.map((id, n) => { const m = cards.map((_, i) => i).filter(i => cards[i].packages[0] === id), count = s => m.filter(i => cards[i].in.includes(s)).length;
    return {id, m, a: count('a'), b: count('b'), xyz: [...SPOT[id], n % 2 ? .15 : -.15]}; }).filter(p => p.m.length);
  const heads = new Map(), boss = {a: [], b: []}; for (const [w, d] of [['a', a], ['b', b]]) for (const c of (d.deck || {}).commanders || []) { const o = typeof c === 'string' ? {name: c} : c, old = heads.get(o.name); if (old) old.in = 'ab'; else heads.set(o.name, {type: 'Commander', cost: '', img: [], ...o, in: w, lead: true, packages: ['lead'], near: [], pairs: []}); boss[w].push(o.name); }
  if (b.cards.length) globe(cards, packs);
  const hq = {id: 'lead', m: [], a: boss.a.length && 3, b: boss.b.length && 3, xyz: [...SPOT.lead, 0], home: [0, 0, 0]}; if (heads.size) packs.push(hq); // commanders get one small cloud, not sized by count
  const R = p => Math.sqrt(Math.max(p.a, p.b)), unit = .085, gap = 1.5; for (const p of packs) { p.xyz[0] /= unit; p.xyz[1] /= unit; }
  for (let it = 0; it < 900; it++) { for (const p of packs) { p.xyz[0] *= .99; p.xyz[1] *= .99; } // squeeze together, but never let two clouds touch
    for (const p of packs) for (const q of packs) { if (p === q) continue; const x = p.xyz[0] - q.xyz[0], y = p.xyz[1] - q.xyz[1], d = Math.hypot(x, y) || 1e-9, push = (R(p) + R(q) + gap - d) / 2;
      if (push > 0) { p.xyz[0] += x / d * push; p.xyz[1] += y / d * push; q.xyz[0] -= x / d * push; q.xyz[1] -= y / d * push; } } }
  const box = [0, 1].map(k => [Math.min(...packs.map(p => p.xyz[k] - R(p))), Math.max(...packs.map(p => p.xyz[k] + R(p) + (k ? gap : 0)))]), size = 2 / Math.max(...box.map(([x, y]) => y - x));
  for (const p of packs) { for (const k of [0, 1]) p.xyz[k] = (p.xyz[k] - (box[k][0] + box[k][1]) / 2) * size; p.ra = Math.sqrt(p.a) * size; p.rb = Math.sqrt(p.b) * size; }
  depths(packs); for (const p of packs) {
    // shared cards in the middle, then each deck's own cards out to the edge of its own cloud
    const core = Math.min(p.ra, p.rb) * Math.sqrt(p.m.filter(i => cards[i].in === 'ab').length / p.m.length), seen = {ab: 0, a: 0, b: 0}, many = {ab: 0, a: 0, b: 0}; for (const i of p.m) many[cards[i].in]++;
    p.m.sort((x, y) => cards[y].in.length - cards[x].in.length).forEach((i, n) => { const who = cards[i].in, f = (seen[who]++ + .5) / many[who], [lo, hi] = who === 'ab' ? [0, core] : [core, (who === 'a' ? p.ra : p.rb)], end = hi * .9;
      const r = Math.sqrt(lo * lo + f * Math.max(0, end * end - lo * lo)), t = n * 2.39996, z = Math.sqrt(Math.max(0, end * end - r * r)) * .8 * (n % 2 ? 1 : -1);
      cards[i].xyz = [p.xyz[0] + r * Math.cos(t), p.xyz[1] + r * Math.sin(t), p.xyz[2] + z]; }); }
  const crew = [...heads.values()], spread = (i, r) => crew.length < 2 ? [0, 0, 0] : [r * Math.cos(Math.PI + i * 2 * Math.PI / crew.length), r * Math.sin(Math.PI + i * 2 * Math.PI / crew.length), 0], seat = new Map();
  crew.forEach((c, i) => { c.xyz = spread(i, Math.max(hq.ra, hq.rb) * .55).map((v, k) => v + hq.xyz[k]); c.home = spread(i, .13); seat.set(c.name, cards.length); hq.m.push(cards.length); cards.push(c); });
  // lines: a's, then b's; one that both decks have is drawn once
  const lines = new Map(), add = (w, d, go) => { const line = (kind, x, y, more) => { const swap = kind === 'combo' && x > y, k = kind + (swap ? y + '-' + x : x + '-' + y), old = lines.get(k); if (old) { if (old.in !== w) old.in = 'ab'; old.full ||= more.full; } else lines.set(k, {kind, i: swap ? y : x, j: swap ? x : y, ...more, in: w}); };
    for (const [x, y, n, full] of d.links || []) line('combo', go(x), go(y), {n, full});
    for (const [k, [, l]] of Object.entries(d.seek || {})) { const from = k[0] === 'c' ? seat.get(boss[w][k[1]]) : go(+k); cards[from].seek ||= d.seek[k][0]; if (l === 'any') cards[from].any = true; else for (const x of l) line('tutor', from, go(x), {n: 1}); } };
  add('a', a, i => i); add('b', b, i => to[i]);
  return {cards, packs, links: [...lines.values()], combos: [...a.combos, ...b.combos.filter(v => !a.combos.some(w => w.id === v.id)).map(v => ({...v, cards: v.cards.map(i => to[i]), over: true}))]};
}

// Depth for the exploded clouds. Seen flat on it changes nothing; it keeps them apart, and on the screen, when the map is spun.
const TURNS = [[1, 0, 0, 0, 1], [0, 1, 0, 0, 1], [.7, 0, 0, 1, .7], [.7, 0, 0, 1, -.7], [0, .7, 1, 0, .7], [0, .7, 1, 0, -.7]]; // side, top and the diagonals between
function depths(packs) {
  const r = p => Math.max(p.ra, p.rb), rest = packs.filter(p => p.id !== 'lead'); for (const p of packs) p.xyz[2] = 0;
  const cost = (p, z) => packs.reduce((s, q) => { if (q === p) return s; const x = p.xyz[0] - q.xyz[0], y = p.xyz[1] - q.xyz[1], d = z - q.xyz[2];
    return s + TURNS.reduce((t, [a, b, c, e, f]) => t + Math.max(0, r(p) + r(q) - Math.hypot(f === 1 ? a ? d : x : c ? x : a * x + f * d, f === 1 ? a ? y : d : c ? b * y + f * d : y)), 0); }, .02 * Math.abs(z));
  for (let round = 0; round < 6; round++) for (const p of rest) { const top = Math.sqrt(Math.max(0, (1.1 - r(p)) ** 2 - Math.max(p.xyz[0] ** 2, p.xyz[1] ** 2))); p.xyz[2] = [0, .25, -.25, .5, -.5, .75, -.75, 1, -1].map(k => k * top).reduce((m, z) => cost(p, z) < cost(p, m) - 1e-9 ? z : m, p.xyz[2]); }
}

// One true sphere for both decks: evenly spaced places, and each package holds a patch as big as its number of cards.
// Inside a patch, shared cards take the middle and the two decks take opposite sides, so each color forms its own area.
function globe(cards, packs) {
  const n = cards.length, dot = (u, v) => u[0] * v[0] + u[1] * v[1] + u[2] * v[2], unit = v => { const m = Math.hypot(...v) || 1; return v.map(x => x / m); };
  const ring = (n, i) => { const y = 1 - 2 * (i + .5) / n, w = Math.sqrt(1 - y * y), t = i * 2.39996; return [w * Math.cos(t), y, w * Math.sin(t)]; }, spots = Array.from({length: n}, (_, i) => ring(n, i));
  const hub = packs.map((_, i) => ring(packs.length, i)), of = Array(n).fill(-1), left = packs.map(p => p.m.length);
  for (const [i, k] of spots.flatMap((s, i) => hub.map((h, k) => [i, k, dot(s, h)])).sort((x, y) => y[2] - x[2])) if (of[i] < 0 && left[k]) { of[i] = k; left[k]--; }
  for (let round = 0; round < 12; round++) { let moved = 0; // trade places until every patch is in one piece
    for (let i = 0; i < n; i++) for (let j = 0; j < i; j++) if (of[i] !== of[j] && dot(spots[i], hub[of[j]]) + dot(spots[j], hub[of[i]]) > dot(spots[i], hub[of[i]]) + dot(spots[j], hub[of[j]]) + 1e-9) { [of[i], of[j]] = [of[j], of[i]]; moved++; }
    hub.forEach((_, k) => { hub[k] = unit(spots.reduce((s, v, i) => of[i] === k ? s.map((x, q) => x + v[q]) : s, [0, 0, 0])); }); if (!moved) break; }
  packs.forEach((p, k) => { const h = hub[k], e = unit(Math.abs(h[1]) < .9 ? [h[2], 0, -h[0]] : [1, 0, 0]), side = unit(e.map((v, q) => v - dot(e, h) * h[q])), who = w => p.m.filter(i => cards[i].in === w);
    const near = spots.filter((_, i) => of[i] === k).sort((x, y) => dot(y, h) - dot(x, h)), both = who('ab'), rest = near.slice(both.length).sort((x, y) => dot(x, side) - dot(y, side)); p.home = h;
    both.forEach((i, q) => cards[i].home = near[q]); [...who('a'), ...who('b')].forEach((i, q) => cards[i].home = rest[q]); });
}

const plain = s => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[\u2018\u2019]/g, "'").replace(/\s+/g, ' ').trim();
function numbers(db) { // card number by full name and by front face
  if (!db.byName) { db.byName = new Map(); db.cards.forEach((c, i) => { const k = plain(c[0]), f = plain(c[0].split(' // ')[0]); if (!db.byName.has(k)) db.byName.set(k, i); if (!db.byName.has(f)) db.byName.set(f, i); }); for (const [k, i] of Object.entries(db.alias || {})) if (!db.byName.has(plain(k))) db.byName.set(plain(k), i); }
  return db.byName; }

// Reads the text exports of Moxfield, Archidekt, MTGO, Arena and plain "1 Card Name" lists.
function readDeckText(text, db) {
  numbers(db);
  const main = new Map(), cmd = [], missing = [], side = new Map(), sixty = !!db.format; let part = 'main', total = 0;
  const put = (name, q, isCmd) => { const id = db.byName.get(plain(name)) ?? db.byName.get(plain(name.split(/\s*\/\/?\s*/)[0])), key = id ?? name;
    if (id === undefined) missing.push(name);
    if (sixty) { const to = isCmd ? side : main; to.set(key, (to.get(key) || 0) + q); if (!isCmd) total += q; return; }
    if (isCmd && id !== undefined) { if (!cmd.includes(id)) cmd.push(id); } else main.set(key, (main.get(key) || 0) + q); };
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.trim(); if (!line && sixty && total >= 60 && part === 'main') part = 'side'; // many exports only leave a blank line before the sideboard
    if (!line || /^(\/\/|#)/.test(line)) continue;
    const head = line.replace(/[:(].*$/, '').replace(/[^a-z ]/gi, '').trim().toLowerCase();
    if (!/^\d/.test(line) && /^(commanders?|command zone)$/.test(head)) { part = 'cmd'; continue; }
    if (!/^\d/.test(line) && /^(sideboard|maybeboard|considering|tokens?|attractions?|stickers?|companion)$/.test(head)) { part = head === 'sideboard' ? 'side' : 'skip'; continue; }
    if (!/^\d/.test(line) && /^(deck|main|mainboard|about|name.*|creatures?|instants?|sorcer(y|ies)|artifacts?|enchantments?|lands?|planeswalkers?|battles?)$/.test(head) && db.byName.get(plain(line)) === undefined) { part = head === 'about' || head.startsWith('name') ? part : 'main'; continue; }
    if (part === 'skip') continue;
    const m = line.match(/^(SB:\s*)?(?:(\d+)\s*x?\s+)?(.+)$/i), q = +(m[2] || 1); let name = m[3];
    if (/[\[{](maybeboard|sideboard)/i.test(name)) continue;
    const isCmd = part === 'cmd' || !!m[1] || part === 'side' || /\*CMDR\*|[\[{]commander/i.test(name);
    name = name.replace(/\s*\*[^*]*\*/g, '').replace(/\s*[\[{^].*$/, '').replace(/\s+\([A-Z0-9_]{2,8}\)(\s+\S+)?\s*$/i, '').replace(/\s+#.*$/, '').trim();
    if (name) put(name, q, isCmd);
  }
  if (sixty) return {main, side, missing, total};
  // MTGO exports keep commanders in the sideboard; anything there that cannot lead a deck is ignored
  const lead = i => (db.cards[i][5] || {}).c !== undefined, named = cmd.filter(lead).slice(0, 2);
  // Otherwise guess: the pair or single legend in the list that people actually play as commanders
  const ids = new Set([...main.keys()].filter(k => typeof k === 'number')); let guess = [];
  if (!named.length) { const legends = [...ids].filter(lead), front = i => db.cards[i][0].split(' // ')[0], have = new Set(legends.map(front));
    const known = Object.values(db.lists).filter(l => l[0].length && l[0].every(c => have.has(c))).sort((a, b) => b[0].length - a[0].length || b[1] - a[1])[0];
    if (known) guess = legends.filter(i => known[0].includes(front(i))); }
  return {main, commanders: named, guess, missing, legends: [...ids].filter(lead)};
}
// Which known deck a list is nearest to: [slug, share of that deck's usual cards it holds], best first
const closest = (main, db) => Object.entries(db.lists).filter(([k]) => k !== '_all').map(([k, l]) => [k, l[4].reduce((s, [i, n]) => s + Math.min(n, main.get(i) || 0), 0) / l[4].reduce((s, x) => s + x[1], 0)]).sort((a, b) => b[1] - a[1]);
const slugOf = names => names.map(n => n.split(' // ')[0]).sort().join(' ').toLowerCase().replace(/'/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
if (typeof module !== 'undefined') module.exports = {ORDER, plain, numbers, imageOf, closest, SIDEBOARD, settlePackages, gets, mvOf, interactions, readLists, shapeDeck, overlayDeck, readDeckText, slugOf, cardOf};
