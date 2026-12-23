// node viz/build_decks.js   Builds one map per deck in data/reps.json, then the deck menu.
const fs = require('fs'), zlib = require('zlib'), {Worker, isMainThread, parentPort, workerData} = require('worker_threads');
const {readLists, shapeDeck, interactions} = require('./src/shape.js');
const V = __dirname, OUT = V + '/dist/cloud/data/', gz = f => JSON.parse(zlib.gunzipSync(fs.readFileSync(OUT + f)));
const reps = JSON.parse(fs.readFileSync(V + '/data/reps.json'));
async function build(todo) {
  const db = gz('cards.json.gz'), combos = gz('combos.json.gz'), sig = gz('signatures.json.gz'), number = new Map(db.cards.map((c, i) => [c[0].split(' // ')[0], i]));
  for (const r of todo) {
    const b = fs.readFileSync(`${OUT}lists/${r.lists}.bin`), lists = readLists(b.buffer.slice(b.byteOffset, b.byteOffset + b.length));
    const d = await shapeDeck(db, combos, sig, lists, Object.entries(r.main).map(([n, q]) => [number.get(n), q]), r.commanders.map(n => number.get(n)));
    const [, count, from, to] = db.lists[r.lists];
    fs.writeFileSync(`${OUT}decks/${r.slug}.json`, JSON.stringify({deck: {slug: r.slug, name: r.nick || (r.commanders.length > 1 ? r.commanders.map(n => n.split(/[ ,]/)[0]).join(' and ') : r.name.split(/ \/\/ |,/)[0]), rep: r.event, date: r.date, place: r.place, field: r.field, from: r.from, shared: r.shared,
      url: `https://cedhstats.org/tournaments/${r.tid}`, commanders: d.commanders}, tournaments: {lists: count, from, to}, combos: d.combos, v: d.v, links: d.links, lead: d.lead, seek: d.seek, cards: d.cards}));
    parentPort.postMessage(`${r.slug}: ${d.cards.length} cards, ${d.combos.length} combos, stress ${d.stress}`);
  }
}
if (!isMainThread) build(workerData);
else {
  const home = JSON.parse(fs.readFileSync(V + '/data/creature_factory.json'));
  fs.writeFileSync(V + '/data/creature_factory_links.json', JSON.stringify(interactions(gz('cards.json.gz'), gz('combos.json.gz'), gz('signatures.json.gz'), home.cards, home.combos, home.deck.commanders)));
  fs.rmSync(OUT + 'decks', {recursive: true, force: true}); fs.mkdirSync(OUT + 'decks', {recursive: true});
  const n = Math.min(4, require('os').cpus().length);
  for (let k = 0; k < n; k++) new Worker(__filename, {workerData: reps.decks.filter((_, i) => i % n === k)}).on('message', m => console.log(m)).on('error', e => { throw e; });
}
