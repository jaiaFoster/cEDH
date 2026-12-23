// VIZ-001 rough keep rule. Uses only the cards in hand, never future draws.
//   1. at least one land
//   2. three mana reachable on turn 2 (small exhaustive search over turn 1 and turn 2 plays)
//   3. an engine, tutor or combo piece (nonland)
// Simplifications: Mox Amber is not counted (same as sim/). Sink into Stupor is a land.
// Colors are tracked only as "can make green" or not, since that is all the dorks need.
const PAYOFF = ['cardeng', 'manaeng', 'tutor', 'combo', 'oracle'];
const TWO_MANA_LANDS = ['Ancient Tomb', 'City of Traitors'];
const NOT_GREEN = ['Ancient Tomb', 'City of Traitors', 'Emergence Zone', 'Gemstone Caverns',
  'Marsh Flats', 'Otawara, Soaring City', 'Polluted Delta', 'Scrubland', 'Talon Gates of Madara',
  'Tundra', 'Underground Sea', 'Sink into Stupor // Soporific Springs'];
// Marsh Flats and Polluted Delta do find a green dual (Savannah/Bayou, Tropical/Bayou).
const FETCH_GREEN = ['Marsh Flats', 'Polluted Delta'];
const DORKS = ['Birds of Paradise', 'Noble Hierarch', "Avacyn's Pilgrim", 'Delighted Halfling'];
const GREEN_DORKS = ['Birds of Paradise', 'Noble Hierarch'];

const isLand = c => c.type.includes('Land');
const isPayoff = c => !isLand(c) &&
  (PAYOFF.includes(c.packages[0]) || c.packages.includes('tutor'));
const makesGreen = n => FETCH_GREEN.includes(n) || !NOT_GREEN.includes(n);

// Best total mana on turn 2, with one readable line that gets there.
function bestTurnTwoMana(hand) {
  let best = {mana: 0, line: []};
  const payoffs = hand.filter(isPayoff).length;
  const has = (h, n) => h.some(c => c.name === n);
  const drop = (h, ...ns) => { const r = h.slice(); for (const n of ns) r.splice(r.findIndex(c => c.name === n), 1); return r; };
  const seen = new Set();

  // s: hand, turn, board (untapped-source names), g/o = green-capable / other mana floating
  function step(s) {
    const total = s.g + s.o;
    if (s.turn === 2 && (total > best.mana || (total === best.mana && s.line.length < best.line.length)))
      best = {mana: total, line: s.line};
    const key = JSON.stringify([s.hand.map(c => c.name).sort(), s.turn, s.board.slice().sort(), s.g, s.o, s.played]);
    if (seen.has(key)) return;
    seen.add(key);
    const T = 'Turn ' + s.turn + ': ';
    const go = (d, text) => step({...s, ...d, line: text ? [...s.line, T + text] : s.line});
    const pay = (green, other) => { // green pips, then generic (spend non-green first)
      if (s.g < green) return null;
      const o = Math.min(s.o, other), g = s.g - green - (other - o);
      return g < 0 ? null : {g, o: s.o - o};
    };

    if (!s.played) for (const c of s.hand) if (isLand(c)) {
      const n = c.name;
      if (n === 'Shifting Woodland' && s.board.length === 0) { // assume it enters tapped if first
        go({hand: drop(s.hand, n), board: [...s.board, n], played: true}, n + ' (tapped)');
        continue;
      }
      const board = s.board.filter(x => x !== 'City of Traitors').concat(n);
      const amt = n === "Gaea's Cradle" ? s.board.filter(x => DORKS.includes(x) || x === 'Devoted Druid').length
        : TWO_MANA_LANDS.includes(n) ? 2 : 1;
      const green = makesGreen(n);
      go({hand: drop(s.hand, n), board, played: true, g: s.g + (green ? amt : 0), o: s.o + (green ? 0 : amt)}, n);
    }
    for (const n of DORKS) if (has(s.hand, n)) {
      const m = pay(1, 0);
      if (m) go({...m, hand: drop(s.hand, n), board: [...s.board, n]}, n);
    }
    if (has(s.hand, 'Devoted Druid')) {
      const m = pay(1, 1);
      if (m) go({...m, hand: drop(s.hand, 'Devoted Druid'), board: [...s.board, 'Devoted Druid']}, 'Devoted Druid');
    }
    if (has(s.hand, 'Sol Ring')) {
      const m = pay(0, 1);
      if (m) go({g: m.g, o: m.o + 2, hand: drop(s.hand, 'Sol Ring'), board: [...s.board, 'Sol Ring']}, 'Sol Ring');
    }
    if (has(s.hand, 'Mana Vault')) {
      const m = pay(0, 1);
      if (m && s.turn === 1) go({...m, hand: drop(s.hand, 'Mana Vault'), board: [...s.board, 'Mana Vault']}, 'Mana Vault, hold the mana');
      if (m) go({g: m.g, o: m.o + 3, hand: drop(s.hand, 'Mana Vault')}, 'Mana Vault');
    }
    for (const n of ['Lotus Petal', 'Elvish Spirit Guide']) if (has(s.hand, n))
      go({g: s.g + 1, hand: drop(s.hand, n)}, n);
    if (has(s.hand, 'Mox Diamond')) for (const c of s.hand) if (isLand(c))
      go({g: s.g + 1, hand: drop(s.hand, 'Mox Diamond', c.name), board: [...s.board, 'Mox Diamond']}, 'Mox Diamond, discarding ' + c.name);
    if (has(s.hand, 'Chrome Mox')) for (const c of s.hand) {
      if (isLand(c) || c.type.includes('Artifact') || c.name === 'Chrome Mox') continue;
      if (isPayoff(c) && payoffs === 1) continue; // never exile the only reason to keep
      const green = c.cost.includes('G');
      go({g: s.g + (green ? 1 : 0), o: s.o + (green ? 0 : 1), hand: drop(s.hand, 'Chrome Mox', c.name),
        board: [...s.board, green ? 'Chrome Mox (green)' : 'Chrome Mox']}, 'Chrome Mox, exiling ' + c.name);
    }
    if (s.turn === 1) { // untap: everything on the board makes mana again
      let g = 0, o = 0;
      const creatures = s.board.filter(x => DORKS.includes(x) || x === 'Devoted Druid').length;
      for (const x of s.board) {
        if (x === 'Sol Ring' || TWO_MANA_LANDS.includes(x)) o += 2;
        else if (x === 'Mana Vault') o += 3;
        else if (x === 'Devoted Druid') g += 2;
        else if (x === "Gaea's Cradle") g += creatures;
        else if (x === 'Chrome Mox') o += 1;
        else if (x === 'Chrome Mox (green)' || x === 'Mox Diamond' || GREEN_DORKS.includes(x)) g += 1;
        else if (DORKS.includes(x)) o += 1;
        else if (makesGreen(x)) g += 1;
        else o += 1;
      }
      step({...s, turn: 2, g, o, played: false});
    }
  }
  step({hand, turn: 1, board: [], g: 0, o: 0, played: false, line: []});
  return best;
}

