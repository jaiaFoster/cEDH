// The site's one way out to Moxfield. They allow one request a second and ask that the key stays
// secret, so every request waits its turn here and the key is read from the server's settings only.
import { rateLimit } from "express-rate-limit";
const fail = (message, status) => Object.assign(new Error(message), { status });
const GAP = 1200;
const LONGEST_WAIT = 10000;
const KEEP = 60000;
const FRESH = 5000; // someone tapped Refresh or came back from Moxfield: only a copy this new will do
const BUSY = "Moxfield is busy. Try again in a minute, or paste the exported list.";
let next = 0;
export async function moxfieldTurn(gap = GAP) {
  const at = Math.max(Date.now(), next);
  if (at - Date.now() > LONGEST_WAIT) throw fail(BUSY, 503);
  next = at + gap;
  await new Promise((r) => setTimeout(r, at - Date.now()));
}
export const moxfieldPause = (ms = 60000) => {
  next = Math.max(next, Date.now() + ms);
};
const board = (x) =>
  Object.values(x?.cards || {})
    .filter((e) => typeof e?.card?.name === "string" && Number.isInteger(e.quantity) && e.quantity > 0)
    .map((e) => [e.card.name.slice(0, 200), e.quantity]);
// Only what the deck map needs
export function deckFrom(d, id) {
  const main = board(d?.boards?.mainboard);
  if (!main.length) throw fail("That Moxfield deck has no cards the map can read.", 422);
  return {
    id,
    url: "https://moxfield.com/decks/" + id,
    name: String(d.name || "Moxfield deck").slice(0, 100),
    author: String(d.createdByUser?.userName || "").slice(0, 60),
    format: String(d.format || "").slice(0, 40),
    updated: String(d.lastUpdatedAtUtc || "").slice(0, 40),
    primer: !!d.hasPrimer,
    commanders: board(d.boards.commanders).map(([n]) => n),
    main,
    side: board(d.boards.sideboard),
  };
}
// Pasting into a settings box can add quotes, a label or a line break. Moxfield's keys are three parts with single spaces.
export const tidyKey = (x) =>
  String(x || "").replace(/[\s\u00a0\u200b]+/g, " ").trim().replace(/^user-agent:\s*/i, "").replace(/^["'`]+|["'`.]+$/g, "").trim();
const looksRight = (key) => /^\S+; \S+ \S+$/.test(key);
async function read(id, { fetcher = fetch, key: saved = process.env.MOXFIELD_USER_AGENT, gap }) {
  const key = tidyKey(saved);
  if (!key) throw fail("Moxfield links are not switched on yet. Paste the exported list instead.", 503);
  await moxfieldTurn(gap);
  let r, body;
  try {
    r = await fetcher("https://api2.moxfield.com/v3/decks/all/" + encodeURIComponent(id), {
      headers: { "User-Agent": key, Accept: "application/json" },
      redirect: "error",
      signal: AbortSignal.timeout(10000),
    });
    if (r.ok) body = await r.json();
  } catch {
    // The original error is dropped on purpose: it could carry the request's headers.
    throw fail("Could not reach Moxfield. Try again, or paste the exported list.", 502);
  }
  if (r.status === 404) throw fail("Moxfield has no public deck at that link.", 404);
  if (r.status === 429) {
    moxfieldPause();
    throw fail(BUSY, 503);
  }
  if (!r.ok)
    throw fail(
      `Moxfield refused the request (${r.status}${looksRight(key) ? "" : ", and the site's saved key is not in the form Moxfield sent"}). Paste the exported list instead.`,
      502,
    );
  return deckFrom(body, id);
}
export function installMoxfieldRoutes(app, options = {}) {
  const seen = new Map();
  const limit = rateLimit({ windowMs: 10 * 60000, limit: 40, standardHeaders: "draft-8", legacyHeaders: false });
  app.get("/api/cloud/moxfield/:id", limit, async (req, res) => {
    const { id } = req.params;
    if (!/^[A-Za-z0-9_-]{6,100}$/.test(id)) throw fail("That is not a Moxfield deck link.", 400);
    const now = Date.now();
    let entry = seen.get(id);
    if (!entry || now - entry.at > (req.query.now ? FRESH : KEEP)) {
      entry = { at: now, deck: read(id, options) };
      entry.deck.catch(() => {});
      seen.delete(id);
      seen.set(id, entry);
      if (seen.size > 200) seen.delete(seen.keys().next().value);
    }
    res.json(await entry.deck);
  });
}
