// Finds the best gameplan in an opening hand: which engine or win lands, on which turn, and how.
// It plays out turns 1 to 3 with colored mana, using only the cards in hand and what tutors fetch.
// Strengths, expected turns, grades and keep cutoffs are the deck owner's own, copied from
// results/solo_baseline/{engine_strength_prior,relative_speed_model,strength_speed_matrix,contextual_london_results}.json.
const W_ = 1, U_ = 2, B_ = 4, G_ = 8, R_ = 16, ANY = 31, LEGEND = 32; // LEGEND: any color, legendary spells only (Delighted Halfling)
const GRADES = ['S+', 'S', 'A+', 'A', 'B+', 'B', 'B-', 'C+', 'C', 'D', 'F'];
// band -> grade when two turns early, one early, on time, one late, two late
const MATRIX = {S: ['S+', 'S', 'A', 'B', 'B-'], A: ['S', 'A+', 'A', 'C+', 'C'], B: ['A+', 'A', 'B', 'C', 'D'], C: ['A', 'B+', 'B-', 'D', 'F']};
const CUTOFF = {7: 'C', 6: 'D', 5: 'D'}; // four cards or fewer: keep
// name: [cost, band, expected turn]. "guess" rows are not in the owner's table and are a first placement to review.
const ENGINES = {
  'Smothering Tithe': ['3W', 'S', 3], 'Birthing Pod': ['3', 'S', 3], // Pod's green can be 2 life
  'Rhystic Study': ['2U', 'A', 2], 'Mystic Remora': ['U', 'A', 1], 'Faerie Mastermind': ['1U', 'A', 2],
  'Esper Sentinel': ['W', 'A', 1], 'Survival of the Fittest': ['1G', 'B', 2],
  'Archivist of Oghma': ['1W', 'A', 2], 'Sylvan Library': ['1G', 'B', 2], 'Heartwood Storyteller': ['1GG', 'B', 2], 'Runic Armasaur': ['1GG', 'C', 2],
  'Gleaming Splendor': ['1W', 'B', 2, 'guess'], 'The Queen of Dale': ['1W', 'B', 2, 'guess'],
  'Lotho, Corrupt Shirriff': ['WB', 'B', 2, 'guess'], 'The Cabbage Merchant': ['2G', 'B', 3, 'guess'],
};
const OCULUS = ['', 'A', 2]; // the owner's packet grades a turn-2 Oculus A; no table entry
const WIN = ['', 'S', 3];
// Extra goals for decks without the owner's ranking. Used only to choose which line to show, never as a grade.
const MORE = {'Necropotence': ['BBB', 'A', 2, 'guess'], 'Ad Nauseam': ['3BB', 'S', 3, 'guess'], 'The One Ring': ['4', 'A', 3, 'guess'],
  // payoffs worth keeping a hand for, with the turn they are due, as several Rograkh/Silas primers list them (sources in data/primers.json)
  'Wheel of Fortune': ['2R', 'A', 2, 'guess'], 'Windfall': ['2U', 'A', 2, 'guess'], 'Timetwister': ['2U', 'B', 2, 'guess'], 'Necrodominance': ['2BBB', 'A', 2, 'guess'], 'Peer into the Abyss': ['4BBB', 'S', 3, 'guess']};
const RITUALS = {'Dark Ritual': ['B', [B_, B_, B_]], 'Cabal Ritual': ['1B', [B_, B_, B_]], 'Rite of Flame': ['R', [R_, R_]], 'Pyretic Ritual': ['1R', [R_, R_, R_]],
  'Desperate Ritual': ['1R', [R_, R_, R_]], 'Seething Song': ['2R', [R_, R_, R_, R_, R_]]};
const BASIC = {Plains: W_, Island: U_, Swamp: B_, Mountain: R_, Forest: G_};
const FETCH_TYPES = {'Flooded Strand': 'Plains|Island', 'Polluted Delta': 'Island|Swamp', 'Bloodstained Mire': 'Swamp|Mountain', 'Wooded Foothills': 'Mountain|Forest',
  'Windswept Heath': 'Forest|Plains', 'Marsh Flats': 'Plains|Swamp', 'Scalding Tarn': 'Island|Mountain', 'Verdant Catacombs': 'Swamp|Forest',
  'Arid Mesa': 'Mountain|Plains', 'Misty Rainforest': 'Forest|Island', 'Prismatic Vista': 'Basic'};
