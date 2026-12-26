import test from "node:test";
import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { gunzipSync } from "node:zlib";
if (!process.env.DATABASE_URL)
  throw Error("Real disposable PostgreSQL required");
process.env.DATABASE_SCHEMA = "test_cloud_" + randomUUID().replaceAll("-", "");
process.env.ADMIN_PASSWORD = "cloud test password";
const { pool, q, migrate } = await import("../db.mjs");
const { createApp } = await import("../app.mjs");
test("deck shape page is served at /cloud within the site's CSP", async () => {
  await migrate();
  const server = createApp().listen(0, "127.0.0.1");
  await new Promise((r) => server.on("listening", r));
  const base = "http://127.0.0.1:" + server.address().port;
  try {
    const page = await fetch(base + "/cloud");
    assert.equal(page.status, 200);
    const html = await page.text();
    assert.match(html, /<h1 id="name">Deck shape<\/h1>/);
    assert.doesNotMatch(html, /<script>|<style|\sstyle=|\son\w+=/);
    for (const [, path] of html.matchAll(/(?:src|href)="(\/cloud\/[^"]+)"/g))
      assert.equal((await fetch(base + path)).status, 200, path);
    // Card images come from Scryfall, so the site's policy must keep allowing that host.
    const js = await (await fetch(base + "/cloud/deck.js")).text();
    assert.match(js, /https:\/\/cards\.scryfall\.io\/normal\//);
    assert.match(
      page.headers.get("content-security-policy"),
      /img-src[^;]*https:\/\/cards\.scryfall\.io/,
    );
    // The deck menu and import read these with fetch(), so they must arrive byte for byte.
    const menu = [...js.matchAll(/"slug":\s*"([a-z0-9-]+)"/g)].map((m) => m[1]);
    assert.ok(menu.length >= 10);
    for (const slug of menu) {
      const d = await (await fetch(base + `/cloud/data/decks/${slug}.json`)).json();
      if (d.deck.format) {
        const side = d.cards.filter((c) => c.side).length;
        assert.ok(d.cards.length - side >= 60 && side <= 15, slug);
      } else assert.equal(d.cards.length + d.deck.commanders.length, 100, slug);
    }
    for (const f of ["modern-", "legacy-"]) assert.ok(menu.some((slug) => slug.startsWith(f)), f);
    for (const f of ["cards", "combos", "modern/cards", "modern/combos", "legacy/cards", "legacy/combos", "scores", "modern/scores", "legacy/scores", "modern/stats", "legacy/stats"]) {
      const zip = await fetch(base + `/cloud/data/${f}.json.gz`);
      assert.equal(zip.headers.get("content-encoding"), null);
      JSON.parse(gunzipSync(Buffer.from(await zip.arrayBuffer())));
    }
    for (const f of ["", "modern/", "legacy/"])
      assert.equal((await fetch(base + `/cloud/data/${f}lists/_all.bin`)).status, 200);
    // Card notes and mulligan ratings
    const send = (body, headers = {}) =>
      fetch(base + "/api/cloud/feedback", {
        method: "POST",
        headers: { "Content-Type": "application/json", ...headers },
        body: JSON.stringify(body),
      });
    const note = {
      id: randomUUID(),
      kind: "note",
      detail: { card: "Tinder Wall", text: "Fast mana, not a dork", packages: ["Fast mana"], deck: "Creature Factory" },
    };
    assert.equal((await send(note)).status, 201);
    assert.equal((await send(note)).status, 201, "a resend is harmless");
    const rating = {
      id: randomUUID(),
      kind: "mulligan",
      detail: { deck: "Creature Factory", commanders: ["Tymna the Weaver"], step: "1st 7", hand: ["Island"], bottom: [], guess: { call: "ship" }, right: false, why: "It missed the Tithe" },
    };
    assert.equal((await send(rating)).status, 201);
    for (const bad of [
      {},
      { ...note, id: "1" },
      { ...note, id: randomUUID(), kind: "constructor" },
      { ...note, id: randomUUID(), detail: { ...note.detail, text: "x".repeat(2001) } },
      { ...note, id: randomUUID(), detail: { ...note.detail, extra: "x".repeat(13000) } },
      { ...rating, id: randomUUID(), detail: { ...rating.detail, right: null } },
    ])
      assert.equal((await send(bad)).status, 400);
    assert.equal((await send({ ...note, id: randomUUID() }, { Origin: "https://example.com" })).status, 403);
    assert.equal((await fetch(base + "/api/admin/cloud-feedback")).status, 401);
    const login = await fetch(base + "/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password: process.env.ADMIN_PASSWORD }),
    });
    const cookie = login.headers.get("set-cookie").split(";")[0];
    const seen = await (await fetch(base + "/api/admin/cloud-feedback", { headers: { cookie } })).json();
    assert.deepEqual(seen.entries.map((e) => [e.id, e.detail]), [[rating.id, rating.detail], [note.id, note.detail]]);
    const signed = { cookie, "X-CSRF-Token": (await login.json()).csrf, "Content-Type": "application/json" };
    assert.equal((await send({ ...note, id: randomUUID() }, signed)).status, 201);
    // The read key opens the feedback list and nothing else
    const read = (key, path = "/api/cloud/feedback") => fetch(base + path, { headers: key ? { Authorization: "Bearer " + key } : {} });
    assert.equal((await read()).status, 401);
    assert.equal((await fetch(base + "/api/admin/cloud-key", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" })).status, 401);
    const makeKey = async () => (await (await fetch(base + "/api/admin/cloud-key", { method: "POST", headers: signed, body: "{}" })).json()).key;
    const old = await makeKey(), key = await makeKey();
    assert.equal((await read(old)).status, 401, "a new key replaces the old one");
    assert.equal((await read(key)).status, 200);
    for (const path of ["/api/admin/cloud-feedback", "/api/admin/dashboard", "/api/admin/export"]) assert.equal((await read(key, path)).status, 401);
    // Entries from the administrator's own device are marked, and nobody else can claim that
    const list = await fetch(base + "/api/admin/cloud-feedback", { headers: { cookie } });
    const device = list.headers.get("set-cookie").split(";")[0], mine = randomUUID(), fake = randomUUID();
    await send({ ...note, id: mine }, { cookie: device });
    await send({ ...note, id: fake, from_owner: true }, { cookie: "cd_cloud_owner=1" });
    const who = async () => Object.fromEntries((await (await read(key)).json()).entries.map((e) => [e.id, e.from_owner]));
    let by = await who();
    assert.deepEqual([by[mine], by[fake], by[note.id]], [true, false, false]);
    assert.equal((await fetch(base + `/api/admin/cloud-feedback/${note.id}/owner`, { method: "PUT", headers: { "Content-Type": "application/json", cookie: device }, body: '{"mine":true}' })).status, 401);
    assert.equal((await fetch(base + `/api/admin/cloud-feedback/${note.id}/owner`, { method: "PUT", headers: signed, body: '{"mine":true}' })).status, 200);
    by = await who();
    assert.equal(by[note.id], true);
    await fetch(base + "/api/admin/cloud-key", { method: "DELETE", headers: signed, body: "{}" });
    assert.equal((await read(key)).status, 401);
    const home = await (await fetch(base + "/")).text();
    assert.match(home, /Commander Doubles/);
  } finally {
    await new Promise((r) => server.close(r));
    await q('DROP SCHEMA "' + process.env.DATABASE_SCHEMA + '" CASCADE');
    await pool.end();
  }
});
