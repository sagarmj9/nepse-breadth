// Login for the site. Every page and data file needs the password; BREADTH_OPEN can open the NEPSE Breadth page to everyone.
import { DurableObject } from "cloudflare:workers";
import { loginPage } from "./login.js";

const BREADTH_OPEN = false; // true = anyone can see the NEPSE Breadth page; the rest stays locked
const HOME = BREADTH_OPEN ? "/breadth.html" : "/login"; // where a visitor without a login lands
// Exactly what the Breadth page loads, for when it is open. Everything not matched here is locked, so a new page or file starts locked.
const PUBLIC = /^\/(breadth\.html|sync\.js|vendor\/lightweight-charts\.standalone\.production\.js|styles\/(site\.css|shell\.js|market-read\.js|breadth-charts\.js|fonts\/[\w.-]+)|data\/(breadth\.csv|breadth_chart\.json|stocks\.json|scans\/(index|\d{4}-\d\d-\d\d)\.json))$/;

const DAYS = 180;              // how long a device stays logged in
const MIN_PASSWORD = 12;
const MAX_BODY = 12 * 1024 * 1024;
const enc = new TextEncoder();

const b64 = (buf) => btoa(String.fromCharCode(...new Uint8Array(buf))).replaceAll("+", "-").replaceAll("/", "_").replaceAll("=", "");
async function sign(secret, text) {
  const key = await crypto.subtle.importKey("raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return crypto.subtle.sign("HMAC", key, enc.encode(text));
}
// comparing two signatures instead of the texts gives equal lengths and no timing hint
async function same(secret, a, b) {
  return crypto.subtle.timingSafeEqual(await sign(secret, a), await sign(secret, b));
}
// The key comes from the password, so changing the password logs every device out.
const newSession = async (password) => {
  const until = String(Date.now() + DAYS * 864e5);
  return until + "." + b64(await sign("session:" + password, until));
};
async function loggedIn(request, password) {
  const m = /(?:^|;\s*)__Host-s=(\d+)\.([\w-]+)/.exec(request.headers.get("Cookie") || "");
  if (!m || Number(m[1]) < Date.now()) return false;
  return same("session:" + password, b64(await sign("session:" + password, m[1])), m[2]);
}

const json = (data, status = 200) => Response.json(data, { status, headers: { "Cache-Control": "no-store" } });
const page = (html, status = 200) => new Response(html, { status, headers: {
  "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store", "X-Frame-Options": "DENY", "X-Robots-Tag": "noindex",
  "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
} });
// Always an address on this site, whatever ?next= says.
function backTo(url, next) {
  try { const to = new URL(next || "/", url.origin); if (to.origin === url.origin && to.pathname !== "/login") return url.origin + to.pathname + to.search; } catch {}
  return url.origin + "/";
}
const cookies = (session, age) => [
  `__Host-s=${session}; Path=/; Max-Age=${age}; HttpOnly; Secure; SameSite=Lax`,
  `in=${age ? 1 : ""}; Path=/; Max-Age=${age}; Secure; SameSite=Lax`, // only tells sync.js that a login exists; proves nothing
];
function redirect(to, set = []) {
  const headers = new Headers({ Location: to, "Cache-Control": "no-store" });
  set.forEach((c) => headers.append("Set-Cookie", c));
  return new Response(null, { status: 303, headers });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url), path = url.pathname;
    const store = () => env.STORE.get(env.STORE.idFromName("sagar"));
    const password = env.LOGIN_PASSWORD || "";
    const ready = password.length >= MIN_PASSWORD;

    if (request.method === "POST" && request.headers.get("Origin") !== url.origin) return json({ error: "Wrong origin" }, 403);

    if (path === "/login") {
      const next = url.searchParams.get("next");
      if (!ready) return page(loginPage({ breadth: BREADTH_OPEN, message: `Not set up yet: add LOGIN_PASSWORD (at least ${MIN_PASSWORD} characters) in Cloudflare.`, closed: true }), 503);
      if (request.method !== "POST") return page(loginPage({ breadth: BREADTH_OPEN, next }));
      const ip = request.headers.get("CF-Connecting-IP") || "?";
      if (!(await store().mayTry(ip))) return page(loginPage({ breadth: BREADTH_OPEN, next, message: "Too many wrong tries. Wait 15 minutes, then try again." }), 429);
      const typed = String((await request.formData()).get("password") || "");
      if (!(await same("login", typed, password))) return page(loginPage({ breadth: BREADTH_OPEN, next, message: "Wrong password. Try again." }), 401);
      await store().clearTries(ip);
      return redirect(backTo(url, next), cookies(await newSession(password), DAYS * 86400));
    }
    if (path === "/logout" && request.method === "POST") return redirect(url.origin + HOME, cookies("", 0));

    const open = BREADTH_OPEN && PUBLIC.test(path);
    if (BREADTH_OPEN && path === "/" && !(ready && (await loggedIn(request, password)))) return redirect(url.origin + HOME); // the front page (Overview) is private
    if (!open && !(ready && (await loggedIn(request, password)))) {
      const wantsPage = request.method === "GET" && (request.headers.get("Accept") || "").includes("text/html");
      return wantsPage ? redirect(url.origin + "/login?next=" + encodeURIComponent(path + url.search)) : json({ error: "Log in first" }, 401);
    }

    if (path === "/api/sync" && request.method === "POST") {
      const text = await request.text();
      if (text.length > MAX_BODY) return json({ error: "Too much data" }, 413);
      let body; try { body = JSON.parse(text); } catch { return json({ error: "Bad data" }, 400); }
      const ok = body && Number.isInteger(body.since) && Array.isArray(body.changes) && body.changes.every((c) =>
        c && typeof c.k === "string" && c.k && c.k.length <= 200 && (c.v === null || typeof c.v === "string") && Number.isInteger(c.base));
      if (!ok) return json({ error: "Bad data" }, 400);
      if (body.changes.some((c) => c.v && enc.encode(c.v).length > 1.9e6)) return json({ error: "One item is too big to save online" }, 413);
      return json(await store().sync(body.since, body.changes));
    }
    if (path === "/api/backups" && request.method === "GET") {
      const id = url.searchParams.get("id");
      return json(id ? await store().backup(Number(id)) : await store().backups());
    }
    if (path.startsWith("/api/")) return json({ error: "Not found" }, 404);

    if (request.method !== "GET" && request.method !== "HEAD") return json({ error: "Not allowed" }, 405);
    if (path === "/kr") return redirect(url.origin + "/kr/");
    if (path.endsWith("/")) url.pathname += "index.html";
    const file = await env.ASSETS.fetch(new Request(url, request));
    const res = new Response(file.body, file);
    res.headers.set("X-Content-Type-Options", "nosniff");
    res.headers.set("X-Frame-Options", "SAMEORIGIN"); // the chart page shows itself in frames for its layouts
    res.headers.set("Referrer-Policy", "same-origin");
    if (!open) { res.headers.set("Cache-Control", "private, no-cache"); res.headers.set("X-Robots-Tag", "noindex"); }
    return res;
  },
};

