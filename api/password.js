import { Redis } from "@upstash/redis";

const redis = Redis.fromEnv();

const REDIS_KEY = "cs16:server_password";
const REDIS_UPDATED_KEY = "cs16:last_updated";

export default async function handler(req, res) {
  // Handle CORS preflight
  if (req.method === "OPTIONS") {
    return res.status(200).end();
  }

  // ── GET: Return current password ──
  if (req.method === "GET") {
    try {
      const [password, updatedAt] = await Promise.all([
        redis.get(REDIS_KEY),
        redis.get(REDIS_UPDATED_KEY),
      ]);

      return res.status(200).json({
        password: password || "",
        updated_at: updatedAt || null,
      });
    } catch (err) {
      console.error("Redis GET error:", err);
      return res.status(500).json({ error: "Failed to fetch password" });
    }
  }

  // ── POST: Update password (requires API_SECRET) ──
  if (req.method === "POST") {
    const apiSecret = process.env.API_SECRET;
    const authHeader = req.headers["authorization"] || "";
    const providedSecret = authHeader.replace("Bearer ", "");

    if (!apiSecret || providedSecret !== apiSecret) {
      return res.status(401).json({ error: "Unauthorized" });
    }

    const { password } = req.body || {};

    if (password === undefined || password === null) {
      return res.status(400).json({ error: "Missing 'password' field" });
    }

    try {
      const now = new Date().toISOString();
      await Promise.all([
        redis.set(REDIS_KEY, password),
        redis.set(REDIS_UPDATED_KEY, now),
      ]);

      return res.status(200).json({
        success: true,
        password,
        updated_at: now,
      });
    } catch (err) {
      console.error("Redis SET error:", err);
      return res.status(500).json({ error: "Failed to update password" });
    }
  }

  return res.status(405).json({ error: "Method not allowed" });
}
