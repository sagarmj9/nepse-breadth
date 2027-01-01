const esc = (s) => String(s).replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";");

export function loginPage({ next, message, closed, breadth }) {
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Log in · NEPSE Breadth</title><style>
:root { color-scheme: light dark; --bg: #eef5fb; --card: #fff; --ink: #0f2a43; --dim: #55708a; --line: #c3d6e6; --bad: #c0313f; }
@media (prefers-color-scheme: dark) { :root { --bg: #0f0f0f; --card: #1a1a1a; --ink: #eee; --dim: #a3a3a3; --line: #3a3a3a; --bad: #ff7a85; } }
body { margin: 0; min-height: 100vh; display: grid; place-items: center; background: var(--bg); color: var(--ink); font: 16px/1.5 system-ui, sans-serif; }
main { width: min(360px, calc(100vw - 32px)); box-sizing: border-box; background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 28px; }
h1 { font: 600 26px/1.2 Georgia, serif; margin: 0 0 6px; } p { margin: 0 0 18px; color: var(--dim); } .bad { color: var(--bad); }
label { display: block; font-weight: 600; margin-bottom: 6px; }
input { width: 100%; box-sizing: border-box; font: inherit; padding: 11px 12px; border: 1px solid var(--line); border-radius: 8px; background: var(--bg); color: var(--ink); }
button { width: 100%; margin: 14px 0; font: inherit; font-weight: 600; padding: 11px; border: 0; border-radius: 8px; background: #1272ad; color: #fff; cursor: pointer; }
a { color: inherit; } :focus-visible { outline: 3px solid #5bb4ea; outline-offset: 2px; }
</style></head><body><main><h1>Log in</h1>
<p${message ? ' class="bad" role="alert"' : ""}>${esc(message || "This site is private.")}</p>
${closed ? "" : `<form method="post" action="/login${next ? "?next=" + esc(encodeURIComponent(next)) : ""}">
<input type="text" name="username" value="sagar" autocomplete="username" hidden>
<label for="p">Password</label><input id="p" name="password" type="password" autocomplete="current-password" required autofocus>
<button>Log in</button></form>`}
${breadth ? '<a href="/breadth.html">Back to the Breadth page</a>' : ""}</main></body></html>`;
}