const LANDS = {
  'Ancient Tomb': [0, 0], 'City of Traitors': [0, 0], 'Bayou': [B_ | G_], 'Savannah': [G_ | W_], 'Scrubland': [W_ | B_],
  'Tropical Island': [G_ | U_], 'Tundra': [W_ | U_], 'Underground Sea': [U_ | B_], 'Boseiju, Who Endures': [G_],
  'Otawara, Soaring City': [U_], 'Shifting Woodland': [G_], 'Sink into Stupor // Soporific Springs': [U_],
  'Emergence Zone': [0], 'Gemstone Caverns': [0], 'Talon Gates of Madara': [0], "Gaea's Cradle": [],
}; // other lands use Scryfall's list of the mana they make
// name: [cost, mana value, mana made once it can tap]
const DORKS = {'Birds of Paradise': ['G', 1, ANY], 'Noble Hierarch': ['G', 1, G_ | W_ | U_], "Avacyn's Pilgrim": ['G', 1, W_],
  'Delighted Halfling': ['G', 1, LEGEND], 'Devoted Druid': ['1G', 2, G_]};
const HELPERS = {'Kinnan, Bonder Prodigy': ['GU', 2, G_ | U_], 'Badgermole Cub': ['1G', 2], 'Enduring Vitality': ['1GG', 3]};
const BODIES = {'Birds of Paradise': 1, 'Noble Hierarch': 1, "Avacyn's Pilgrim": 1, 'Delighted Halfling': 1, 'Devoted Druid': 2,
  'Kinnan, Bonder Prodigy': 2, 'Badgermole Cub': 2, 'Enduring Vitality': 3, 'Ranger-Captain of Eos': 3, 'Spellseeker': 3, 'Formidable Speaker': 3};
const isLand = c => c.type.includes('Land');
const maskOf = l => [...l].reduce((a, k) => a | (BIT[k] || 0), 0);
// '{1}{G/W}{B/P}' or '1GG' -> one mask per mana. Phyrexian mana is paid with life, X is 0.
const pipsOf = cost => (cost.includes('{') ? [...cost.matchAll(/{([^}]+)}/g)].map(m => m[1]) : cost.match(/\d+|[WUBRG]/g) || [])
  .flatMap(p => p.includes('P') || p === 'X' ? [] : /^\d+$/.test(p) ? Array(+p).fill(0) : p.startsWith('2/') ? [0, 0] : [maskOf(p)]).sort((a, b) => (b > 0) - (a > 0));
const PIPS = new Map(), pips = cost => PIPS.get(cost) || PIPS.set(cost, pipsOf(cost)).get(cost);

