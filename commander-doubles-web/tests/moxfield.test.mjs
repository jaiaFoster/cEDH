import test from "node:test";
import assert from "node:assert/strict";
import express from "express";
import { installMoxfieldRoutes, moxfieldTurn, tidyKey } from "../moxfield.mjs";
const card = (name, quantity = 1) => ({ card: { name }, quantity });
const DECK = {
  name: "Test", format: "commander", hasPrimer: true, lastUpdatedAtUtc: "2026-12-06T16:41:36Z", createdByUser: { userName: "someone" },
  boards: { mainboard: { cards: { a: card("Sol Ring"), b: card("Island", 98), c: { card: {}, quantity: 1 } } }, commanders: { cards: { d: card("Kinnan, Bonder Prodigy") } }, maybeboard: { cards: { e: card("Black Lotus") } } },
};
async function site(options, run) {
  const app = express();
  installMoxfieldRoutes(app, options);
  app.use((e, req, res, next) => res.status(e.status || 500).json({ error: e.message }));
  const server = app.listen(0, "127.0.0.1");
  await new Promise((r) => server.on("listening", r));
  try {
    await run(async (id) => {
      const r = await fetch(`http://127.0.0.1:${server.address().port}/api/cloud/moxfield/${id}`);
      return [r.status, await r.json(), JSON.stringify([...r.headers])];
    });
  } finally {
    await new Promise((r) => server.close(r));
  }
}
const KEY = "Secret; agent value";
test("a key pasted with quotes, a label or a line break still works", () => {
  for (const x of [KEY, ` "${KEY}"\n`, "Secret; agent\nvalue", "User-Agent: Secret;  agent\u00a0value", `'${KEY}'`]) assert.equal(tidyKey(x), KEY);
  assert.equal(tidyKey(undefined), "");
});
test("a refusal says whether the saved key looks wrong, never what it is", async () => {
  for (const [key, wrong] of [[KEY, false], ["Secret; agentvalue", true]])
    await site({ fetcher: async () => ({ ok: false, status: 403 }), key, gap: 1 }, async (get) => {
      const [status, body] = await get("abcdef9");
      assert.equal(status, 502);
      assert.match(body.error, /403/);
      assert.equal(/not in the form/.test(body.error), wrong);
      assert.ok(!body.error.includes("agent"));
    });
});
test("a linked deck is read once, trimmed, and the key never leaves the server", async () => {
  const calls = [];
  const fetcher = async (url, o) => (calls.push([url, o.headers["User-Agent"], o.redirect]), { ok: true, status: 200, json: async () => DECK });
  await site({ fetcher, key: KEY, gap: 1 }, async (get) => {
    const all = await Promise.all([get("abcdef1"), get("abcdef1")]);
    assert.deepEqual(calls, [["https://api2.moxfield.com/v3/decks/all/abcdef1", KEY, "error"]]);
    const [status, deck] = all[0];
    assert.equal(status, 200);
    assert.deepEqual([deck.commanders, deck.main, deck.side, deck.author, deck.primer], [["Kinnan, Bonder Prodigy"], [["Sol Ring", 1], ["Island", 98]], [], "someone", true]);
    assert.ok(!JSON.stringify(all).includes(KEY));
    assert.equal((await get("bad!id"))[0], 400);
    assert.equal(calls.length, 1);
  });
});
test("failures are plain, do not leak the key, and a missing key sends nothing", async () => {
  for (const [answer, status] of [[{ ok: false, status: 404 }, 404], [{ ok: false, status: 403 }, 502], [{ ok: true, status: 200, json: async () => ({}) }, 422]])
    await site({ fetcher: async () => answer, key: KEY, gap: 1 }, async (get) => assert.equal((await get("abcdef2"))[0], status));
  await site({ fetcher: async () => { throw Error("bad header " + KEY); }, key: KEY, gap: 1 }, async (get) => {
    const r = await get("abcdef3");
    assert.equal(r[0], 502);
    assert.ok(!JSON.stringify(r).includes(KEY));
  });
  let sent = 0;
  await site({ fetcher: async () => sent++, key: "", gap: 1 }, async (get) => assert.equal((await get("abcdef4"))[0], 503));
  assert.equal(sent, 0);
});
test("requests are spaced over a second apart, and a refusal pauses everything", async () => {
  await moxfieldTurn(); // clears what the tests above left behind
  const at = [];
  await Promise.all([1, 2, 3].map(async () => { await moxfieldTurn(); at.push(Date.now()); }));
  assert.ok(at[1] - at[0] >= 1100 && at[2] - at[1] >= 1100, at.join());
  let sent = 0;
  await site({ fetcher: async () => (sent++, { ok: false, status: 429 }), key: KEY }, async (get) => {
    assert.equal((await get("abcdef5"))[0], 503);
    assert.equal((await get("abcdef6"))[0], 503);
    assert.equal(sent, 1);
  });
});
test("a refresh skips the saved copy, but not one that is seconds old", async (t) => {
  t.mock.timers.enable({ apis: ["Date"], now: Date.now() + 120000 });
  let calls = 0;
  await site({ fetcher: async () => (calls++, { ok: true, status: 200, json: async () => DECK }), key: KEY, gap: 1 }, async (get) => {
    await get("abcdef7");
    await get("abcdef7?now=1");
    assert.equal(calls, 1);
    t.mock.timers.tick(10000);
    await get("abcdef7");
    assert.equal(calls, 1);
    await get("abcdef7?now=1");
    assert.equal(calls, 2);
  });
});
