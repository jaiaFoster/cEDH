// Ability scores. Shape: six sums over a list, each ranked from 1 to 20 among every stored list of its format. Size: how lists like it
// finish. The two are joined so that the area of the chart is the size. Same sums as viz/abilities.py. S is a format's scores.json.gz.
const ABILITY = [['Speed', 'A fast start', 'Mana rocks, rituals and one-mana dorks. The cheaper, the more it counts.', 'Fast mana, and cheap cards at half that.'],
  ['Mana', 'Making more mana', 'Rocks, dorks and engines, by how much they make over a game. Rituals and other one-time mana count half. Normal lands count nothing.'],
  ['Resilience', 'Answers and protection', 'Counterspells, removal and cards that protect your turn. Free ones count double, slow ones half.', 'Removal, counterspells and hate cards. Free ones count more, slow ones half.'],
  ['Consistency', 'Finding what you need', 'Tutors. Ones that get any card count most. Narrow or slow ones count less.', 'Tutors, and at half that, cards that dig, such as Ponder.'],
  ['Card flow', 'Keeping the hand full', 'Cards that draw cards.'],
  ['Finishers', 'Ways to win', 'Cards in this deck that belong to a combo it holds whole.', 'Threats and combo pieces.']];
const NONE6 = [0, 0, 0, 0, 0, 0], MOST = .15; // cards of one build all get credit for the same strength, so together they add or take at most this many points per game
// main: Map of card name to copies. heads: commanders. pieces: the names in whole combos
const sumsOf = (main, heads, pieces, S) => NONE6.map((_, k) => { let s = S.pieces && k === 5 ? new Set(pieces).size : 0; for (const [n, q] of main) s += q * (S.cards[n] || NONE6)[k]; for (const n of heads) s += S.zone * (S.cards[n] || NONE6)[k]; return s; });
// Halfway through a run of lists with the same sum, so that ties land in the middle
const placeOf = (S, k, x) => { x = Math.round(x * 100) / 100; const c = S.cuts[k]; return 1 + (c.filter(v => v < x).length + c.filter(v => v <= x).length) / 2; };
const piecesOf = (cards, combos) => combos.flatMap(v => [...v.cards.map(i => cards[i].name), ...v.zone || []]).map(n => n.split(' // ')[0]);
// Size from 1 to 20, 10 for an average list. key: the deck it is judged with. Cards that hardly any list plays take from it in proportion
function sizeOf(main, key, S) { const d = S.decks[key]; S.at ||= new Map(S.names.map((n, i) => [n, i])); S.seen ||= new Set(S.known); let by = 0, all = 0, odd = [];
  for (const [n, q] of main) { if (d) by += (d.cards[S.at.get(n)] || 0) / 1000; all += q; if (!S.seen.has(n)) odd.push([n, q]); }
  const deck = d ? d.result : S.rare, cards = d ? MOST * Math.tanh((by - d.mid) * S.believe / MOST) : 0, off = all ? odd.reduce((s, x) => s + x[1], 0) / all : 0;
  return {deck, cards, odd: odd.map(x => x[0]), known: !!d, size: Math.max(1, Math.min(20, (10 + 1.6 * (deck + cards - S.mean) / S.spread) * (1 - off)))}; }
const around = v => v.reduce((s, x, i) => s + x * v[(i + 1) % v.length], 0);
// Stretch or shrink a shape until its area is that of an even one of the given size. No score leaves 1 to 20
function reshape(places, size) { const p = places.map(x => 4 + .8 * x), at = f => p.map(x => Math.max(1, Math.min(20, x * f))); let lo = 0, hi = 20; for (let i = 0; i < 40; i++) { const f = (lo + hi) / 2; around(at(f)) < 6 * size * size ? lo = f : hi = f; } return at(hi); }
const scoresOf = (main, heads, pieces, key, S) => { const sums = sumsOf(main, heads, pieces, S), places = sums.map((x, k) => placeOf(S, k, x)), size = sizeOf(main, key, S); return {sums, places, size, at: reshape(places, size.size)}; };
// The chart. shapes: [{at: six scores, line, fill, dash, css}], first at the bottom
function chartOf(shapes, label) { const all = ABILITY.map((_, k) => k), P = (k, r) => { const a = -Math.PI / 2 + k * Math.PI / 3; return [(Math.cos(a) * r).toFixed(1), (Math.sin(a) * r).toFixed(1)]; }, ring = f => all.map(k => P(k, f(k)).join()).join(' ');
  return `<svg class="penta" viewBox="-180 -128 360 262" role="img" aria-label="${label}">${[5, 10, 15, 20].map(v => `<polygon points="${ring(() => v * 4.3)}" fill="none" stroke="#dfe7e4" stroke-opacity="${v === 10 ? .4 : .16}"/>`).join('')}${all.map(k => { const [x, y] = P(k, 86); return `<path d="M0 0L${x} ${y}" stroke="#dfe7e4" stroke-opacity=".16"/>`; }).join('')}
${shapes.map(s => `<polygon points="${ring(k => s.at[k] * 4.3)}" fill="${s.fill ? s.line : 'none'}" fill-opacity=".22" stroke="${s.line}" stroke-width="${s.dash ? 1.5 : 2.5}" stroke-linejoin="round"${s.dash ? ' stroke-dasharray="4 4"' : ''}/>`).join('')}
${ABILITY.map(([n], k) => { const [x, y] = P(k, 98), at = [-20, -4, 4, 14, 4, -4][k], side = ['middle', 'start', 'start', 'middle', 'end', 'end'][k], v = shapes.filter(s => s.fill).map(s => `<tspan class="${s.css || ''}">${Math.round(s.at[k])}</tspan>`).join(' '); return `<text x="${x}" y="${+y + at}" text-anchor="${side}">${n}</text><text class="v" x="${x}" y="${+y + at + 16}" text-anchor="${side}">${v}</text>`; }).join('')}</svg>`; }
if (typeof module !== 'undefined') module.exports = {ABILITY, sumsOf, placeOf, piecesOf, sizeOf, reshape, around, scoresOf, chartOf};
