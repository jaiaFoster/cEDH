import test from "node:test";
import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
if (!process.env.DATABASE_URL)
  throw Error("Real disposable PostgreSQL required");
process.env.DATABASE_SCHEMA = "test_cloud_" + randomUUID().replaceAll("-", "");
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
    assert.match(html, /<h1>Creature Factory<\/h1>/);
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
    const home = await (await fetch(base + "/")).text();
    assert.match(home, /Commander Doubles/);
  } finally {
    await new Promise((r) => server.close(r));
    await q('DROP SCHEMA "' + process.env.DATABASE_SCHEMA + '" CASCADE');
    await pool.end();
  }
});
