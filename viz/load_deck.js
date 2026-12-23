// The stored deck with the mana facts the planner needs, for tests. The page gets the same from build_page.py.
const fs = require('fs'), zlib = require('zlib');
const db = JSON.parse(zlib.gunzipSync(fs.readFileSync(__dirname + '/dist/cloud/data/cards.json.gz'))).cards, by = new Map(db.map(c => [c[0], c]));
const facts = c => { const e = (by.get(c.name) || [])[5] || {}; return {...c, mana: e.m, tapped: e.t, dork: e.d, rock: e.r}; };
exports.deckCards = () => require('./data/creature_factory.json').cards.map(facts);
exports.commanders = [{name: 'Thrasios, Triton Hero', cost: '{G}{U}'}, {name: 'Tymna the Weaver', cost: '{1}{W}{B}'}];
