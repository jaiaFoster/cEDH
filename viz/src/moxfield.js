/* ---- Moxfield: read a linked deck, and follow it. The site's server does the asking; editing stays on Moxfield. ---- */
const MOX = /moxfield\.com\/decks\/([A-Za-z0-9_-]{6,100})/, linkOf = d => d.deck.home ? (MOX.exec(d.deck.url) || [])[1] : d.deck.link, pageOf = d => 'https://moxfield.com/decks/' + encodeURIComponent(linkOf(d));
const askMoxfield = async id => { const r = await fetch('/api/cloud/moxfield/' + id), d = await r.json().catch(() => null); if (!r.ok || !d) throw Object.assign(Error('moxfield'), {told: d && d.error || 'Could not reach Moxfield. Try again, or paste the exported list.'}); return d; };
const moxText = m => { const l = x => x.map(([n, q]) => q + ' ' + n); return [...(m.commanders.length ? ['Commander', ...m.commanders.map(n => '1 ' + n), ''] : []), 'Deck', ...l(m.main), ...(m.commanders.length || !m.side.length ? [] : ['', 'Sideboard', ...l(m.side)])].join('\n'); };
// A deck as one string, to tell whether two lists are the same
const listing_ = (heads, main, side) => { const sum = l => { const m = new Map(); for (const [n, q] of l) { const k = plain(short(n)); m.set(k, (m.get(k) || 0) + q); } return [...m].map(x => x.join(' ')).sort().join('|'); }; return [sum(heads.map(n => [n, 1])), sum(main), sum(side)].join('/'); };
const sameAs = d => listing_(d.deck.commanders.map(c => c.name), d.cards.filter(c => !c.side).map(c => [c.name, 1]), d.cards.filter(c => c.side).map(c => [c.name, 1])), fromMox = m => listing_(m.commanders, m.main, m.commanders.length ? [] : m.side);
const linked = m => ({link: m.id, by: m.author, updated: m.updated.slice(0, 10), page: m.name});
// The owner's deck comes with the site. If it has changed on Moxfield since the site was built, this device builds the new list and keeps it until the site catches up.
const homeOf = d => ({...d, deck: {...BAKED.deck, commanders: d.deck.commanders, missing: d.deck.missing, updated: d.deck.updated, live: true}, notes: BAKED.notes, lines: BAKED.lines.map(v => ({...v, cards: v.cards.map(i => d.cards.findIndex(c => c.name === BAKED.cards[i].name))})).filter(v => !v.cards.includes(-1))});
const fresh_ = () => { const x = keep.get('home', null); HOME = x && x.on === sameAs(BAKED) && x.d.v === 3 ? homeOf(x.d) : BAKED; };
const looked = {};
async function follow() { const {d, id} = base, link = linkOf(d); if (!link || Date.now() - (looked[id] || 0) < 60000) return; looked[id] = Date.now();
  try { const m = await askMoxfield(link), was = sameAs(d); if (base.id !== id || base.d !== d || fromMox(m) === was) return;
    if (d.deck.home && fromMox(m) === sameAs(BAKED)) { keep.set('home', null); fresh_(); return arrive(HOME, id); }
    await tables(formatOf(d.deck)); if (base.d !== d) return; const r = readDeckText(moxText(m), db), n = sixty() ? 40 : 60; if ([...r.main.values()].reduce((a, b) => a + b, 0) < n) return; // half a deck is somebody in the middle of an edit
    const made = sixty() ? await shape60(r, listKey(), d.deck.name) : r.commanders.length ? await shape99(r, r.commanders, d.deck.name) : null; if (!made || base.d !== d) return; made.id = id; Object.assign(made.deck, linked(m));
    if (d.deck.home) { keep.set('home', {on: sameAs(BAKED), d: made}); HOME = homeOf(made); } else store.all = store.all.map(x => x.id === id ? made : x);
    arrive(d.deck.home ? HOME : made, id);
  } catch (e) { if (!e.told) console.error(e); } }
// Swaps already made on Moxfield are done. Never pull the deck out from under someone reading a card or a hand.
function arrive(d, id) { rates = {}; const have = mainOf(d), left = (edits[id] || []).map(s => ({...(s.out && have.has(s.out) && {out: s.out}), ...(s.in && (sixty() || !have.has(s.in)) && {in: s.in})})).filter(s => s.out || s.in); if (left.length) edits[id] = left; else delete edits[id]; keep.set('edits', edits);
  if (over || busy || slot !== null || hand.length || !['intro', 'edit'].includes(view)) { $('sub').textContent += ', changed on Moxfield. Open it again to see'; return; } const editing = view === 'edit'; open(d, id); $('sub').textContent += ', updated from Moxfield'; if (editing) editor(); }
document.addEventListener('visibilitychange', () => { if (!document.hidden && base) follow(); }); // back from Moxfield
const credit = d => linkOf(d) ? `<p>List: <a href="${esc(pageOf(d))}">${esc(d.deck.page || d.deck.name)} on Moxfield</a>${d.deck.by ? ` by ${esc(d.deck.by)}` : ''}${d.deck.updated ? `, changed ${esc(d.deck.updated)}` : ''}. This page follows it.</p>` : '';
