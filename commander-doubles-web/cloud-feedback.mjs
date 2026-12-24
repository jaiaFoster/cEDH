// Stores what visitors write on /cloud: notes on cards, and whether a mulligan guess was right.
import { createHash, createHmac, randomBytes } from "node:crypto";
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
const digest = (t) => createHash("sha256").update(t).digest("hex");
// Set on a device once the administrator opens the feedback list there. It only labels what that device writes.
const OWNER = "cd_cloud_owner";
const ownerMark = () =>
  createHmac("sha256", process.env.SESSION_SECRET || "local")
    .update("cloud-feedback-owner")
    .digest("hex");
const isOwner = (req) =>
  !!req.admin ||
  (req.headers.cookie || "")
    .split(";")
    .some((c) => digest(c.trim()) === digest(`${OWNER}=${ownerMark()}`));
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
      "INSERT INTO cloud_feedback(id,kind,detail,from_owner) VALUES($1,$2,$3,$4) ON CONFLICT(id) DO NOTHING",
      [id, kind, body, isOwner(req)],
    );
    res.status(201).json({ ok: true });
  });
  const all = async () =>
    (
      await q(
        "SELECT * FROM cloud_feedback ORDER BY created_at DESC,id LIMIT 5000",
      )
    ).rows;
  // Reading with the key: this list and nothing else.
  app.get("/api/cloud/feedback", limit, async (req, res) => {
    const key = /^Bearer (\S+)$/.exec(req.headers.authorization || "")?.[1];
    const ok =
      key &&
      (
        await q("SELECT 1 FROM cloud_reader WHERE token_hash=$1", [digest(key)])
      ).rowCount;
    if (!ok) throw fail("A read key is required", 401);
    res.json({ entries: await all() });
  });
  app.get("/api/admin/cloud-feedback", admin, async (req, res) => {
    const reader = await q("SELECT created_at FROM cloud_reader");
    res.cookie(OWNER, ownerMark(), {
      httpOnly: true,
      secure: process.env.NODE_ENV === "production",
      sameSite: "strict",
      maxAge: 365 * 86400000,
      path: "/api/cloud",
    });
    res.json({
      entries: await all(),
      keyCreated: reader.rows[0]?.created_at || null,
    });
  });
  app.put("/api/admin/cloud-feedback/:id/owner", admin, async (req, res) => {
    if (typeof req.body?.mine !== "boolean") throw fail("Say if it is yours");
    const done = await q(
      "UPDATE cloud_feedback SET from_owner=$2 WHERE id::text=$1",
      [req.params.id, req.body.mine],
    );
    if (!done.rowCount) throw fail("Entry not found", 404);
    res.json({ ok: true });
  });
  // One key at a time, shown once. Only its hash is stored.
  app.post("/api/admin/cloud-key", admin, async (req, res) => {
    const key = "cloud_" + randomBytes(32).toString("base64url");
    await q(
      "INSERT INTO cloud_reader(token_hash) VALUES($1) ON CONFLICT(only_row) DO UPDATE SET token_hash=excluded.token_hash,created_at=now()",
      [digest(key)],
    );
    res.status(201).json({ key });
  });
  app.delete("/api/admin/cloud-key", admin, async (req, res) => {
    await q("DELETE FROM cloud_reader");
    res.json({ ok: true });
  });
}
