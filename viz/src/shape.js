// Turns any decklist into the data the page draws. Used at build time for the meta decks and in the
// browser for imported ones, so both get the same kind of map. Same method as viz/build_layout.py:
//   distance = 75% how rarely two cards share a list (1 - phi, shrunk when few lists decide it) + 25% different package
//   then SMACOF to 3D, a minimum gap, and the widest axis across the screen.
const ORDER = ['land', 'oracle', 'tutor', 'cardeng', 'manaeng', 'fast', 'toolbox', 'combo', 'answer'];
const readLists = buf => { const a = new Uint16Array(buf), out = []; for (let i = 0; i < a.length; i += a[i] + 1) out.push(a.subarray(i + 1, i + 1 + a[i])); return out; };
const imageOf = id => { const k = id.replace('+', ''), u = f => `https://cards.scryfall.io/normal/${f}/${k[0]}/${k[1]}/${k}.jpg`; return id.endsWith('+') ? [u('front'), u('back')] : [u('front')]; };
const cardOf = r => { const e = r[5] || {}; return {name: r[0], cost: r[1], type: r[2], mana: e.m, tapped: e.t, dork: e.d, rock: e.r, colors: e.c}; };

// main: [[card number or an unknown name, copies]]. cmd: card numbers of the commanders.
// Yields now and then so a phone stays responsive; run it with `await`.
async function shapeDeck(db, combos, lists, main, cmd, pause = () => null) {
  const n = main.length, at = new Map(main.map(([id], i) => [id, i])), zone = new Set(cmd);
  const cards = main.map(([id]) => typeof id === 'number' ? {...cardOf(db.cards[id]), packages: db.cards[id][3] ? db.cards[id][3].split(' ') : [], img: imageOf(db.cards[id][4])}
    : {name: id, cost: '', type: 'Not in the card data', packages: [], img: []});
  // combos this deck completes, commanders included
  const found = [];
  for (const [id, ids, res] of combos.combos) {
    let ok = true, mine = 0; const all = ids.map(i => i < 0 ? -i - 1 : i);
    for (let k = 0; k < ids.length && ok; k++) { if (at.has(all[k]) && ids[k] >= 0) mine++; else ok = zone.has(all[k]); }
    if (ok && mine) found.push({id, cards: all.filter(i => at.has(i)).map(i => at.get(i)), zone: all.filter(i => !at.has(i)).map(i => db.cards[i][0]), result: res.map(r => combos.results[r])});
  }
  for (const v of found) for (const i of v.cards) if (!cards[i].packages.includes('combo') && !cards[i].packages.includes('oracle')) cards[i].packages.push('combo');
  for (const c of cards) { const spell = !c.type.split(' // ')[0].includes('Land'), l = ORDER.filter(p => c.packages.includes(p));
    c.packages = l.length ? spell && l[0] === 'land' && l.length > 1 ? [...l.slice(1), 'land'] : l : ['toolbox']; }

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
  return {cards, combos: found, stress: +Math.sqrt(best.stress).toFixed(3), commanders: cmd.map(i => cardOf(db.cards[i]))};
}

// How far apart a deck's cards are on one yardstick that is the same for every deck: a sample of all commanders' lists.
// Typical (root mean square) distance between two of its cards, by the same formula as shapeDeck. Low means the field plays these cards as a set.
function spread(db, field, cards) {
  const ids = numbers(db), c = cards.filter(x => x.copy === undefined), n = c.length, N = field.length, at = new Map(c.map((x, i) => [ids.get(plain(x.name.split(' // ')[0])), i])); at.delete(undefined);
  const cnt = new Float64Array(n), both = Array.from({length: n}, () => new Float64Array(n));
  for (const l of field) { const h = []; for (const id of l) { const i = at.get(id); if (i !== undefined) h.push(i); } for (const i of h) { cnt[i]++; for (const j of h) both[i][j]++; } }
  const vec = c.map(x => { const v = ORDER.map(p => { const k = x.packages.indexOf(p); return k < 0 ? 0 : k ? .6 : 1; }), s = Math.hypot(...v); return v.map(y => y / s); });
  let sum = 0; for (let i = 0; i < n; i++) for (let j = 0; j < i; j++) { const p = cnt[i] / N, q = cnt[j] / N, d = Math.sqrt(p * (1 - p) * q * (1 - q)), few = Math.min(cnt[i], N - cnt[i], cnt[j], N - cnt[j]);
    const phi = d > 0 ? (both[i][j] / N - p * q) / d * few / (few + 25) : 0; sum += (.75 * (1 - phi) + .25 * (1 - vec[i].reduce((t, y, k) => t + y * vec[j][k], 0))) ** 2; }
  return Math.sqrt(sum / (n * (n - 1) / 2));
}

