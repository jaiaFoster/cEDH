// Stores what visitors write on /cloud: notes on cards, and whether a mulligan guess was right.
import { rateLimit } from "express-rate-limit";
const fail = (message, status = 400) =>
  Object.assign(new Error(message), { status });
const MAX_BYTES = 12000;
const MAX_PER_DAY = 3000; // for the whole site, so nobody can fill the database
const text = (x, max) => typeof x === "string" && x.length <= max;
const names = (x, max) =>
  Array.isArray(x) && x.length <= max && x.every((n) => text(n, 200));
const VALID = {
  note: (d) =>
    text(d.card, 200) && d.card.trim() && text(d.text, 2000) && names(d.packages, 12),
  mulligan: (d) =>
    typeof d.right === "boolean" &&
    text(d.why, 2000) &&
    text(d.step, 20) &&
    names(d.hand, 7) &&
    names(d.bottom, 7) &&
    names(d.commanders, 3) &&
    !!d.guess &&
    typeof d.guess === "object",
};
export function installCloudFeedbackRoutes(app, { q, admin }) {
  const limit = rateLimit({
    windowMs: 10 * 60000,
    limit: 60,
    standardHeaders: "draft-8",
    legacyHeaders: false,
  });
  app.post("/api/cloud/feedback", limit, async (req, res) => {
    const { id, kind, detail } = req.body || {};
    if (!/^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(id))
      throw fail("Invalid entry id");
    if (!Object.hasOwn(VALID, kind)) throw fail("Unknown kind of entry");
    if (!detail || typeof detail !== "object" || !VALID[kind](detail))
      throw fail("Entry is incomplete");
    const body = JSON.stringify(detail);
    if (Buffer.byteLength(body) > MAX_BYTES || body.includes("\\u0000"))
      throw fail("Entry is too long");
    const today = await q(
      "SELECT count(*)::int AS n FROM cloud_feedback WHERE created_at>now()-interval '1 day'",
    );
    if (today.rows[0].n >= MAX_PER_DAY)
      throw fail("Too many entries today. Try again tomorrow", 429);
    // A resend after a dropped connection carries the same id and changes nothing.
    await q(
      "INSERT INTO cloud_feedback(id,kind,detail) VALUES($1,$2,$3) ON CONFLICT(id) DO NOTHING",
      [id, kind, body],
    );
    res.status(201).json({ ok: true });
  });
  app.get("/api/admin/cloud-feedback", admin, async (req, res) => {
    const { rows } = await q(
      "SELECT * FROM cloud_feedback ORDER BY created_at DESC,id LIMIT 5000",
    );
    res.json({ entries: rows });
  });
}
