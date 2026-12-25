// node viz/score_hands.js   How often the mulligan planner agrees with the verdicts of primer authors.
const fs = require('fs'), zlib = require('zlib'), D = __dirname + '/dist/cloud/data/';
const {planHand} = require('./src/plan.js'), {numbers, plain, cardOf, settlePackages} = require('./src/shape.js');
const db = JSON.parse(zlib.gunzipSync(fs.readFileSync(D + 'cards.json.gz'))), ids = numbers(db), {sources} = require('./data/primer_hands.json');
const tally = {both: 0, n: 0, 'we keep, they ship': 0, 'we ship, they keep': 0};
for (const s of sources) { const {cards, deck} = JSON.parse(fs.readFileSync(D + `decks/${s.deck}.json`)); let ok = 0; console.log(`\n${s.deck}, ${s.author}`);
  for (const [seat, keep, list] of s.hands) { const hand = list.split('|').map(n => { const have = cards.find(c => c.name.split(' // ')[0] === n), id = ids.get(plain(n)); if (have) return have; if (id === undefined) { console.log('  no card data:', n); return {name: n, cost: '', type: '', packages: ['fast']}; } const c = {...cardOf(db.cards[id]), packages: db.cards[id][3].split(' ')}; settlePackages([c], []); return c; });
    const p = planHand(hand, 7, [...cards, ...hand.filter(c => !cards.includes(c))], deck.commanders, false), same = p.keep === !!keep; tally.n++; if (same) { tally.both++; ok++; } else tally[keep ? 'we ship, they keep' : 'we keep, they ship']++;
    if (!same || process.argv[2]) console.log(` ${same ? 'same' : 'DIFF'}  they ${keep ? 'keep' : 'ship'}, we ${p.keep ? 'keep' : 'ship'} (${p.grade}${p.goal ? ', ' + p.goal.title + ' turn ' + p.goal.turn : ''}): ${list}`); }
  console.log(` agree on ${ok} of ${s.hands.length}`); }
console.log('\n', tally);