function judgeHand(hand) {
  const lands = hand.filter(isLand), pay = hand.filter(isPayoff);
  const m = bestTurnTwoMana(hand);
  const checks = [
    {ok: lands.length >= 1, text: lands.length ? lands.length + (lands.length === 1 ? ' land' : ' lands') : 'No land'},
    {ok: m.mana >= 3, text: m.mana + ' mana on turn 2' + (m.mana >= 3 ? '' : ', needs 3'), line: m.line},
    {ok: pay.length >= 1, text: pay.length ? 'Has ' + pay.map(c => c.name).join(', ') : 'No engine, tutor or combo piece'},
  ];
  return {keep: checks.every(c => c.ok), checks};
}
// Which n cards to bottom: try every choice. Best is the hand that passes most checks, then has
// closest to 2-3 lands, then a payoff (two at most), then turn-2 mana up to 4, then the cheapest cards.
function suggestBottom(hand, n) {
  const mv = c => (c.cost.split(' // ')[0].match(/{[^}]+}/g) || [])
    .reduce((s, p) => s + (p === '{X}' ? 0 : +p.slice(1, -1) || (p === '{0}' ? 0 : 1)), 0);
  let best = null;
  const tryOut = (out, from) => {
    if (out.length < n) { for (let i = from; i < hand.length; i++) tryOut([...out, i], i + 1); return; }
    const left = hand.filter((_, i) => !out.includes(i)), {checks} = judgeHand(left);
    const lands = left.filter(isLand).length, mana = parseInt(checks[1].text);
    const score = [checks.filter(c => c.ok).length, -Math.max(2 - lands, lands - 3, 0),
      Math.min(2, left.filter(isPayoff).length), Math.min(4, mana), -left.reduce((s, c) => s + mv(c), 0)];
    const d = best ? score.map((v, i) => v - best.score[i]).find(v => v) : 1;
    if (d > 0) best = {out, score};
  };
  tryOut([], 0);
  return best.out;
}
if (typeof module !== 'undefined') module.exports = {judgeHand, suggestBottom, bestTurnTwoMana, isLand, isPayoff};
