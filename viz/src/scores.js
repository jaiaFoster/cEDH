// Ability scores: five sums over a list, each ranked from 1 to 20 among every stored tournament list. Same sums as viz/abilities.py.
const ABILITY = [['Speed', 'Mana on turns one and two', 'Mana rocks, rituals and one-mana dorks. The cheaper, the more it counts.'],
  ['Resilience', 'Answers and protection', 'Counterspells, removal and cards that protect your turn. Free ones count double, slow ones half.'],
  ['Consistency', 'Finding what you need', 'Tutors. Ones that get any card count most. Narrow or slow ones count less.'],
  ['Card flow', 'Keeping the hand full', 'Cards that draw cards.'],
  ['Combos', 'Ways to finish', 'Cards in this deck that belong to a combo it holds whole.']];
// main and heads: card names. pieces: the names in whole combos.
const sumsOf = (main, heads, pieces, S) => [0, 1, 2, 3].map(k => [...main].reduce((s, n) => s + (S.cards[n] || [0, 0, 0, 0])[k], 0) + S.zone * heads.reduce((s, n) => s + (S.cards[n] || [0, 0, 0, 0])[k], 0)).concat(new Set(pieces).size);
// Halfway through a run of lists with the same sum, so that ties land in the middle
const scoreOf = (S, k, x) => { x = Math.round(x * 100) / 100; const c = S.cuts[k]; return 1 + Math.round((c.filter(v => v < x).length + c.filter(v => v <= x).length) / 2); };
const piecesOf = (cards, combos) => combos.flatMap(v => [...v.cards.map(i => cards[i].name), ...v.zone || []]).map(n => n.split(' // ')[0]);
// The five-point chart. shapes: [{at: five scores, line, fill, dash, css}], first at the bottom
function pentagon(shapes, label) { const P = (k, r) => { const a = -Math.PI / 2 + k * Math.PI * 2 / 5; return [(Math.cos(a) * r).toFixed(1), (Math.sin(a) * r).toFixed(1)]; }, ring = f => [0, 1, 2, 3, 4].map(k => P(k, f(k)).join()).join(' ');
  return `<svg class="penta" viewBox="-180 -134 360 250" role="img" aria-label="${label}">${[5, 10, 15, 20].map(v => `<polygon points="${ring(() => v * 4.3)}" fill="none" stroke="#dfe7e4" stroke-opacity="${v === 10 ? .4 : .16}"/>`).join('')}${[0, 1, 2, 3, 4].map(k => { const [x, y] = P(k, 86); return `<path d="M0 0L${x} ${y}" stroke="#dfe7e4" stroke-opacity=".16"/>`; }).join('')}
${shapes.map(s => `<polygon points="${ring(k => s.at[k] * 4.3)}" fill="${s.fill ? s.line : 'none'}" fill-opacity=".22" stroke="${s.line}" stroke-width="${s.dash ? 1.5 : 2.5}" stroke-linejoin="round"${s.dash ? ' stroke-dasharray="4 4"' : ''}/>`).join('')}
${ABILITY.map(([n], k) => { const [x, y] = P(k, 98), at = [-20, -10, 14, 14, -10][k], side = ['middle', 'start', 'middle', 'middle', 'end'][k], v = shapes.filter(s => s.fill).map(s => `<tspan class="${s.css || ''}">${s.at[k]}</tspan>`).join(' '); return `<text x="${x}" y="${+y + at}" text-anchor="${side}">${n}</text><text class="v" x="${x}" y="${+y + at + 16}" text-anchor="${side}">${v}</text>`; }).join('')}</svg>`; }
if (typeof module !== 'undefined') module.exports = {ABILITY, sumsOf, scoreOf, piecesOf, pentagon};
