// The small score shapes in the deck menu: six scores for each stored deck, worked out with the page's own code.
// build_page.py runs this and puts the result in the page. Prints {deck: [six scores]}.
const fs = require('fs'), zlib = require('zlib'), path = require('path'), {scoresOf, piecesOf} = require('./src/scores.js');
const data = path.join(__dirname, 'dist/cloud/data'), short = n => n.split(' // ')[0].replace(/ #\d+$/, ''), slug = n => n.toLowerCase().replace(/'/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
const marks = {}, marksOf = f => marks[f] ||= JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(data, f === 'cedh' ? '' : f, 'scores.json.gz'))));
const out = {}, shape = d => { const f = d.deck.format || 'cedh', S = marksOf(f), main = new Map(), heads = d.deck.commanders.map(c => short(c.name)); for (const c of d.cards) if (!c.side) main.set(short(c.name), (main.get(short(c.name)) || 0) + 1);
  const key = f === 'cedh' ? slug([...heads].sort().join(' ')) : d.tournaments.shared ? '' : slug(d.tournaments.near || d.deck.name); return scoresOf(main, heads, piecesOf(d.cards, d.combos), key, S).at.map(v => Math.round(v * 10) / 10); };
for (const f of fs.readdirSync(path.join(data, 'decks')).sort()) out[f.replace('.json', '')] = shape(JSON.parse(fs.readFileSync(path.join(data, 'decks', f))));
console.log(JSON.stringify(out));
