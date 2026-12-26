// Ability scores, seven in cEDH and six in 60-card formats. Shape: sums over a list, each ranked from 1 to 20 among every stored list of its format. Size: how lists like it
// finish. The two are joined so that the area of the chart is the size. Same sums as viz/abilities.py. S is a format's scores.json.gz.
const ABILITY = [['Speed', 'How fast it can start', 'Mana rocks, rituals and one-mana dorks, the cheaper the better, and cards that spend everything on one big turn.'],
  ['Lasting mana', 'Mana that stays on the table', 'Rocks, dorks and mana engines, by how much they make over a game. Rituals count for speed, not here. Normal lands count nothing.'],
  ['Protection', 'How hard it is to stop', 'Most for cards that shut opponents off on your turn, such as Grand Abolisher. Then stax that slows the table, then hexproof and the like. A counterspell guards an early win, so it counts a little here and in full under Interaction.'],
  ['Interaction', 'Stopping the other players', 'Counterspells, removal, stax, and pieces such as Opposition Agent that get in the way for as long as they stay. Free and cheap ones count more. Silence counts here too, because it can stop a win. Grand Abolisher only covers your own turn, so it does not.'],
  ['Recovery', 'Coming back after a stop', 'Cards that bring things back from the graveyard, and engines that keep refilling the hand.'],
  ['Finding', 'Getting the right card', 'Tutors. Ones that get any card count most. Narrow or slow ones count less.'],
  ['Cards', 'Seeing more cards', 'Cards that draw cards.']];
// 60-card decks have other jobs to do, so theirs differ
const ABILITY60 = [['Speed', 'A fast start', 'Fast mana, and cheap cards at half that.'],
  ['Mana', 'Making more mana', 'Rocks, dorks and engines, by how much they make over a game. Rituals and other one-time mana count half. Normal lands count nothing.'],
  ['Answers', 'Stopping the other deck', 'Removal, counterspells and hate cards. Free ones count more, slow ones half.'],
  ['Finding', 'Getting the right card', 'Tutors, and at half that, cards that dig, such as Ponder.'],
  ['Cards', 'Seeing more cards', 'Cards that draw cards.'],
  ['Threats', 'Ways to win', 'Threats and combo pieces.']];
const skillsOf = S => S.arch ? ABILITY : ABILITY60;
const ARCH = [['Turbo', 'Wins first', 'Fast mana, cheap one-shot tutors, and cards that spend everything on one big turn.'],
  ['Midrange', 'Hard to stop in the middle turns', 'Gives up some speed and some of the long game for staying power: cards that shut opponents off, stax, cards that come back, and tutors that work again and again.'],
  ['Slop', 'Outlasts the table', 'Counterspells, engines that draw or tax while the others play, such as Rhystic Study, and copies of them. Removal does not count: every kind of deck plays some.']];
const MOST = .15; // cards of one build all get credit for the same strength, so together they add or take at most this many points per game
// main: Map of card name to copies. heads: commanders. lead: what the most played commanders give, set by hand; the others go by the rules for cards
const sumsOf = (main, heads, S) => S.cuts.map((_, k) => { let s = 0; for (const [n, q] of main) s += q * (S.cards[n] || [])[k] || 0; for (const n of heads) s += S.zone * ((S.lead || {})[n] || S.cards[n] || [])[k] || 0; return s; });
// Turbo, midrange, slop: shares that add up to 1. An average list sits in the middle
function archOf(main, heads, S) { const A = S.arch, none = [0, 0, 0], pull = none.map((_, k) => { let s = 0; for (const [n, q] of main) s += q * (A.cards[n] || none)[k]; for (const n of heads) s += S.zone * (A.lead[n] || A.cards[n] || none)[k]; return s; }), e = pull.map((x, k) => Math.exp(A.sharp * (x - A.mean[k]) / A.sd[k])), all = e.reduce((a, b) => a + b); return {pull, at: e.map(x => x / all)}; }
// Halfway through a run of lists with the same sum, so that ties land in the middle
const placeOf = (S, k, x) => { x = Math.round(x * 100) / 100; const c = S.cuts[k]; return 1 + (c.filter(v => v < x).length + c.filter(v => v <= x).length) / 2; };
// Size from 1 to 20, 10 for an average list. key: the deck it is judged with. Cards that hardly any list plays take from it in proportion
function sizeOf(main, key, S) { const d = S.decks[key]; S.at ||= new Map(S.names.map((n, i) => [n, i])); S.seen ||= new Set(S.known); let by = 0, all = 0, odd = [];
  for (const [n, q] of main) { if (d) by += (d.cards[S.at.get(n)] || 0) / 1000; all += q; if (!S.seen.has(n)) odd.push([n, q]); }
  const deck = d ? d.result : S.rare, cards = d ? MOST * Math.tanh((by - d.mid) * S.believe / MOST) : 0, off = all ? odd.reduce((s, x) => s + x[1], 0) / all : 0;
  return {deck, cards, odd: odd.map(x => x[0]), known: !!d, size: Math.max(1, Math.min(20, (10 + 1.6 * (deck + cards - S.mean) / S.spread) * (1 - off)))}; }