// Two whole clouds in one space. a stays exactly where it was. b keeps its own shape, is centered on a, turned so the cards
// and packages they share line up, and sized by spread() so the bigger cloud really is the looser deck. A shared card is in both.
function overlayDeck(db, field, a, b) {
  const key = c => plain(c.name.split(' // ')[0]), first = a.cards.length, size = [spread(db, field, a.cards), spread(db, field, b.cards)];
  const one = d => d.cards.filter(c => c.copy === undefined), mean = l => [0, 1, 2].map(k => l.reduce((s, c) => s + c.xyz[k], 0) / l.length);
  const A = one(a), B = one(b), ca = mean(A), cb = mean(B), less = (p, c) => p.map((v, k) => v - c[k]);
  const wide = l => { let s = 0; for (const x of l) for (const y of l) s += (x.xyz[0] - y.xyz[0]) ** 2 + (x.xyz[1] - y.xyz[1]) ** 2 + (x.xyz[2] - y.xyz[2]) ** 2; return Math.sqrt(s / (l.length * (l.length - 1))); };
  const scale = wide(A) / wide(B) * size[1] / size[0];
  // best rotation or mirror image: the orthogonal part of the shared cards' cross product, by Newton steps
  const where = new Map(a.cards.map((c, i) => [key(c), i])), pairs = B.filter(c => where.has(key(c))).map(c => [less(a.cards[where.get(key(c))].xyz, ca), less(c.xyz, cb), 1]);
  for (const p of ORDER) { const x = A.filter(c => c.packages[0] === p), y = B.filter(c => c.packages[0] === p); if (x.length && y.length) pairs.push([less(mean(x), ca), less(mean(y), cb), Math.min(x.length, y.length)]); }
  let M = [0, 1, 2].map(r => [0, 1, 2].map(c => pairs.reduce((s, [x, y, w]) => s + w * x[r] * y[c], 0) + (r === c ? 1e-6 : 0)));
  const cof = m => [0, 1, 2].map(r => [0, 1, 2].map(c => m[(r + 1) % 3][(c + 1) % 3] * m[(r + 2) % 3][(c + 2) % 3] - m[(r + 1) % 3][(c + 2) % 3] * m[(r + 2) % 3][(c + 1) % 3]));
  for (let it = 0; it < 60; it++) { const C = cof(M), det = M[0].reduce((s, v, k) => s + v * C[0][k], 0) || 1e-12, g = Math.cbrt(1 / Math.abs(det)); M = M.map((r, i) => r.map((v, j) => (g * v + C[i][j] / det / g) / 2)); }
  const put = p => { const v = less(p, cb); return M.map((r, k) => +(ca[k] + scale * r.reduce((s, x, i) => s + x * v[i], 0)).toFixed(4)); };
  const cards = [...a.cards.map(c => ({...c, in: 'a'})), ...b.cards.map(c => ({...c, in: 'b', xyz: put(c.xyz), near: c.near.map(j => j + first), pairs: c.pairs.map(q => ({...q, card: q.card + first})), ...(c.copy !== undefined && {copy: c.copy + first})}))];
  b.cards.forEach((c, i) => { const j = where.get(key(c)); if (j !== undefined) { cards[j].twin = first + i; cards[first + i].twin = j; } });
  return {cards, size, combos: [...a.combos, ...b.combos.map(v => ({...v, cards: v.cards.map(i => i + first)}))]};
}

const plain = s => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[\u2018\u2019]/g, "'").replace(/\s+/g, ' ').trim();
function numbers(db) { // card number by full name and by front face
  if (!db.byName) { db.byName = new Map(); db.cards.forEach((c, i) => { const k = plain(c[0]), f = plain(c[0].split(' // ')[0]); if (!db.byName.has(k)) db.byName.set(k, i); if (!db.byName.has(f)) db.byName.set(f, i); }); }
  return db.byName; }

// Reads the text exports of Moxfield, Archidekt, MTGO, Arena and plain "1 Card Name" lists.
function readDeckText(text, db) {
  numbers(db);
  const main = new Map(), cmd = [], missing = []; let part = 'main';
  const put = (name, q, isCmd) => { const id = db.byName.get(plain(name)) ?? db.byName.get(plain(name.split(/\s*\/\/?\s*/)[0])), key = id ?? name;
    if (id === undefined) missing.push(name);
    if (isCmd && id !== undefined) { if (!cmd.includes(id)) cmd.push(id); } else main.set(key, (main.get(key) || 0) + q); };
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.trim(); if (!line || /^(\/\/|#)/.test(line)) continue;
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
  // MTGO exports keep commanders in the sideboard; anything there that cannot lead a deck is ignored
  const lead = i => (db.cards[i][5] || {}).c !== undefined, named = cmd.filter(lead).slice(0, 2);
  // Otherwise guess: the pair or single legend in the list that people actually play as commanders
  const ids = new Set([...main.keys()].filter(k => typeof k === 'number')); let guess = [];
  if (!named.length) { const legends = [...ids].filter(lead), front = i => db.cards[i][0].split(' // ')[0], have = new Set(legends.map(front));
    const known = Object.values(db.lists).filter(l => l[0].length && l[0].every(c => have.has(c))).sort((a, b) => b[0].length - a[0].length || b[1] - a[1])[0];
    if (known) guess = legends.filter(i => known[0].includes(front(i))); }
  return {main, commanders: named, guess, missing, legends: [...ids].filter(lead)};
}
const slugOf = names => names.map(n => n.split(' // ')[0]).sort().join(' ').toLowerCase().replace(/'/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
if (typeof module !== 'undefined') module.exports = {readLists, shapeDeck, overlayDeck, readDeckText, slugOf, cardOf};
