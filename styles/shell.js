/* Side menu, phone tab bar and theme for every page except the Chart. Load it as the first thing inside <body>.
   Add a page: put it in MENU below. Pages inside kr/ load it as ../styles/shell.js, which switches the menu to Korea. */
(function () {
  "use strict";
  const root = document.documentElement;
  const kr = document.currentScript.getAttribute("src").startsWith("../");
  let theme = null;
  try { theme = localStorage.getItem("theme"); if (localStorage.getItem("side") === "small") root.dataset.side = "small"; } catch (e) {}
  root.setAttribute("data-theme", theme || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));

  const ICON = {
    breadth: "M4 20V10M9.3 20V4M14.7 20v-8M20 20V7", day: "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4", sectors: "M12 3v9h9A9 9 0 1 1 12 3zM16 3.9A9 9 0 0 1 20.1 8H16z",
    movers: "M7 20V5M3.5 8.5 7 5l3.5 3.5M17 4v15M13.5 15.5 17 19l3.5-3.5",
    scan: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM16.2 16.2 21 21", screener: "M4 5h16l-6.2 7.5V19l-3.6-2v-4.500z", chart: "M7 4v3M7 15v4M4.500 7h5v8h-5zM17 5v4M17 16v3M14.500 9h5v7h-5z",
    journal: "M6 3h13v18H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zM8.500 3v18M12 8h4M12 12h4", minervini: "M3 17l6-6 4 4 8-9M15 6h6v6", oneil: "M4 6c0 9 3 12 7 12s6-3 6-10M17 8h3v5", stages: "M3 19h5v-5h5V9h5V4h3",
    brokers: "M8.500 11a3.500 3.500 0 1 0 0-7 3.500 3.500 0 0 0 0 7zM2.500 20c0-4 2.500-6 6-6s6 2 6 6M16 4.500a3.500 3.500 0 0 1 0 6M18 14.500c2.300.8 3.500 2.700 3.500 5.500",
    money: "M3 6h18v12H3zM12 14.500a2.500 2.500 0 1 0 0-5 2.500 2.500 0 0 0 0 5zM6 9v0M18 15v0", calc: "M5 3h14v18H5zM8.500 7h7M8.500 12h0M12 12h0M15.500 12h0M8.500 16.500h0M12 16.500h0M15.500 16.500h0", more: "M4 7h16M4 12h16M4 17h16", fold: "M14 6l-6 6 6 6",
  };
  const MENU = kr
    ? [["", ["./", "Breadth", "breadth"], ["movers.html", "Top movers", "movers"], ["indices.html", "Indices", "sectors"], ["scan.html", "Scanner", "scan"], ["chart.html", "Chart", "chart"]]]
    : [["Market", ["./", "Breadth", "breadth"], ["today.html", "Day summary", "day"], ["movers.html", "Top movers", "movers"], ["sectors.html", "Sectors", "sectors"], ["brokers.html", "Brokers", "brokers"]],
      ["Find stocks", ["scan.html", "Scanner", "scan"], ["screener.html", "Screener", "screener"], ["minervini.html", "Minervini", "minervini"], ["oneil.html", "O'Neil", "oneil"], ["stages.html", "Stages", "stages"]],
      ["My trading", ["chart.html", "Chart", "chart"], ["journal.html", "Journal", "journal"], ["calendar.html", "Dividends", "money"], ["tools.html", "Calculators", "calc"]]];
  const file = location.pathname.split("/").pop();
  const page = !file || file === "index.html" ? "./" : file;

  function make(tag, cls, html) { const e = document.createElement(tag); if (cls) e.className = cls; if (html) e.innerHTML = html; return e; }
  const svg = (k) => '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + ICON[k] + '"/></svg>';
  function link([href, name, icon]) { const a = make("a", "", svg(icon) + "<span>" + name + "</span>"); a.href = href; a.title = name; if (href === page) a.setAttribute("aria-current", "page"); return a; }

  const side = make("aside", "side"); side.id = "side";
  // the mark: a small crowd of stocks, some rising
  const on = [2, 4, 5, 6, 7, 8];
  const home = make("a", "side-brand", '<svg viewBox="0 0 28 28" aria-hidden="true">' + [0, 1, 2, 3, 4, 5, 6, 7, 8].map((i) =>
    '<rect x="' + (i % 3) * 10 + '" y="' + Math.floor(i / 3) * 10 + '" width="8" height="8" rx="1.500" fill="' + (on.includes(i) ? "#5BB4EA" : "#3B5C7A") + '"/>').join("") + "</svg><span><b>" + (kr ? "KRX" : "NEPSE") + " Breadth</b><small>by Sagar</small></span>");
  home.href = "./";
  side.append(home);

  // Nepal / Korea: go to the same page in the other market when it has one
  const pair = { "sectors.html": "indices.html", "indices.html": "sectors.html" };
  const same = ["./", "scan.html", "movers.html"].includes(page) ? page.replace("./", "") : pair[page] || "";
  const mkt = make("div", "side-mkt"); mkt.setAttribute("role", "group"); mkt.setAttribute("aria-label", "Market");
  [["Nepal", kr ? "../" + same : page, !kr], ["KRX", kr ? page : "kr/" + same, kr]].forEach(([n, h, cur]) => { const a = make("a", "", n); a.href = h; if (cur) a.setAttribute("aria-current", "true"); mkt.append(a); });
  side.append(mkt);

  const nav = make("nav"); nav.setAttribute("aria-label", "Pages");
  MENU.forEach(([title, ...links]) => { if (title) nav.append(make("p", "", title)); links.forEach((l) => nav.append(link(l))); });
  side.append(nav);
  const end = make("div", "side-end");
  const fold = make("button", "side-fold", svg("fold") + "<span>Make menu small</span>"); fold.type = "button"; fold.title = "Small or full menu";
  fold.addEventListener("click", () => {
    const small = root.dataset.side !== "small"; if (small) root.dataset.side = "small"; else delete root.dataset.side;
    try { localStorage.setItem("side", small ? "small" : "full"); } catch (e) {}
    dispatchEvent(new Event("resize")); // charts measure themselves again
  });
  end.append(fold); side.append(end);

  // phones: tab bar at the bottom, "More" opens the full menu
  const veil = make("div", "side-veil"), tabs = make("nav", "tabs-m"); tabs.setAttribute("aria-label", "Main pages");
  const main = kr ? MENU[0].slice(1).filter((l) => l[0] !== "indices.html").slice(0, 4) : [MENU[0][1], MENU[1][1], MENU[2][1], MENU[2][2]];
  main.forEach((l) => tabs.append(link(l)));
  const more = make("button", "", svg("more") + "<span>More</span>"); more.type = "button"; more.setAttribute("aria-controls", "side"); more.setAttribute("aria-expanded", "false");
  tabs.style.gridTemplateColumns = "repeat(" + (main.length + 1) + ", 1fr)"; tabs.append(more);
  const open = (yes) => { side.classList.toggle("open", yes); veil.classList.toggle("open", yes); more.setAttribute("aria-expanded", String(yes)); if (yes) home.focus({ preventScroll: true }); };
  more.addEventListener("click", () => open(!side.classList.contains("open")));
  veil.addEventListener("click", () => open(false));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && side.classList.contains("open")) { open(false); more.focus(); } });
  document.body.append(side, veil, tabs);

  // the page's own Light / Dark / Blue buttons keep working; they just live in the menu
  document.addEventListener("DOMContentLoaded", () => { const t = document.querySelector(".wrap .themes"); if (t) end.prepend(t); });
})();