const around = v => v.reduce((s, x, i) => s + x * v[(i + 1) % v.length], 0);
// Stretch or shrink a shape until its area is that of an even one of the given size. No score leaves 1 to 20
function reshape(places, size) { const p = places.map(x => 4 + .8 * x), at = f => p.map(x => Math.max(1, Math.min(20, x * f))); let lo = 0, hi = 20; for (let i = 0; i < 40; i++) { const f = (lo + hi) / 2; around(at(f)) < p.length * size * size ? lo = f : hi = f; } return at(hi); }
const scoresOf = (main, heads, key, S) => { const sums = sumsOf(main, heads, S), places = sums.map((x, k) => placeOf(S, k, x)), size = sizeOf(main, key, S); return {sums, places, size, at: reshape(places, size.size)}; };
// The chart. shapes: [{at: the scores, line, fill, dash, css}], first at the bottom
function chartOf(shapes, label, names) { const all = names.map((_, k) => k), P = (k, r) => { const a = -Math.PI / 2 + k * 2 * Math.PI / names.length; return [(Math.cos(a) * r).toFixed(1), (Math.sin(a) * r).toFixed(1)]; }, ring = f => all.map(k => P(k, f(k)).join()).join(' ');
  return `<svg class="penta" viewBox="-180 -128 360 262" role="img" aria-label="${label}">${[5, 10, 15, 20].map(v => `<polygon points="${ring(() => v * 4.3)}" fill="none" stroke="#dfe7e4" stroke-opacity="${v === 10 ? .4 : .16}"/>`).join('')}${all.map(k => { const [x, y] = P(k, 86); return `<path d="M0 0L${x} ${y}" stroke="#dfe7e4" stroke-opacity=".16"/>`; }).join('')}
${shapes.map(s => `<polygon points="${ring(k => s.at[k] * 4.3)}" fill="${s.fill ? s.line : 'none'}" fill-opacity=".22" stroke="${s.line}" stroke-width="${s.dash ? 1.5 : 2.5}" stroke-linejoin="round"${s.dash ? ' stroke-dasharray="4 4"' : ''}/>`).join('')}
${names.map(([n], k) => { const [x, y] = P(k, 98), up = y / 98, at = up < -.95 ? -20 : up > .95 ? 14 : up * 9, side = Math.abs(x) < 9 ? 'middle' : x > 0 ? 'start' : 'end', v = shapes.filter(s => s.fill).map(s => `<tspan class="${s.css || ''}">${Math.round(s.at[k])}</tspan>`).join(' '); return `<text x="${x}" y="${+y + at}" text-anchor="${side}">${n}</text><text class="v" x="${x}" y="${+y + at + 16}" text-anchor="${side}">${v}</text>`; }).join('')}</svg>`; }
// The triangle. dots: [{at: shares, name, line, big, hollow}], the most important first, because it gets its name placed first
const cornerXY = at => [150 * (at[2] - at[1]), 172 - 260 * at[0]];
function triangleOf(dots, label) { const used = [], hits = b => b[0] < -178 || b[2] > 178 || used.some(u => b[0] < u[2] && b[2] > u[0] && b[1] < u[3] && b[3] > u[1]); for (const d of dots) { const [x, y] = cornerXY(d.at), r = d.big ? 8 : 4; used.push([x - r, y - r, x + r, y + r]); }
  const drawn = dots.map(d => { const [x, y] = cornerXY(d.at), size = d.big ? 15 : 12, w = d.name.length * size * .5 + 2, g = d.big ? 12 : 7, spot = [[g, 4], [-g - w, 4], [-w / 2, -g], [-w / 2, g + 9], [g, 13], [-g - w, 13], [g, -6], [-g - w, -6]].find(([a, b]) => !hits([x + a, y + b - size * .75, x + a + w, y + b + 3])); if (spot) used.push([x + spot[0], y + spot[1] - size * .75, x + spot[0] + w, y + spot[1] + 3]);
    return `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${d.big ? 7 : 3.5}" fill="${d.hollow ? 'none' : d.line}" stroke="${d.hollow ? d.line : '#17282b'}" stroke-width="${d.hollow ? 2 : 1.5}"/>${spot && d.name ? `<text class="${d.big ? 'big' : 'low'}" x="${(x + spot[0]).toFixed(1)}" y="${(y + spot[1]).toFixed(1)}">${d.name}</text>` : ''}`; });
  return `<svg class="penta tri" viewBox="-180 -112 360 312" role="img" aria-label="${label}"><path d="M0 -88L-150 172L150 172Z" fill="#dfe7e4" fill-opacity=".04" stroke="#dfe7e4" stroke-opacity=".4"/><text x="0" y="-96" text-anchor="middle">Turbo</text><text x="-150" y="192" text-anchor="start">Midrange</text><text x="150" y="192" text-anchor="end">Slop</text>${drawn.reverse().join('')}</svg>`; }
if (typeof module !== 'undefined') module.exports = {ABILITY, ABILITY60, ARCH, skillsOf, sumsOf, archOf, placeOf, sizeOf, reshape, around, scoresOf, chartOf, triangleOf};
