/* Saves what this browser keeps (journal, watchlists, drawings, layouts, settings) online, so every device shows the same.
   Runs first on every page of the private site and only when logged in. build.mjs adds it; the pages don't know about it.
   MARK remembers, for each item, the online revision and a fingerprint of the value this device last had in common with it. */
(function () {
  "use strict";
  if (window !== window.top) return; // extra charts are frames; the page around them does the saving
  const MARK = "__sync", SKIP = new Set([MARK, "theme", "side"]); // colours and menu size stay per device
  const loggedIn = /(?:^|;\s*)in=1/.test(document.cookie);
  const NAMES = { sagar_journal_v1: "journal", wl: "watchlists", draw: "drawings", lines: "chart lines", flags: "stock flags", lays: "chart layouts", tpl: "chart templates", scr2: "screener", sp_screens: "saved screens", sp_screens_kr: "Korea saved screens" };
  const nameOf = (k) => NAMES[k] || (k.startsWith("krchart_") ? "Korea " : "") + (NAMES[k.replace(/^(kr)?chart_/, "")] || "settings");

  const get = Storage.prototype.getItem.bind(localStorage), rawSet = Storage.prototype.setItem, rawDel = Storage.prototype.removeItem;
  const set = (k, v) => (v === null ? rawDel.call(localStorage, k) : rawSet.call(localStorage, k, v));
  function print(s) { // 53-bit fingerprint (cyrb53)
    let a = 0xdeadbeef, b = 0x41c6ce57;
    for (let i = 0; i < s.length; i++) { const c = s.charCodeAt(i); a = Math.imul(a ^ c, 2654435761); b = Math.imul(b ^ c, 1597334677); }
    a = Math.imul(a ^ (a >>> 16), 2246822507) ^ Math.imul(b ^ (b >>> 13), 3266489909);
    b = Math.imul(b ^ (b >>> 16), 2246822507) ^ Math.imul(a ^ (a >>> 13), 3266489909);
    return (4294967296 * (2097151 & b) + (a >>> 0)).toString(36);
  }
  const mark = () => { try { const m = JSON.parse(get(MARK)); if (m && m.k) return m; } catch (e) {} return { rev: 0, k: {} }; };
  const mine = () => Object.keys(localStorage).filter((k) => !SKIP.has(k));
  function changes(m) {
    const out = [];
    mine().forEach((k) => { const v = get(k), o = m.k[k]; if (!o || o[1] !== print(v)) out.push({ k, v, base: o ? o[0] : 0 }); });
    Object.keys(m.k).forEach((k) => { if (m.k[k][1] !== null && get(k) === null) out.push({ k, v: null, base: m.k[k][0] }); });
    return out;
  }
  const note = (m, k, v, rev) => { m.k[k] = [rev, v === null ? null : print(v)]; };

  let touched = false, frozen = false, asking = false, timer = 0, first = null;
  ["pointerdown", "keydown"].forEach((t) => addEventListener(t, () => { touched = true; }, { capture: true, passive: true }));

  // Put online values on this device, then reload so the page shows them. The old page may not write in between.
  function take(items, rev) {
    const m = mark();
    frozen = true;
    try { items.forEach((x) => { set(x.k, x.v); note(m, x.k, x.v, x.rev); }); }
    catch (e) { frozen = false; bar("This browser has no room for your online data.", []); return; }
    if (rev) m.rev = rev;
    set(MARK, JSON.stringify(m));
    location.reload();
  }

  async function post(body, keepalive) {
    const r = await fetch("/api/sync", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), keepalive: !!keepalive });
    if (r.status === 401) throw new Error("login");
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || "error " + r.status);
    return r.json();
  }

  // One at a time, also across tabs, or two tabs would look like two devices.
  const alone = (fn) => (navigator.locks ? navigator.locks.request("site-sync", fn) : fn());
  function sync() { return alone(run).catch(failed); }
  async function run() {
    if (frozen || asking) return;
    const m0 = mark(), start = first; first = null;
    const sent = start || changes(m0);
    const res = await post({ since: m0.rev, changes: sent });
    if (frozen) return;
    const m = mark(), value = new Map(sent.map((c) => [c.k, c.v]));
    res.saved.forEach((s) => note(m, s.k, value.get(s.k), s.rev));
    const newer = res.items.filter((x) => !(m.k[x.k] && m.k[x.k][0] >= x.rev));
    if (!newer.length && !res.conflicts.length) m.rev = res.rev;
    set(MARK, JSON.stringify(m));
    window.dispatchEvent(new CustomEvent("site-saved"));
    if (res.conflicts.length) return ask(res.conflicts, newer);
    if (!newer.length) { bar(null); return; }
    if (start && !touched) return take(newer, res.rev); // page just opened: show the newest at once
    bar("Newer data from your other device is ready.", [["Show it", () => take(newer)]]);
  }
  function failed(e) {
    if (e.message === "login") bar("You are logged out, so changes stay on this device only.", [["Log in", () => { location.href = "/login?next=" + encodeURIComponent(location.pathname + location.search); }]]);
    else if (e instanceof TypeError) { clearTimeout(timer); timer = setTimeout(sync, 30000); } // offline: try again
    else bar("Not saved online: " + e.message + ". Your data is safe on this device.", [["Try again", sync]]);
  }

  // The same item changed here and on another device: only the person knows which one is right.
  function ask(conflicts, newer) {
    asking = true;
    const what = [...new Set(conflicts.map((c) => nameOf(c.k)))].join(", ");
    bar("Your " + what + " changed on this device and on another one. Which should stay? The other version is kept under My data.", [
      ["This device", () => keep(true)], ["Other device", () => keep(false)]]);
    function keep(here) {
      return alone(async () => {
        const list = conflicts.map((c) => (here ? { k: c.k, v: get(c.k), base: c.rev, chosen: true } : { k: c.k, v: get(c.k), base: 0, lost: true }));
        const res = await post({ since: mark().rev, changes: list });
        asking = false;
        if (!here) return take(conflicts.concat(newer));
        const m = mark(); res.saved.forEach((s) => note(m, s.k, list.find((c) => c.k === s.k).v, s.rev)); set(MARK, JSON.stringify(m));
        bar(null); later(0);
      }).catch((e) => { asking = false; failed(e); });
    }
  }

  function bar(text, buttons) {
    let b = document.getElementById("sync-bar");
    if (b) b.remove();
    if (!text) return;
    if (!document.body) return addEventListener("DOMContentLoaded", () => bar(text, buttons), { once: true });
    b = document.createElement("div"); b.id = "sync-bar"; b.setAttribute("role", "status");
    b.style.cssText = "position:fixed;left:50%;transform:translateX(-50%);bottom:76px;z-index:9999;box-sizing:border-box;width:max-content;max-width:min(560px,calc(100vw - 24px));display:flex;flex-wrap:wrap;gap:8px 10px;align-items:center;padding:12px 14px;border-radius:10px;background:#122A3F;color:#fff;font:15px/1.4 system-ui,sans-serif;box-shadow:0 6px 24px rgba(0,0,0,.35)";
    const s = document.createElement("span"); s.textContent = text; s.style.flex = "1 1 220px"; b.append(s);
    buttons.forEach(([label, fn]) => { const x = document.createElement("button"); x.type = "button"; x.textContent = label;
      x.style.cssText = "font:600 14px system-ui,sans-serif;padding:8px 12px;border:0;border-radius:7px;background:#fff;color:#122A3F;cursor:pointer"; x.onclick = fn; b.append(x); });
    document.body.append(b);
  }

  function later(ms) { clearTimeout(timer); timer = setTimeout(sync, ms == null ? 1200 : ms); }

  // My data / Log out (or Log in) at the end of the side menu
  document.addEventListener("DOMContentLoaded", () => {
    const end = document.querySelector("#side .side-end"); if (!end) return;
    const row = document.createElement("div"); row.style.cssText = "display:flex;flex-wrap:wrap;gap:4px 14px;padding:4px 9px";
    const css = "background:none;border:0;padding:4px 0;color:#C7D5E4;text-decoration:underline;cursor:pointer";
    const a = document.createElement("a"); a.style.cssText = css;
    if (loggedIn) {
      a.href = "/mydata.html"; a.textContent = "My data";
      const f = document.createElement("form"); f.method = "post"; f.action = "/logout"; f.style.margin = "0";
      const b = document.createElement("button"); b.textContent = "Log out"; b.style.cssText = css; f.append(b); row.append(a, f);
    } else { a.href = "/login?next=" + encodeURIComponent(location.pathname); a.textContent = "Log in"; row.append(a); }
    end.append(row);
  });
  if (!loggedIn) return;

  Storage.prototype.setItem = function (k, v) { if (this !== localStorage) return rawSet.call(this, k, v); if (frozen) return; rawSet.call(this, k, v); if (!SKIP.has(String(k))) later(); };
  Storage.prototype.removeItem = function (k) { if (this !== localStorage) return rawDel.call(this, k); if (frozen) return; rawDel.call(this, k); if (!SKIP.has(String(k))) later(); };
  addEventListener("storage", (e) => { if (e.key && !SKIP.has(e.key)) later(); }); // the frames of a chart layout
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") return later(0); // back from another device?
    if (frozen || asking) return;
    clearTimeout(timer); const m = mark(), c = changes(m); // leaving: send what is waiting (browsers allow 64 KB here; the rest goes next time)
    if (c.length) alone(async () => { const res = await post({ since: m.rev, changes: c }, JSON.stringify(c).length < 60000); const n = mark(); res.saved.forEach((s) => note(n, s.k, c.find((x) => x.k === s.k).v, s.rev)); set(MARK, JSON.stringify(n)); }).catch(() => {});
  });
  addEventListener("online", () => later(0));

  first = changes(mark()); // before the page's own scripts write anything
  sync();
})();
