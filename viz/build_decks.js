// node viz/build_decks.js   Builds one map per deck in data/reps.json, data/build_lists.json, data/modern.json and data/legacy.json.
const fs = require('fs'), zlib = require('zlib'), {Worker, isMainThread, parentPort, workerData} = require('worker_threads');
const {readLists, shapeDeck, interactions} = require('./src/shape.js');
const V = __dirname, OUT = V + '/dist/cloud/data/', gz = f => JSON.parse(zlib.gunzipSync(fs.readFileSync(OUT + f)));
const [reps, ...others] = ['reps', 'modern', 'legacy'].map(f => JSON.parse(fs.readFileSync(`${V}/data/${f}.json`)));
const called = r => r.nick || (r.commanders.length > 1 ? r.commanders.map(n => n.split(/[ ,]/)[0]).join(' and ') : r.name.split(/ \/\/ |,/)[0]);
// One more list for each build, as a deck of its own
const picks = JSON.parse(fs.readFileSync(V + '/data/build_lists.json')), kinds = JSON.parse(fs.readFileSync(V + '/data/known_packages.json')).builds;
for (const k of kinds) { const rep = reps.decks.find(r => r.lists === k.lists); for (const b of k.builds) { const p = picks[k.lists][b.id]; if (p.main) reps.decks.push({...p, name: rep.name, nick: `${called(rep)}, ${b.name}`, commanders: rep.commanders, lists: k.lists, build: b.what}); } }
async function build60(todo, format) {
  const db = gz(format + '/cards.json.gz'), combos = gz(format + '/combos.json.gz'), number = new Map(db.cards.map((c, i) => [c[0].split(' // ')[0], i]));
  for (const r of todo) {
    const b = fs.readFileSync(`${OUT}${format}/lists/${r.lists}.bin`), lists = readLists(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)), part = (o, side) => Object.entries(o).map(([n, q]) => [number.get(n), q, side]);
    const d = await shapeDeck(db, combos, lists, [...part(r.main, false), ...part(r.side, true)], []), [, count, from, to] = db.lists[r.lists];
    fs.writeFileSync(`${OUT}decks/${r.slug}.json`, JSON.stringify({deck: {format, slug: r.slug, name: r.name, rep: r.event, date: r.date, place: r.place, field: r.field, from: r.from, shared: r.shared, url: r.url, colors: r.colors, commanders: []},
      tournaments: {lists: count, from, to}, combos: d.combos, v: d.v, links: d.links, seek: d.seek, cards: d.cards}));
    parentPort.postMessage(`${r.slug}: ${d.cards.length} cards, ${d.combos.length} combos, stress ${d.stress}`);
  }
}
async function build(todo) {
  const db = gz('cards.json.gz'), combos = gz('combos.json.gz'), number = new Map(db.cards.map((c, i) => [c[0].split(' // ')[0], i]));
  for (const r of todo) {
    const b = fs.readFileSync(`${OUT}lists/${r.lists}.bin`), lists = readLists(b.buffer.slice(b.byteOffset, b.byteOffset + b.length));
    const d = await shapeDeck(db, combos, lists, Object.entries(r.main).map(([n, q]) => [number.get(n), q]), r.commanders.map(n => number.get(n)));
    const [, count, from, to] = db.lists[r.lists];
    fs.writeFileSync(`${OUT}decks/${r.slug}.json`, JSON.stringify({deck: {slug: r.slug, name: called(r), build: r.build, rep: r.event, date: r.date, place: r.place, field: r.field, from: r.from, shared: r.shared,
      url: `https://cedhstats.org/tournaments/${r.tid}`, commanders: d.commanders}, tournaments: {lists: count, from, to}, combos: d.combos, v: d.v, links: d.links, seek: d.seek, cards: d.cards}));
    parentPort.postMessage(`${r.slug}: ${d.cards.length} cards, ${d.combos.length} combos, stress ${d.stress}`);
  }
}
if (!isMainThread) build(workerData[0]).then(() => build60(workerData[1], 'modern')).then(() => build60(workerData[2], 'legacy'));
else {
  const home = JSON.parse(fs.readFileSync(V + '/data/creature_factory.json'));
  fs.writeFileSync(V + '/data/creature_factory_links.json', JSON.stringify(interactions(gz('cards.json.gz'), gz('combos.json.gz'), home.cards, home.combos, home.deck.commanders)));
  fs.rmSync(OUT + 'decks', {recursive: true, force: true}); fs.mkdirSync(OUT + 'decks', {recursive: true});
  const n = Math.min(4, require('os').cpus().length);
  for (let k = 0; k < n; k++) new Worker(__filename, {workerData: [reps, ...others].map(x => x.decks.filter((_, i) => i % n === k))}).on('message', m => console.log(m)).on('error', e => { throw e; });
}