// Things Sagar makes by hand: never overwritten silently, and a copy from the start of each day is kept.
const precious = (k) => /^(sagar_journal_v1|(kr)?sp_screens|sp_screens_kr|(kr)?chart_(wl|draw|lines|flags|lays|tpl|scr2))$/.test(k);
const KEEP = 60; // backups for each item

export class Store extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.sql = ctx.storage.sql;
    this.sql.exec(`CREATE TABLE IF NOT EXISTS items (k TEXT PRIMARY KEY, v TEXT, rev INTEGER NOT NULL);
      CREATE TABLE IF NOT EXISTS backups (id INTEGER PRIMARY KEY AUTOINCREMENT, k TEXT NOT NULL, day TEXT NOT NULL, at INTEGER NOT NULL, v TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS tries (ip TEXT NOT NULL, at INTEGER NOT NULL);`);
  }

  // Counts the try before the password is checked, so parallel guesses can't slip through.
  mayTry(ip) {
    const now = Date.now();
    this.sql.exec("DELETE FROM tries WHERE at < ?", now - 36e5);
    const mine = this.sql.exec("SELECT COUNT(*) n FROM tries WHERE ip = ? AND at > ?", ip, now - 9e5).one().n;
    const all = this.sql.exec("SELECT COUNT(*) n FROM tries").one().n;
    if (mine >= 8 || all >= 100) return false;
    this.sql.exec("INSERT INTO tries VALUES (?, ?)", ip, now);
    return true;
  }
  clearTries(ip) { this.sql.exec("DELETE FROM tries WHERE ip = ?", ip); }

  keep(k, v, always) {
    if (v == null || !precious(k)) return;
    const day = new Date(Date.now() + 9 * 36e5).toISOString().slice(0, 10); // Korea date
    if (!always && this.sql.exec("SELECT 1 FROM backups WHERE k = ? AND day = ? LIMIT 1", k, day).toArray().length) return;
    this.sql.exec("INSERT INTO backups (k, day, at, v) VALUES (?, ?, ?, ?)", k, day, Date.now(), v);
    this.sql.exec("DELETE FROM backups WHERE k = ? AND id NOT IN (SELECT id FROM backups WHERE k = ? ORDER BY id DESC LIMIT ?)", k, k, KEEP);
  }

  // since = newest revision the device has seen; base = revision of that item the device last had (0 = never)
  sync(since, changes) {
    return this.ctx.storage.transactionSync(() => {
      let rev = this.sql.exec("SELECT COALESCE(MAX(rev), 0) r FROM items").one().r;
      const saved = [], conflicts = [], theirs = [], sent = new Set();
      for (const c of changes) {
        if (c.lost) { this.keep(c.k, c.v, true); continue; } // the version the person chose not to keep
        sent.add(c.k);
        const cur = this.sql.exec("SELECT v, rev FROM items WHERE k = ?", c.k).toArray()[0];
        if (cur && cur.v === c.v) { saved.push({ k: c.k, rev: cur.rev }); continue; }
        if (cur && cur.rev !== c.base) {
          if (precious(c.k)) { conflicts.push({ k: c.k, v: cur.v, rev: cur.rev }); continue; }
          if (!c.base) { theirs.push({ k: c.k, v: cur.v, rev: cur.rev }); continue; } // a new device takes the saved look
        }
        if (cur) this.keep(c.k, cur.v, !!c.chosen);
        this.sql.exec("INSERT INTO items VALUES (?, ?, ?) ON CONFLICT (k) DO UPDATE SET v = excluded.v, rev = excluded.rev", c.k, c.v, ++rev);
        saved.push({ k: c.k, rev });
      }
      const newer = this.sql.exec("SELECT k, v, rev FROM items WHERE rev > ?", since).toArray().filter((x) => !sent.has(x.k));
      return { rev, saved, conflicts, items: [...theirs, ...newer] };
    });
  }

  backups() { return this.sql.exec("SELECT id, k, at, LENGTH(v) size FROM backups ORDER BY id DESC").toArray(); }
  backup(id) { return this.sql.exec("SELECT k, at, v FROM backups WHERE id = ?", id).toArray()[0] || null; }
}