// Everything the search needs to know about one deck, worked out once.
// ranked: judge with the owner's table. Otherwise any engine or the commander counts, and nothing is graded.
const CTX = new WeakMap();
function prepare(all, commanders = [], ranked = true) {
  if (CTX.has(all)) return CTX.get(all);
  const byName = new Map(all.map(c => [c.name, c])), deck = new Set(byName.keys()), only = o => Object.fromEntries(Object.entries(o).filter(([n]) => deck.has(n)));
  const x = {byName, deck, ranked, engines: only({...ENGINES, ...(ranked ? {} : MORE)}), dorks: only(DORKS), helpers: only(HELPERS), mv: {...BODIES}, legends: {}, zone: {}, rocks: {}, land: {}, tapped: new Set(), fetch: {}, forests: new Set()};
  for (const c of all) { const n = c.name, value = pips(c.cost.split(' // ')[0]).length;
    if (isLand(c)) { x.land[n] = LANDS[n] || (c.mana ? [maskOf(c.mana)] : [0]); if (c.tapped) x.tapped.add(n); if (/Forest/.test(c.type)) x.forests.add(n); continue; }
    if (c.type.includes('Creature') && !(n in x.mv) && !ranked) x.mv[n] = value;
    if (c.type.includes('Legendary') && c.type.includes('Creature') && (n in HELPERS || !ranked)) x.legends[n] = maskOf(c.cost);
    if (ranked) continue;
    if (c.dork && value <= 2 && c.mana && !(n in DORKS) && !(n in HELPERS) && c.type.includes('Creature')) x.dorks[n] = [c.cost, value, maskOf(c.mana)];
    else if (c.rock && value <= 2 && c.mana && !['Sol Ring', 'Mana Vault', 'Grim Monolith', 'Chrome Mox', 'Mox Diamond', 'Mox Amber', 'Mox Opal', 'Springleaf Drum'].includes(n) && c.type.includes('Artifact')) x.rocks[n] = [c.cost, maskOf(c.mana)];
    else if (['cardeng', 'manaeng'].includes(c.packages[0]) && !(c.dork && c.packages[0] === 'manaeng') && !x.engines[n] && !(n in HELPERS) && !(n in DORKS) && /Creature|Enchantment|Artifact|Planeswalker/.test(c.type) && value >= 1 && value <= 5
      && !(c.packages[0] === 'manaeng' && value === 1 && !c.type.includes('Creature')) && n !== "Biomancer's Familiar") // Candelabra or Training Grounds helps a plan but is not one
      x.engines[n] = [c.cost, 'B', Math.max(1, value > 2 ? value - 1 : value), 'guess'];
  }
  for (const [f, t] of Object.entries(FETCH_TYPES)) if (deck.has(f)) { const got = new Map(); // a few copies of a basic, in case some are in hand
    x.fetch[f] = all.filter(c => c.type.includes('Land') && new RegExp(t).test(c.type.split(' // ')[0]) && !(f in FETCH_TYPES && c.name === f)).filter(c => {
      const k = x.land[c.name].join() + x.tapped.has(c.name); got.set(k, (got.get(k) || 0) + 1); return got.get(k) <= 3; }).map(c => c.name); }
  for (const c of commanders) { const v = pips(c.cost.split(' // ')[0]).length, m = maskOf(c.colors || c.cost); x.zone[c.name] = [c.cost.split(' // ')[0], v]; x.mv[c.name] = v; x.legends[c.name] = m; }
  if (!ranked && commanders.length === 1) { const [n] = Object.keys(x.zone), v = x.mv[n]; if (v >= 2) x.goalCommander = [n, [x.zone[n][0], 'A', Math.max(2, v - 1), 'guess']]; }
  const known = Object.keys(x.engines).filter(n => !x.engines[n][3] || n in MORE), rest = Object.keys(x.engines).filter(n => x.engines[n][3] && !(n in MORE)).sort((a, b) => pips(x.engines[a][0]).length - pips(x.engines[b][0]).length);
  x.find = ranked ? known : [...known, ...rest.slice(0, Math.max(0, 8 - known.length))];
  CTX.set(all, x); return x;
}
const GOAL_CREATURES = {'Abhorrent Oculus': 3, 'Faerie Mastermind': 2, 'Esper Sentinel': 1, 'The Queen of Dale': 2, "Thassa's Oracle": 2};
const MANA_TARGETS = ['Mana Vault', 'Sol Ring', 'Lotus Petal', 'Ancient Tomb', 'Command Tower', 'Dark Ritual'];
const TOP_TUTORS = {'Vampiric Tutor': 'B', 'Imperial Seal': 'B', 'Enlightened Tutor': 'W', 'Worldly Tutor': 'G', 'Mystical Tutor': 'U'};
const LIMIT = {'Enlightened Tutor': /Artifact|Enchantment/, 'Worldly Tutor': /Creature/, 'Mystical Tutor': /Instant|Sorcery/};
const HAND_TUTORS = {'Demonic Tutor': '1B', 'Grim Tutor': '1BB'};
const ORACLE = "Thassa's Oracle", EMPTY = {'Demonic Consultation': 'B', 'Tainted Pact': '1B'};
const LUCK = 'Gemstone Caverns', SAC = ['Eldritch Evolution', 'Neoform'];
const short_ = n => n.split(' // ')[0].replace(/ #\d+$/, '').replace(/^The /, '');
const BIT = {W: W_, U: U_, B: B_, R: R_, G: G_};

// Every distinct way to pay: `pool` is a sorted list of masks. Paying with a mask that is a subset of
// another payable one is never worse, so only the smallest masks are tried.
function pay(pool, cost, legendary) {
  const eff = m => m & LEGEND ? (legendary ? ANY : 0) : m;
  let out = [pool];
  for (const p of pips(cost)) {
    const next = new Map();
    for (const q of out) {
      const can = [...new Set(q)].filter(m => p === 0 || eff(m) & p);
      for (const m of can) if (!can.some(o => o !== m && (eff(o) & eff(m)) === eff(o) && (eff(o) !== eff(m) || o > m))) {
        const r = q.slice(); r.splice(r.indexOf(m), 1); next.set(r.join(), r);
      }
    }
    out = [...next.values()];
  }
  return out;
}

// hand: card names. x: from prepare(). extraLand: assume an any-color land is drawn for that turn.
function search(hand, x, {maxUsed = 7, extraLand = 0, lucky = false} = {}) { // lucky: not going first, so Gemstone Caverns may start in play
  const start = new Set(hand), found = [], seen = new Set();
  const inDeck = n => x.deck.has(n), info = n => x.byName.get(n), CREATURE_MV = x.mv, E = x.engines;
  const without = (h, ...ns) => h.filter(c => !ns.includes(c));
  const usedOf = h => { let n = start.size; for (const c of h) if (start.has(c)) n--; return n; };
  const wantsBodies = hand.some(n => SAC.includes(n) || n === 'Mox Amber' || n === 'Culling the Weak');
  let steps = 0;

  function goal(s, name, spec, line, turn = s.turn) {
    const used = usedOf(s.hand); if (used > maxUsed) return;
    found.push({name, spec, turn, used, tutors: s.tutors, left: s.hand.filter(c => start.has(c)), line, board: s.board});
  }
  function step(s) {
    if (++steps > 60000) return;
    if (usedOf(s.hand) > maxUsed) return;
    const key = s.turn + '|' + (s.played ? 1 : 0) + s.tutors + (s.top || '') + '|' + s.hand.slice().sort().join() + '|' + s.board.slice().sort().join() + '|' + s.pool.join();
    if (seen.has(key)) return; seen.add(key);
    const has = n => s.hand.includes(n), on = n => s.board.includes(n);
    const say = t => [...s.line, [s.turn, t]];
    const go = (d, text) => step({...s, ...d, line: text ? say(text) : s.line});
    const add = (pool, ...m) => pool.concat(m).sort((a, b) => a - b);
    const creatures = s.board.filter(n => n in CREATURE_MV);
    const each = (cost, f, legendary) => { for (const p of pay(s.pool, cost, legendary)) f(p); };

    // goals
    for (const n of s.hand) if (E[n]) {
      const legend = info(n).type.includes('Legendary');
      if (n === 'Survival of the Fittest' && !s.hand.some(c => c in CREATURE_MV || c in GOAL_CREATURES)) continue;
      if (pay(s.pool, E[n][0], legend).length) goal({...s, hand: without(s.hand, n)}, n, E[n], say(short_(n)));
    }
    if (x.goalCommander) { const [n, spec] = x.goalCommander; if (!on(n) && pay(s.pool, spec[0], true).length) goal(s, n, spec, say(short_(n) + ' from the command zone')); }
    if (has(ORACLE)) for (const [e, c] of Object.entries(EMPTY)) if (has(e)) {
      const cost = c === 'B' ? 'UUB' : '1UUB';
      if (pay(s.pool, cost).length) goal({...s, hand: without(s.hand, ORACLE, e)}, 'win:' + e, WIN, say(`Thassa's Oracle, then ${e} with its trigger on the stack`));
    }
    if ('Thrasios, Triton Hero' in x.zone && has('Swift Reconfiguration') && on('Devoted Druid') && pay(s.pool, 'WU').length)
      goal({...s, hand: without(s.hand, 'Swift Reconfiguration')}, 'win:druid', WIN, say('Swift Reconfiguration on Devoted Druid for endless green mana, then Thrasios'));

    // lands. A tutored card on top of the library is lost to any shuffle, so no fetching over it.
    const drop = (n, board, hand, text) => {
      const b = board.filter(l => l !== 'City of Traitors');
      let units = x.land[n] || [ANY];
      if (n === "Gaea's Cradle") units = creatures.map(() => G_);
      if (x.tapped.has(n) || n === 'Shifting Woodland' && !b.some(l => x.forests.has(l))) { units = []; text += ' (tapped)'; }
      go({hand, board: [...b, n], played: true, pool: add(s.pool, ...units)}, text);
    };
    if (!s.played) for (const n of s.hand) if (n === 'Any land' || s.land(n)) {
      if (x.fetch[n]) { if (!s.top) for (const d of x.fetch[n]) if (!start.has(d) && !on(d)) drop(d, s.board, without(s.hand, n), `${n} for ${d}`); }
      else drop(n, s.board, without(s.hand, n), n === 'Any land' ? 'the land you draw' : short_(n));
    }

    // fast mana
    const kin = on('Kinnan, Bonder Prodigy'), rock = (...m) => add(s.pool, ...m, ...(kin && m.length ? [m[0]] : []));
    if (has('Lotus Petal')) go({hand: without(s.hand, 'Lotus Petal'), pool: rock(ANY)}, 'Lotus Petal');
    if (has('Elvish Spirit Guide')) go({hand: without(s.hand, 'Elvish Spirit Guide'), pool: add(s.pool, G_)}, 'exile Elvish Spirit Guide');
    if (has('Simian Spirit Guide')) go({hand: without(s.hand, 'Simian Spirit Guide'), pool: add(s.pool, R_)}, 'exile Simian Spirit Guide');
    for (const n of s.hand) if (RITUALS[n]) each(RITUALS[n][0], p => go({hand: without(s.hand, n), pool: add(p, ...RITUALS[n][1])}, n));
    if (has('Culling the Weak') && creatures.length) each('B', p => go({hand: without(s.hand, 'Culling the Weak'), board: without(s.board, creatures[0]), pool: add(p, B_, B_, B_, B_)}, `Culling the Weak, sacrificing ${short_(creatures[0])}`));
    for (const n of s.hand) if (x.rocks[n]) each(x.rocks[n][0], p => go({hand: without(s.hand, n), board: [...s.board, n], pool: add(p, x.rocks[n][1], ...(kin ? [x.rocks[n][1]] : []))}, short_(n)));
    if (has('Sol Ring')) each('1', p => go({hand: without(s.hand, 'Sol Ring'), board: [...s.board, 'Sol Ring'], pool: add(p, 0, 0, ...(kin ? [0] : []))}, 'Sol Ring'));
    for (const [n, c] of [['Mana Vault', '1'], ['Grim Monolith', '2']]) if (has(n)) each(c, p => {
      go({hand: without(s.hand, n), pool: add(p, 0, 0, 0, ...(kin ? [0] : []))}, n);
      if (s.turn < 3) go({hand: without(s.hand, n), board: [...s.board, n], pool: p}, n + ', saving its mana');
    });
    if (has('Mox Diamond')) for (const c of s.hand) if (c !== 'Any land' && s.land(c))
      go({hand: without(s.hand, 'Mox Diamond', c), board: [...s.board, 'Mox Diamond'], pool: rock(ANY)}, `Mox Diamond, discarding ${short_(c)}`);
    if (has('Chrome Mox')) for (const c of s.hand) { const m = s.colors(c); if (m)
      go({hand: without(s.hand, 'Chrome Mox', c), board: [...s.board, 'Chrome Mox:' + m], pool: rock(m)}, `Chrome Mox, exiling ${short_(c)}`); }
    if (has('Mox Amber')) { const m = s.board.reduce((a, n) => a | (x.legends[n] || 0), 0); if (m)
      go({hand: without(s.hand, 'Mox Amber'), board: [...s.board, 'Mox Amber'], pool: rock(m)}, 'Mox Amber'); }

    // creatures. Nothing cast on turn 3 can tap before the search ends, so bodies then only matter as fodder.
    const cast = (n, [cost], legendary) => each(cost, p => go({hand: without(s.hand, n), board: [...s.board, n], pool: p}, short_(n)), legendary);
    for (const n of s.hand) if ((x.dorks[n] || x.helpers[n]) && (s.turn < 3 || wantsBodies || n === 'Devoted Druid')) cast(n, x.dorks[n] || x.helpers[n], n in x.legends);
    if (wantsBodies) for (const n in x.zone) if (!on(n)) cast(n, x.zone[n], true);

    // tutors
    if (s.tutors < 2) {
      const T = s.tutors + 1, fresh = n => inDeck(n) && !start.has(n) && !on(n) && !has(n);
      const holdsWin = has(ORACLE) ? Object.keys(EMPTY) : Object.keys(EMPTY).some(has) ? [ORACLE] : [];
      const druid = has('Devoted Druid') || on('Devoted Druid') ? ['Swift Reconfiguration'] : has('Swift Reconfiguration') ? ['Devoted Druid'] : [];
      const any = [...x.find, ...MANA_TARGETS, ...holdsWin, ...druid].filter(fresh);
      if (!s.top) {
        for (const n in HAND_TUTORS) if (has(n)) each(HAND_TUTORS[n], p => { for (const t of any) go({hand: [...without(s.hand, n), t], pool: p, tutors: T}, `${n} for ${short_(t)}`); });
        if (has('Crop Rotation')) for (const l of s.board) if (s.isLandOnBoard(l)) each('G', p => {
          for (const t of ['Ancient Tomb', 'City of Traitors', "Gaea's Cradle"].filter(fresh)) {
            const units = t === "Gaea's Cradle" ? creatures.map(() => G_) : [0, 0];
            if (units.length > 1) go({hand: without(s.hand, 'Crop Rotation'), board: [...without(s.board, l), t], pool: add(p, ...units), tutors: T}, `Crop Rotation, sacrificing ${short_(l.split(':')[0])}, for ${short_(t)}`); } });
        // creatures straight onto the battlefield
        const fetchBody = (card, cost, ok, gone, how) => each(cost, p => { for (const [t, mv] of Object.entries(GOAL_CREATURES)) if (ok(mv) && fresh(t)) {
          const n = {...s, hand: without(s.hand, card), board: gone ? without(s.board, gone) : s.board, tutors: T}, line = say(`${card}${how} for ${short_(t)}`);
          if (t === ORACLE) { for (const [e, c] of Object.entries(EMPTY)) if (n.hand.includes(e) && pay(p, c).length)
            goal({...n, hand: without(n.hand, e)}, 'win:' + e, WIN, [...line, [s.turn, `${e} with Oracle's trigger on the stack`]]); }
          else goal(n, t, t === 'Abhorrent Oculus' ? OCULUS : ENGINES[t], line); } });
        for (const c of creatures) { const mv = CREATURE_MV[c], how = `, sacrificing ${short_(c)},`;
          if (has('Eldritch Evolution')) fetchBody('Eldritch Evolution', '1GG', v => v <= mv + 2, c, how);
          if (has('Neoform')) fetchBody('Neoform', 'GU', v => v === mv + 1, c, how); }
        for (const card of ["Nature's Rhythm", 'Finale of Devastation']) if (has(card)) for (const x of [1, 2, 3]) fetchBody(card, x + 'GG', v => v === x, null, `, X is ${x},`);
        // creature that finds a card
        const finder = (card, cost, list, discard) => { if (has(card)) each(cost, p => { for (const t of list.filter(fresh)) for (const d of discard ? without(s.hand, card).filter(c => !(c in MANA_TARGETS)) : [null])
          go({hand: [...without(s.hand, card, d), t], board: [...s.board, card], pool: p, tutors: T}, `${card} for ${short_(t)}${d ? ', discarding ' + short_(d) : ''}`); }); };
        finder('Ranger-Captain of Eos', '1WW', ['Esper Sentinel']);
        finder('Spellseeker', '2U', has(ORACLE) ? Object.keys(EMPTY) : []);
        finder('Formidable Speaker', '2G', Object.keys(EMPTY).some(has) ? [ORACLE] : ['Faerie Mastermind'], true);
      }
    }
    const topTutor = (st, n, text, now) => { if (st.tutors >= 2 || st.top || !st.hand.includes(n)) return;
      const fresh = t => inDeck(t) && !start.has(t) && !st.board.includes(t) && !st.hand.includes(t);
      const list = [...x.find, ...(LIMIT[n] ? Object.keys(E).filter(k => !x.find.includes(k)) : []), ...MANA_TARGETS,
        ...(st.hand.includes(ORACLE) ? Object.keys(EMPTY) : Object.keys(EMPTY).some(e => st.hand.includes(e)) ? [ORACLE] : []),
        ...(st.hand.includes('Devoted Druid') || st.board.includes('Devoted Druid') ? ['Swift Reconfiguration'] : st.hand.includes('Swift Reconfiguration') ? ['Devoted Druid'] : [])].filter(t => !LIMIT[n] || info(t) && LIMIT[n].test(info(t).type));
      for (const p of pay(st.pool, TOP_TUTORS[n])) for (const t of list.filter(fresh)) {
        const h = without(st.hand, n), line = [...st.line, [st.turn, `${text}${n} for ${short_(t)}`]];
        step(now ? {...st, hand: [...h, t], pool: p, tutors: st.tutors + 1, line} : {...st, hand: h, pool: p, tutors: st.tutors + 1, top: t, line}); } };
    if (s.turn < 3) {
      for (const n in TOP_TUTORS) topTutor(s, n, '');
      // next turn: untap, optional instant tutor in upkeep, draw
      let pool = [];
      const vit = on('Enduring Vitality'), cub = on('Badgermole Cub');
      for (const n of s.board) {
        const [name, m] = n.split(':'); let u = null, creature = false;
        if (name in x.dorks) { u = [vit ? ANY : x.dorks[name][2]]; creature = true; if (name === 'Devoted Druid') u.push(vit ? ANY : G_); }
        else if (name in CREATURE_MV) { if (vit) { u = [ANY]; creature = true; } }
        else if (name === 'Sol Ring') u = [0, 0]; else if (name === 'Mana Vault' || name === 'Grim Monolith') u = [0, 0, 0]; else if (x.rocks[name]) u = [x.rocks[name][1]];
        else if (name === 'Chrome Mox') u = [+m]; else if (name === 'Mox Diamond') u = [ANY];
        else if (name === 'Mox Amber') { const a = s.board.reduce((q, l) => q | (x.legends[l] || 0), 0); u = a ? [a] : null; }
        else { pool.push(...(m === 'luck' ? [ANY] : name === "Gaea's Cradle" ? creatures.map(() => G_) : x.land[name] || [ANY])); continue; }
        if (!u) continue;
        const taps = name === 'Devoted Druid' ? 2 : 1;
        pool.push(...u); for (let i = 0; i < taps; i++) { if (kin) pool.push(u[0]); if (creature && cub) pool.push(G_); }
      }
      if (cub) pool.push(G_); // the land it animated
      pool.sort((a, b) => a - b);
      const h = s.hand.slice(); if (extraLand === s.turn + 1) h.push('Any land');
      const next = {...s, turn: s.turn + 1, pool, played: false, hand: h, top: null};
      if (s.top) next.hand = [...h, s.top];
      step(next);
      if (!s.top) for (const n of ['Vampiric Tutor', 'Enlightened Tutor', 'Worldly Tutor', 'Mystical Tutor']) topTutor(next, n, 'in upkeep, ', true);
    }
  }
  const first = {hand: hand.slice(), board: [], pool: [], turn: 1, played: false, tutors: 0, top: null, line: [],
    land: n => info(n) ? isLand(info(n)) : false, isLandOnBoard: n => n === 'Any land' || n === LUCK + ':luck' || (info(n) ? isLand(info(n)) : false),
    colors: n => { const c = info(n); if (!c || isLand(c) || c.type.includes('Artifact')) return 0;
      return [...'WUBRG'].reduce((a, k) => a | (c.cost.split(' // ')[0].includes(k) ? BIT[k] : 0), 0); }};
  step(first);
  if (lucky && hand.includes(LUCK)) for (const c of hand) if (c !== LUCK) step({...first, hand: without(hand, LUCK, c), board: [LUCK + ':luck'], pool: [ANY], line: [[1, `${LUCK} starts in play, exiling ${short_(c)}`]]});
  return {found, steps, capped: steps > 60000};
}

const COMBO = {'win:Demonic Consultation': "Thassa's Oracle win", 'win:Tainted Pact': "Thassa's Oracle win", 'win:druid': 'Infinite mana with Thrasios'};
const landOdds = (lands, library, draws) => { let miss = 1; for (let i = 0; i < draws; i++) miss *= (library - lands - i) / (library - i); return 1 - miss; };

// drawn: card objects (up to 7). size: how many you keep. all: every card object in the deck.
// commanders and ranked matter only the first time a deck is seen.
function planHand(drawn, size, all, commanders, ranked, lucky = false) {
  const x = prepare(all, commanders, ranked), {byName, mv: CREATURE_MV, engines: E} = x, names = drawn.map(c => c.name);
  const answer = n => byName.get(n)?.packages[0] === 'answer';
  const backup = l => l.filter(n => answer(n) || E[n] || (byName.get(n) && byName.get(n).packages.includes('tutor') && !isLand(byName.get(n))));
  let best = null;
  const consider = (f, odds) => {
    const [, band, due] = f.spec;
    let g = GRADES.indexOf(MATRIX[band][Math.max(-2, Math.min(2, f.turn - due)) + 2]);
    const spare = backup(f.left).slice(0, Math.max(0, size - f.used));
    if (f.name === 'Birthing Pod' && ![...f.left, ...f.board].some(n => n in CREATURE_MV || n in GOAL_CREATURES)) g++; // only a commander to feed it
    if (band !== 'S' && !spare.length) g++;  // nothing left if it is answered
    if (odds) g += odds < .6 ? 6 : 4;        // needs a land off the top: downgrade hard
    g = Math.min(g, GRADES.length - 1);
    const score = [g, f.turn, f.tutors, f.used, f.line.length];
    const d = best ? score.map((v, i) => v - best.score[i]).find(v => v) || 0 : -1;
    if (d < 0) best = {...f, odds, spare, score, grade: GRADES[g]};
  };
  const r = search(names, x, {maxUsed: size, lucky}); r.found.forEach(f => consider(f));
  if (drawn.some(isLand) && (!best || GRADES.indexOf(best.grade) > GRADES.indexOf('C'))) { // never bank on a first land
    const lands = all.filter(isLand).length - drawn.filter(isLand).length, library = all.length - drawn.length;
    for (const t of [2, 3]) search(names, x, {maxUsed: size, extraLand: t, lucky}).found
      .filter(f => f.line.some(l => l[1] === 'the land you draw')).forEach(f => consider(f, landOdds(lands, library, t - f.line.filter(l => Object.keys(TOP_TUTORS).some(n => l[1].includes(n + ' for'))).length)));
  }
  const cutoff = CUTOFF[size], grade = best ? best.grade : 'F';
  const keep = size <= 4 || GRADES.indexOf(grade) <= GRADES.indexOf(cutoff);
  // Cards to bottom: whatever the plan does not use, keeping lands up to three, then backups, then cheap cards.
  const inPlan = n => best && !best.left.includes(n);
  let lands = drawn.filter(c => isLand(c) && inPlan(c.name)).length;
  const kept = new Set(names.filter(inPlan)), mv = c => (c.cost.split(' // ')[0].match(/{[^}]+}/g) || []).reduce((s, p) => s + (p === '{X}' ? 0 : p === '{0}' ? 0 : +p.slice(1, -1) || 1), 0);
  while (kept.size < Math.min(size, names.length)) {
    const worth = c => isLand(c) ? (lands < 3 ? 100 : 1) : (E[c.name] || answer(c.name) ? 50 : c.packages.includes('tutor') ? 40 : 20) - mv(c);
    const c = drawn.filter(x => !kept.has(x.name)).reduce((a, b) => worth(b) > worth(a) ? b : a);
    if (isLand(c)) lands++; kept.add(c.name);
  }
  const turns = best ? [1, 2, 3].map(t => [t, best.line.filter(l => l[0] === t).map(l => l[1])]).filter(t => t[1].length) : [];
  return {ranked: x.ranked, keep, grade, cutoff, steps: r.steps, capped: r.capped, bottom: names.map((n, i) => kept.has(n) ? -1 : i).filter(i => i >= 0),
    goal: best && {name: best.name, title: COMBO[best.name] || short_(best.name), turn: best.turn, tutors: best.tutors, guess: !!best.spec[3], odds: best.odds, spare: best.spare.map(short_)}, turns,
    stuck: best ? [] : names.filter(n => E[n]).map(short_)};
}
if (typeof module !== 'undefined') module.exports = {planHand, isLand};
