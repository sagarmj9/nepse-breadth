/* Everything on sip.html: the SIP test, the 8 checks for stocks, the mutual funds and the planner. */
(function () {
  "use strict";
  const { $, el, num, pct, date } = SP;
  SP.header("SIP", "sip.html", "For education only, not investment advice. Past results do not tell what comes next. Selling costs and capital gains tax are not taken off, except the broker fee when money is taken out. Fund and company figures: ShareSansar.");
  const p1 = (x) => (x == null ? null : x * 100), P = (x) => SP.pctEl(p1(x)), Rs = (v) => (v == null ? "–" : "Rs " + num(v, 0));
  const tone = (v) => (v == null ? "" : v > 0 ? "up" : v < 0 ? "down" : "");
  const tile = (label, value, note, cls) => el("div", { class: "tile" }, el("div", { class: "label" }, label), el("div", { class: "value " + (cls || "") }, value), note ? el("div", { class: "note" }, note) : null);
  const years = (y) => y + (y === 1 ? " year" : " years");
  const span = (y) => { const m = Math.round(y * 12), a = Math.floor(m / 12), b = m % 12; return [a ? years(a) : "", b ? b + (b === 1 ? " month" : " months") : ""].filter(Boolean).join(" ") || "less than a month"; };
  const grid = (heads, rows, left) => el("table", {}, el("thead", {}, el("tr", {}, heads.map((t, i) => el("th", { class: i && !left ? null : "l" }, t)))), el("tbody", {}, rows.map((r) => el("tr", {}, r.map((c, i) => el("td", { class: i && !left ? null : "l" }, c))))));
  const VAL = "--blue", PUT = "--text-muted", IDX = "--amber";
  const pc = (v) => pct(v, 1), pc0 = (v) => v.toFixed(0) + "%", rs0 = (v) => "Rs " + num(v, 0), rsShort = (v) => (v < 0 ? "−" : "") + SP.rs(Math.abs(v));

  /* ---- tabs ---- */
  const TABS = ["test", "stocks", "funds", "plan"], shown = { test: [], stocks: [], funds: [], plan: [] };
  function tab(name, quiet) {
    if (!TABS.includes(name)) name = "test";
    document.querySelectorAll("[data-tab]").forEach((s) => { s.hidden = s.dataset.tab !== name; });
    document.querySelectorAll("[data-go]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.go === name)));
    shown[name].forEach((c) => c.show());
    if (!quiet) try { history.replaceState(null, "", "#" + name); } catch (e) {}
  }
  document.querySelectorAll("[data-go]").forEach((b) => b.addEventListener("click", () => tab(b.dataset.go)));
  addEventListener("hashchange", () => tab(location.hash.slice(1), true));
  tab(location.hash.slice(1), true);
  const chart = (where, id, opt) => { const c = ZoomChart($(id), opt); shown[where].push(c); return c; };

  const maybe = (f, none) => fetch("data/" + f, { cache: "no-cache" }).then((r) => (r.ok ? r.json() : none)).catch(() => none);
  Promise.all([SP.load("sip.json"), SP.load("styles.json"), SP.load("events.json"), maybe("funds.json", { funds: {} }), maybe("fundamentals.json", { co: {} }), maybe("adj.json", {})]).then(([T, J, E, F, C, A]) => {
    $("updated").textContent = "Prices: " + date(T.asof) + (F.asof ? " · fund prices checked " + date(F.asof) : "");
    const by = Object.fromEntries(J.stocks.map((x) => [x.s, x]));
    const flat = (l, div) => ({ t: l.map((x) => x[0]), p: l.map((x) => x[1]), f: l.map(() => 1), div: div || [] });
    const NEPSE = flat(T.index);
    $("names").append(el("option", { value: "NEPSE" }, "NEPSE index"), ...Object.entries(F.funds).map(([s, f]) => el("option", { value: s }, f.n + " (fund)")), ...J.stocks.map((x) => el("option", { value: x.s }, x.n)));

    const store = {};
    function series(s) {
      if (s === "NEPSE") return Promise.resolve({ S: NEPSE, n: "the NEPSE index", kind: "index" });
      if (F.funds[s]) return Promise.resolve({ S: flat(F.funds[s].nav, SIP.dividends(F.funds[s].div, 10)), n: F.funds[s].n, kind: "fund" });
      if (!by[s]) return Promise.resolve(null);
      return (store[s] = store[s] || SP.bars(s).then((b) => ({ S: { t: b.map((x) => x.time), p: b.map((x) => x.close), f: b.map((x) => x.f), div: SIP.dividends(E.ev[s], 100) }, n: by[s].n, kind: "stock" })));
    }

    /* ---- test ---- */
    let R = null, N = null, kind = "", ask = 0, rollOf = null;
    const small = innerWidth < 700;
    const SHOW = [["worth", "Worth and money put in"], ["gain", "Profit so far"], ["fall", "Fall from the top"], ["avg", "Price and your average"]], on = { worth: true, gain: true, fall: !small, avg: !small };
    const main = chart("test", "line", { ranges: { "1Y": 12, "3Y": 36, "5Y": 60, All: 0 }, range: "All" }), bars = chart("test", "bars", {});
    SHOW.forEach(([k, t]) => $("show").append(el("button", { type: "button", class: "btn", "aria-pressed": String(on[k]), onclick: (e) => {
      if (on[k] && Object.values(on).filter(Boolean).length === 1) return SP.toast("Keep at least one chart");
      on[k] = !on[k]; e.currentTarget.setAttribute("aria-pressed", String(on[k])); paint(true); } }, t)));
    function paint(keep) {
      const L = R.line, col = (k, m) => L.map((x) => [x[0], x[k] == null ? null : x[k] * (m || 1)]), panes = [];
      if (on.worth) panes.push({ h: 270, lines: [{ name: "Worth", color: VAL, data: col(1), fmt: rs0, axis: rsShort, width: 2.5 }, { name: "Put in", color: PUT, data: col(2), fmt: rs0, axis: rsShort, dash: true, width: 1.5 },
        ...(N ? [{ name: "Same in NEPSE", color: IDX, data: N.line.map((x) => [x[0], x[1]]), fmt: rs0, axis: rsShort, width: 1.5 }] : []), ...(R.taken ? [{ name: "Taken out", color: "--teal", data: col(3), fmt: rs0, axis: rsShort, width: 1.5 }] : [])] });
      if (on.gain) panes.push({ title: "Profit so far", h: 140, lines: [{ type: "base", data: L.map((x) => [x[0], ((x[1] + x[3]) / x[2] - 1) * 100]), fmt: pc, axis: pc0 }] });
      if (on.fall) panes.push({ title: "Fall from the top", h: 120, lines: [{ type: "area", color: "--clay", data: col(4, 100), fmt: pc, axis: pc0 }] });
      if (on.avg) { const n = R.line.length, d = kind === "fund" ? 2 : 1, a = SIP.at(R.S.t, R.from), f = (v) => num(v, d);
        panes.push({ h: 170, lines: [{ name: "Price", color: VAL, data: L.map((x, i) => [x[0], R.S.p[a + i]]), fmt: f, axis: f, width: 1.5, dots: R.buysAt.length <= 150 && n ? R.buysAt.map((b) => b[0]) : null }, { name: "Your average", color: IDX, data: col(5), fmt: f, axis: f, dash: true }] }); }
      main.set(panes, keep);
    }
    const fail = (t) => { $("msg").hidden = false; $("msg").textContent = t; $("out").hidden = true; };
    function test() {
      const s = $("what").value.trim().toUpperCase(), mine = ++ask, own = $("period").value === "own", amount = +$("amount").value;
      $("from").parentNode.hidden = $("to").parentNode.hidden = !own;
      if (!s) return fail("Type a stock or fund symbol.");
      if (!(amount > 0)) return fail("Type an amount above zero.");
      series(s).then((D) => {
        if (mine !== ask) return;
        if (!D || !D.S.t.length) return fail("No prices found for \"" + s + "\". Pick a name from the list.");
        const S = D.S, end = S.t[S.t.length - 1], per = $("period").value;
        let from = per === "all" ? S.t[0] : own ? $("from").value || S.t[0] : SIP.addMonths(end, -12 * per), to = own && $("to").value ? $("to").value : end;
        if (own && !$("from").value) { $("from").value = SIP.addMonths(end, -36); from = $("from").value; }
        if (own && !$("to").value) { $("to").value = end; to = end; }
        const o = { amount, every: +$("every").value, from, to, step: +$("step").value, dip: +$("dip").value, take: +$("take").value, whole: D.kind === "stock", fee: D.kind === "stock" ? SIP.buyFee : null };
        const r = SIP.run(S, { ...o, track: true });
        if (!r || r.to <= r.from) return fail("There are no prices between these dates. " + s + " has prices from " + date(S.t[0]) + ".");
        R = r; R.S = S; kind = D.kind;
        const late = R.from > SIP.addMonths(from, 1), fund = kind === "fund", d = fund ? 2 : 1;
        $("msg").hidden = true; $("out").hidden = false;
        const same = { ...o, from: R.from, to: R.to, dip: 0 };
        N = kind === "index" ? null : SIP.run(NEPSE, { ...same, whole: false, fee: null, track: true });
        if (N && N.from > SIP.addMonths(R.from, 1)) N = null; // the index data begins later
        const every = { 1: "every month", 3: "every 3 months", 6: "every 6 months", 12: "once a year" }[o.every], won = R.value + R.taken - R.put;
        $("say").replaceChildren(el("b", {}, Rs(amount)), " " + every + " in " + (kind === "index" ? "the NEPSE index" : s) + " for " + span(R.years) + ": you put in ", el("b", {}, Rs(R.put)), ...(R.taken ? [", took out ", el("b", {}, Rs(R.taken))] : []), " and it is now worth ", el("b", { class: tone(R.gain) }, Rs(R.value)), "."
          + (late && !own && per !== "all" ? " Our prices for it begin on " + date(R.from) + ", so the test starts there." : ""));
        const unit = fund ? "unit" : "share";
        $("tiles").replaceChildren(
          tile("Profit or loss", (won >= 0 ? "+" : "−") + num(Math.abs(won), 0), pct(R.gain * 100) + " of the money put in", tone(R.gain)),
          tile("Return per year", R.xirr == null ? "–" : pct(R.xirr * 100), R.xirr == null ? "Needs at least 1 year" : "XIRR, the standard SIP measure", tone(R.xirr)),
          tile("Worst moment", R.low < 0 ? pct(R.low * 100) : "0%", R.low < 0 ? "below the money put in, " + date(R.lowDay) : "Never below the money put in", tone(R.low)),
          tile("Biggest fall", R.fall < 0 ? pct(R.fall * 100) : "0%", R.fall < 0 ? "from its top, " + date(R.fallDay) : "No fall", tone(R.fall)),
          ...(kind === "index" ? [] : [tile("Average buy price", num(R.avg, d), "Price now " + num(R.last, d)),
            tile(fund ? "Units" : "Shares", num(R.units, 0), num(R.buys, 0) + " buys" + (R.wait >= 1 ? ", " + Rs(R.wait) + " waiting" : ""))]),
          ...(R.got >= 1 ? [tile("Cash dividends", num(R.got, 0), "after tax, put back in")] : []));
        if (!R.buys) $("say").append(o.dip ? " It never fell that much, so nothing was bought." : " That is not enough for one " + unit + ", so nothing was bought. Try a larger amount.");
        paint(); monthly();

        const row = (n, r) => (r ? [n, r] : null), once = SIP.run(S, { ...same, amount: R.put, every: 12000, step: 0 });
        const rows = [row("This SIP", R), o.dip ? row("Buying every time, no waiting", SIP.run(S, same)) : null, o.step ? row("Same amount every year", SIP.run(S, { ...o, from: R.from, to: R.to, step: 0 })) : null, o.take ? row("Taking nothing out", SIP.run(S, { ...o, from: R.from, to: R.to, take: 0 })) : null, row("Same SIP in NEPSE index", N), row("All the money on day one", once)].filter(Boolean);
        $("cmp").replaceChildren(grid(["Way", "Put in", ...(o.take ? ["Taken out"] : []), "Worth now", "Profit", "Per year", "Biggest fall"], rows.map(([n, r], i) => [i ? n : el("b", {}, n), Rs(r.put), ...(o.take ? [Rs(r.taken)] : []), Rs(r.value), P(r.gain), P(r.xirr), P(r.fall)])));

        $("how").textContent = "Each buy uses the closing price of the first market day on or after your SIP day, counted from the start date. " + (kind === "stock"
          ? "You can only buy whole shares, so left-over money waits for the next buy. Broker commission (at least Rs 10) and the SEBON fee are taken off: " + Rs(R.fees) + " here. Bonus shares are counted, and right shares are treated as if their value was put back in. Cash dividends are counted after 5% tax. The price chart shows prices adjusted for bonus and right shares. "
          : fund ? "You get part units at the NAV. Cash dividends (percent of the Rs 10 unit) are counted after 5% tax and buy more units. Fund entry and exit fees are not taken off. " : "The index has no dividends in it and you cannot buy it directly, so use it only to compare. ")
          + (N ? "The NEPSE line has no dividends or fees in it. " : "") + "Return per year is XIRR: it takes the date of every payment into account, because money put in last month had no time to grow. The biggest fall is measured on the investment itself, so new money you add does not hide it.";
        rollOf = () => ({ S, o: { ...o, to: null } }); roll();
      }).catch((e) => { console.error(e); if (mine === ask) fail("The prices could not load. Check your internet and try again."); });
    }
    function monthly() {
      const how = $("monk").value, MON = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
      const M = SIP.months(R.line, (x) => (how === "pct" ? ((x[1] + x[3]) / x[2] - 1) * 100 : x[1] + x[3] - x[2]));
      if (how === "chg") { let last = 0; Object.keys(M).sort().forEach((y) => { M[y] = M[y].map((v) => { if (v == null) return null; const c = v - last; last = v; return c; }); }); }
      const all = Object.values(M).flat().filter((v) => v != null), top = Math.max(...all.map(Math.abs)) || 1, up = all.filter((v) => v > 0).length;
      $("mon-say").textContent = up + " of " + all.length + " months " + (how === "chg" ? "made money." : "ended above the money put in.");
      const cell = (v) => el("td", v == null ? {} : { style: "background:color-mix(in srgb, var(" + (v >= 0 ? "--teal" : "--clay") + ") " + Math.round(8 + 40 * Math.abs(v) / top) + "%, transparent)" }, v == null ? "" : how === "pct" ? pct(v) : (v < 0 ? "−" : "") + num(Math.abs(v), 0));
      $("mon").replaceChildren(el("table", {}, el("thead", {}, el("tr", {}, ["Year", ...MON].map((t) => el("th", {}, t)))), el("tbody", {}, Object.keys(M).sort().reverse().map((y) => el("tr", {}, el("td", {}, y), M[y].map(cell))))));
    }
    $("monk").addEventListener("change", () => R && monthly());
    function roll() {
      const { S, o } = rollOf(), y = +$("roll").value, L = SIP.rolling(S, o, y), len = y + "-year";
      $("bars").hidden = L.length < 2;
      if (L.length < 2) { $("roll-say").textContent = "There are not enough years of prices for " + len + " SIPs. Try a shorter length."; return; }
      const x = L.map((r) => r.xirr), won = x.filter((v) => v > 0).length;
      $("roll-say").textContent = "One bar for each start month, showing the return per year after " + years(y) + ". " + won + " of " + L.length + " starts made money. The middle result was " + pct(SIP.middle(x) * 100) + " a year, the worst " + pct(Math.min(...x) * 100) + " and the best " + pct(Math.max(...x) * 100) + ".";
      bars.set([{ title: "SIP started", h: 200, lines: [{ type: "bars", name: "Per year", data: L.map((r) => [r.from, r.xirr * 100]), fmt: pc, axis: pc0 }] }]);
    }
    $("roll").addEventListener("change", () => rollOf && roll());
    let wait; const soon = () => { clearTimeout(wait); wait = setTimeout(test, 250); };
    ["what", "amount", "every", "period", "from", "to", "step", "dip", "take"].forEach((id) => $(id).addEventListener(["what", "amount"].includes(id) ? "input" : "change", soon));
    $("what").addEventListener("focus", (e) => e.target.select());
    const open = (s, period) => { $("what").value = s; if (period) $("period").value = period; tab("test"); test(); $("tabs").scrollIntoView({ block: "start" }); };
    const testBtn = (s, per) => el("button", { type: "button", class: "btn", onclick: () => open(s, per) }, "Test this SIP");

    /* ---- which stock? ---- */
    // reports are quarterly; bonus and right shares after the quarter spread the same profit over more shares
    const quarterEnd = (q) => { const y = +q.slice(0, 4) - 57, n = +q.slice(-1); return n === 1 ? y + "-10-17" : (y + 1) + ["-01-14", "-04-13", "-07-16"][n - 2]; };
    const since = (s, d) => (A[s] || []).reduce((k, e) => (e[0] > d ? k * e[1] : k), 1);
    const paidFrom = SIP.addMonths(T.asof, -60);
    const LENDER = /bank|finance|microfinance/i;
    const RULES = [
      ["won", "3-year SIPs made money", "Of all 3-year SIPs you could have started, at least 60% ended in profit. Needs 12 or more starts.", (x) => x.win, (v) => v >= 0.6, (x) => x.roll[1] + " of " + x.roll[0]],
      ["vs", "Beat the same SIP in NEPSE", "Over the last 5 years, or 3 if the stock is younger.", (x) => x.vs, (v) => v > 0, (x) => pct(x.vs * 100) + " a year"],
      ["low", "Never deep in loss", "During that SIP, the money was never more than 30% below what was put in.", (x) => x.low, (v) => v >= -0.3, (x) => pct(x.low * 100)],
      ["divs", "Pays dividends often", "Paid cash or bonus shares for at least 3 different years within the last 5 years, as listed on ShareSansar. The list can miss some, so check the company if it matters to you.", (x) => x.divs, (v) => v >= 3, (x) => (x.divs ? years(x.divs) : "None found")],
      ["eps", "Makes a profit, few bad loans", "Profit per share (EPS) in the newest report is above zero. For banks, finance and microfinance companies, bad loans must also be under 5%.", (x) => x.eps, (v, x) => v > 0 && !(LENDER.test(x.sec) && x.npl >= 5), (x) => "EPS " + num(x.eps, 1) + (LENDER.test(x.sec) && x.npl != null ? ", bad loans " + num(x.npl, 1) + "%" : "")],
      ["roe", "Good profit on its own money", "Yearly profit is at least 10% of the owners' money (ROE).", (x) => x.roe, (v) => v >= 10, (x) => (isFinite(x.roe) ? num(x.roe, 1) + "%" : "Nothing left")],
      ["pe", "Not expensive for its sector", "Price divided by profit (P/E) is not above the middle of its sector.", (x) => (x.eps == null || x.mid == null ? null : x.pe == null ? Infinity : x.pe), (v, x) => v <= x.mid, (x) => (x.pe == null ? "No profit" : num(x.pe, 1) + ", middle " + num(x.mid, 1))],
      ["to", "Easy to buy and sell", "At least Rs 10 lakh is traded on an average day.", (x) => x.to50, (v) => v >= 1e6, (x) => "Rs " + SP.rs(x.to50)],
    ];
    // a power plant earns most in the rainy months, so one quarter times four says little about its year
    const rainy = (x, f) => /hydro/i.test(x.sec) && f.q && !f.q.endsWith("Q4");
    const rows = J.stocks.filter((x) => T.stocks[x.s]).map((x) => {
      const q = T.stocks[x.s], y = q[5] ? 5 : q[3] ? 3 : q[1] ? 1 : null, r = y && q[y], n = y && T.nepse[y], rep = (C.co[x.s] || []).map((z) => { const k = since(x.s, quarterEnd(z.q)); return { ...z, eps: z.eps == null ? null : z.eps * k, bv: z.bv == null ? null : z.bv * k, roe: z.eps == null || !(z.bv > 0) ? null : z.eps / z.bv * 100 }; }), f = rep[0] || {};
      const divs = (E.ev[x.s] || []).filter((d) => d[1] === "D" && (d[0] || d[4]) > paidFrom && (+d[2] || +d[3]));
      return { ...x, q, y, rep, roll: q.roll, win: q.roll && q.roll[0] >= 12 ? q.roll[1] / q.roll[0] : null, vs: y > 1 && r[3] != null ? r[3] - n[3] : null, low: y > 1 ? r[4] : null, x1: q[1] && q[1][3], x3: q[3] && q[3][3], x5: q[5] && q[5][3],
        eps: f.eps, bv: f.bv, roe: f.bv <= 0 ? -Infinity : rainy(x, f) ? null : f.roe, npl: f.npl, car: f.car, pe: f.eps > 0 ? x.c / f.eps : null, divs: q[3] ? Math.min(5, new Set(divs.map((d) => d[5])).size) : null };
    });
    const mids = {}; rows.forEach((x) => { if (x.pe != null) (mids[x.sec] = mids[x.sec] || []).push(x.pe); });
    rows.forEach((x) => {
      const m = mids[x.sec]; x.mid = m && m.length >= 4 ? SIP.middle(m) : null;
      x.ck = RULES.map(([, , , get, ok, show]) => { const v = get(x); return v == null ? [null, "Not known"] : [ok(v, x), show(x)]; });
      x.pass = x.ck.filter((c) => c[0]).length; x.known = x.ck.filter((c) => c[0] != null).length;
    });
    $("rules").append(el("ul", { class: "why" }, RULES.map((r, i) => el("li", {}, el("span", {}, String(i + 1)), el("span", {}, el("b", {}, r[1] + ". "), r[2])))),
      el("p", {}, "SIP results use Rs 1,000 a month with dividends and broker fee. Company figures come from the newest quarterly report we found, scaled to a year and adjusted for bonus and right shares given later. Hydro power companies earn most in the rainy months, so their ROE is only checked on a full-year report. A grey bar means the figure is missing, and it does not count as passed."));
    const score = (x) => el("span", { class: "score", title: x.pass + " passed, " + (x.known - x.pass) + " failed, " + (8 - x.known) + " not known" }, x.ck.map((c) => el("i", { class: c[0] == null ? "" : c[0] ? "y" : "n" })), " " + x.pass);
    const name = (x) => el("span", { class: "sym", title: x.n }, x.s);
    const per = (k, t) => ({ k, t, tip: "Return per year (XIRR) of a monthly SIP over the last " + t.replace(" SIP", ""), cell: (x) => P(x[k]) });
    const price = chart("stocks", "d-chart", { ranges: { "1Y": 12, "3Y": 36, "5Y": 60, All: 0 }, range: "5Y" });
    let cur = null;
    function pick(x) {
      cur = x.s;
      const h = [1, 3, 5].filter((y) => x.q[y]);
      $("d-top").replaceChildren(el("div", { class: "d-head" }, el("div", {}, el("h3", {}, x.s), el("span", { class: "muted" }, x.n + " · " + x.sec)), el("div", { class: "px" }, "Rs " + num(x.c, 1) + " ", SP.pctEl(x.chg))),
        el("p", { class: "sub", style: "margin:10px 0 0" }, "Passed ", el("b", {}, x.pass + " of 8 checks"), x.known < 8 ? ", " + (8 - x.known) + " not known." : "."),
        el("ul", { class: "why" }, x.ck.map((c, i) => el("li", {}, el("b", { class: c[0] == null ? "muted" : c[0] ? "up" : "down", "aria-label": c[0] == null ? "Not known" : c[0] ? "Passed" : "Failed" }, c[0] == null ? "–" : c[0] ? "✓" : "✗"), el("span", { title: RULES[i][2] }, RULES[i][1]), el("b", {}, c[1])))),
        el("div", { class: "actions" }, testBtn(x.s, x.q[5] ? "5" : x.q[3] ? "3" : "all"), el("a", { class: "btn", style: "text-decoration:none", href: "chart.html?s=" + encodeURIComponent(x.s) }, "Open full chart")));
      const lend = LENDER.test(x.sec), divs = (E.ev[x.s] || []).filter((d) => d[1] === "D").slice(-6).reverse(), n2 = (v, d = 1) => (v == null ? "–" : num(v, d));
      $("d-more").replaceChildren(
        ...(h.length ? [el("h3", { class: "sh" }, "Rs 1,000 every month"), el("div", { class: "table-wrap" }, grid(["Length", "Put in", "Worth now", "Per year", "Worst moment"], h.map((y) => [years(y), Rs(x.q[y][0]), Rs(x.q[y][1]), P(x.q[y][3]), P(x.q[y][4])])))] : []),
        ...(x.rep.length ? [el("h3", { class: "sh" }, "Company reports"), el("div", { class: "table-wrap" }, grid(["Quarter", "EPS a year", "Book value", "ROE", ...(lend ? ["Bad loans", "Capital"] : [])], x.rep.slice(0, 6).map((r) => [r.q, n2(r.eps), n2(r.bv), r.roe == null ? "–" : num(r.roe, 1) + "%", ...(lend ? [r.npl == null ? "–" : num(r.npl, 2) + "%", r.car == null ? "–" : num(r.car, 1) + "%"] : [])]))),
          lend ? el("p", { class: "sub", style: "margin:6px 0 0" }, "Bad loans (NPL): lower is safer. Capital (CAR): the bank's safety cushion, higher is safer.") : null,
          rainy(x, x.rep[0]) ? el("p", { class: "sub", style: "margin:6px 0 0" }, "Hydro power earns most in the rainy months, so these yearly figures can look too high or too low.") : null,
          x.rep.length < 3 ? el("p", { class: "sub", style: "margin:6px 0 0" }, "Each new quarter will be added here when it is published.") : null] : [el("p", { class: "sub", style: "margin-top:14px" }, "No quarterly report found for this company.")]).filter(Boolean),
        ...(divs.length ? [el("h3", { class: "sh" }, "Dividends"), el("div", { class: "table-wrap" }, grid(["For year", "Bonus shares", "Cash", "Book closed"], divs.map((d) => [d[5] || "–", +d[2] ? num(+d[2], 2) + "%" : "–", +d[3] ? num(+d[3], 2) + "%" : "–", date(d[0])])))] : []));
      SP.bars(x.s).then((b) => { if (cur !== x.s || !b.length) return; const f = (v) => num(v, 1);
        price.set([{ h: 230, lines: [{ name: "Price", color: VAL, data: b.map((z) => [z.time, z.close]), fmt: f, axis: f }] }]); });
    }
    const st = SP.table($("stab"), [{ k: "s", t: "Stock", l: 1, cell: name }, { k: "pass", t: "Checks", tip: "How many of the 8 checks it passed", get: (x) => x.pass + (x.win || 0) / 2 - (8 - x.known) / 100, cell: score }, per("x5", "5 years"), per("x3", "3 years"), per("x1", "1 year"),
      { k: "win", t: "3-year starts that won", tip: "Of all 3-year SIPs you could have begun, how many made money", cell: (x) => (x.roll ? x.roll[1] + " of " + x.roll[0] : "–") }, { k: "low", t: "Worst moment", tip: "Deepest loss against the money put in", cell: (x) => P(x.low) },
      { k: "divs", t: "Dividend years", tip: "Years with a dividend, out of the last 5" }, { k: "roe", t: "ROE", tip: "Yearly profit as a share of the owners' money", cell: (x) => (x.roe == null || !isFinite(x.roe) ? "–" : num(x.roe, 1) + "%") }, { k: "pe", t: "P/E", tip: "Price divided by yearly profit per share", cell: (x) => (x.pe == null ? "–" : num(x.pe, 1)) }, SP.secCol],
      { sort: ["pass", -1], pick, empty: "No stock fits. Ask for fewer checks or a lower turnover.", none: () => {} });
    const keep = SP.filters($("sf"), J.stocks, () => list());
    function list() {
      const ok = rows.filter(keep), L = ok.filter((x) => x.pass >= +$("minp").value), b5 = ok.filter((x) => x.x5 != null), n = T.nepse[5];
      $("ssay").textContent = L.length + (L.length === 1 ? " stock fits." : " stocks fit.") + (b5.length && n ? " Of " + b5.length + " with 5 years of prices, " + b5.filter((x) => x.x5 > 0).length + " made money and " + b5.filter((x) => x.x5 > n[3]).length + " beat the same SIP in NEPSE (" + pct(n[3] * 100) + " a year)." : "");
      st.set(L);
    }
    $("minp").addEventListener("change", list); list();

    /* ---- mutual funds ---- */
    const asof = F.asof || T.asof;
    const fs = Object.entries(T.funds).map(([s, t]) => {
      const f = F.funds[s] || { nav: [], div: [] }, S = flat(f.nav, SIP.dividends(f.div, 10)), tot = SIP.total(S), end = tot.length ? tot[tot.length - 1] : null;
      const ret = (m) => { const d = SIP.addMonths(end[0], -m); if (tot[0][0] > d) return null; let i = SIP.at(S.t, d); if (S.t[i] > d) i--; return end[1] / tot[i][1] - 1; };
      const year = f.nav.filter((x) => x[0] >= SIP.addMonths(asof, -12)).map((x) => x[1]);
      return { s, ...t, tot, div: f.div, rep: f.rep || {}, per: t[5] ? "5" : t[3] ? "3" : "all", ret: end ? { 1: ret(1), 3: ret(3), 6: ret(6), 12: ret(12), 36: ret(36), all: end[1] - 1 } : {}, hi: Math.max(...year), lo: Math.min(...year), ...risk(tot) };
    });
    // weekly steps: yearly swing, biggest fall, and how strongly it moves with NEPSE
    function weeks(l) { const m = new Map(); l.forEach(([d, v]) => m.set(Math.floor((Date.parse(d) / 864e5 + 4) / 7), v)); return m; }
    function risk(tot) {
      let top = 0, fall = 0; tot.forEach((x) => { top = Math.max(top, x[1]); fall = Math.min(fall, x[1] / top - 1); });
      const from = SIP.addMonths(asof, -36), a = weeks(tot.filter((x) => x[0] >= from)), b = weeks(T.index), k = [...a.keys()].filter((w) => a.has(w - 1) && b.has(w) && b.has(w - 1));
      if (k.length < 40) return { fall: tot.length > 200 ? fall : null, swing: null, beta: null };
      const x = k.map((w) => a.get(w) / a.get(w - 1) - 1), y = k.map((w) => b.get(w) / b.get(w - 1) - 1), avg = (l) => l.reduce((s, v) => s + v, 0) / l.length, ax = avg(x), ay = avg(y);
      const cov = avg(x.map((v, i) => (v - ax) * (y[i] - ay))), va = avg(x.map((v) => (v - ax) ** 2)), vb = avg(y.map((v) => (v - ay) ** 2));
      return { fall, swing: Math.sqrt(va * 52), beta: cov / vb };
    }
    const MIX = [["stock", "Stocks", "--blue"], ["ipo", "New shares (IPO)", "--teal"], ["bond", "Bonds", "--amber"], ["fixed", "Fixed deposits", "--text-muted"], ["bank", "Bank balance", "--border"]];
    const mix = (r) => { const sum = MIX.reduce((s, m) => s + Math.max(0, r[m[0]] || 0), 0); return sum ? MIX.map(([k, t, c]) => [t, Math.max(0, r[k] || 0) / sum, c]).filter((m) => m[1] >= 0.0005) : []; };
    const mixBar = (m) => el("div", {}, el("div", { class: "mix", "aria-hidden": "true" }, m.map((x) => el("i", { style: "flex:" + x[1] + ";background:var(" + x[2] + ")" }))), SP.legend(m.map((x) => ["var(" + x[2] + ")", x[0] + " " + num(x[1] * 100, 0) + "%"])));
    const inStock = (x) => { const m = mix(x.rep), f = m.find((z) => z[0] === "Stocks"); return m.length ? (f ? f[1] : 0) : null; };
    if (fs.length) {
      const big = fs.reduce((s, x) => s + (x.size || 0), 0), sum = {}; fs.forEach((x) => MIX.forEach(([k]) => { sum[k] = (sum[k] || 0) + (x.rep[k] || 0); }));
      const all = mix(sum), nep = T.nepse[3];
      $("ft").replaceChildren(tile("Funds", String(fs.length), "open for SIP any day"), tile("Money in all funds", "Rs " + SP.rs(big), "total size"), ...all.slice(0, 1).map((m) => tile("Held in stocks", num(m[1] * 100, 0) + "%", "of what the funds own")),
        ...(nep ? [tile("Beat NEPSE", fs.filter((x) => x[3] && x[3][3] > nep[3]).length + " of " + fs.filter((x) => x[3]).length, "3-year SIP, NEPSE " + pct(nep[3] * 100) + " a year")] : []));
      const sip = (y) => ({ k: "sip" + y, t: y + "-year SIP", tip: "Return per year (XIRR) of a monthly SIP over the last " + years(y), get: (x) => (x[y] ? x[y][3] : null), cell: (x) => (x[y] ? P(x[y][3]) : "–") });
      SP.table($("ftab"), [{ k: "s", t: "Fund", l: 1, cell: name }, { k: "nav", t: "NAV", tip: "Price of one unit", get: (x) => x.nav[1], cell: (x) => num(x.nav[1], 2) }, sip(1), sip(3), ...(fs.some((x) => x[5]) ? [sip(5)] : []),
        { k: "y1", t: "1 year, one-time", tip: "All money put in one year ago", get: (x) => x.ret[12], cell: (x) => P(x.ret[12]) }, { k: "cost", t: "Yearly cost", tip: "Running cost taken by the fund each year", get: (x) => x.rep.cost, cell: (x) => (x.rep.cost == null ? "–" : num(x.rep.cost, 2) + "%") },
        { k: "stk", t: "In stocks", get: inStock, cell: (x) => { const v = inStock(x); return v == null ? "–" : num(v * 100, 0) + "%"; } }, { k: "size", t: "Size", cell: (x) => "Rs " + SP.rs(x.size) }, { k: "n", t: "Name", l: 1 }], { sort: ["sip3", -1], pick: fund }).set(fs);
      $("ftab").addEventListener("click", (e) => { if (e.target.closest("tr.pick") && innerWidth <= 1080) $("fdet").scrollIntoView({ behavior: "smooth" }); });
      const n = T.nepse; $("fnote").textContent = "The same SIP in the NEPSE index (no dividends): " + [1, 3, 5].filter((y) => n[y]).map((y) => pct(n[y][3] * 100) + " a year over " + years(y)).join(", ") + ". A dash means our prices for that fund do not go back far enough.";
    } else $("ftab").append(el("p", { class: "empty" }, "The fund prices are not here yet. They are collected once a day."));
    function fund(x) {
      const m = mix(x.rep), r = x.ret, fact = (l) => el("ul", { class: "checks" }, l.filter((z) => z[1] != null).map(([t, v, tip]) => el("li", { title: tip }, t, el("b", {}, v))));
      $("fdet").replaceChildren(el("div", { class: "d-head" }, el("div", {}, el("h3", {}, x.s), el("span", { class: "muted" }, x.n)), el("div", { class: "px" }, "NAV " + num(x.nav[1], 2))),
        el("p", { class: "sub", style: "margin:4px 0 0" }, date(x.nav[0])),
        el("h3", { class: "sh" }, "Growth, dividends included"), fact([["1 month", 1], ["3 months", 3], ["6 months", 6], ["1 year", 12], ["3 years", 36], ["Since " + date(x.from), "all"]].map(([t, k]) => [t, r[k] == null ? null : P(r[k])])),
        ...(m.length ? [el("h3", { class: "sh" }, "Where the money is"), el("p", { class: "sub", style: "margin:0" }, "Report of " + x.rep.m), mixBar(m)] : []),
        el("h3", { class: "sh" }, "Facts"), fact([["Size", "Rs " + SP.rs(x.size)], ["Yearly cost", x.rep.cost == null ? null : num(x.rep.cost, 2) + "%", "Running cost taken by the fund each year"], ["52-week high", isFinite(x.hi) ? num(x.hi, 2) : null], ["52-week low", isFinite(x.lo) ? num(x.lo, 2) : null],
          ["Biggest fall", x.fall == null ? null : pct(x.fall * 100), "From its top to its lowest point after it"], ["Yearly swing", x.swing == null ? null : num(x.swing * 100, 1) + "%", "How much it moves up and down in a normal year (volatility)"], ["Moves with NEPSE", x.beta == null ? null : num(x.beta, 2), "Beta: 0.70 means it moves about 0.7% when NEPSE moves 1%"]]),
        ...(x.div.length ? [el("h3", { class: "sh" }, "Dividends"), el("div", { class: "table-wrap" }, grid(["For year", "Cash", "Bonus units"], [...x.div].reverse().slice(0, 6).map((d) => [d[5] || date(d[0]), +d[3] ? num(+d[3], 2) + "%" : "–", +d[2] ? num(+d[2], 2) + "%" : "–"])))] : [el("p", { class: "sub", style: "margin-top:12px" }, "No dividend found so far.")]),
        x.tot.length > 60 ? el("div", { class: "actions" }, testBtn(x.s, x.per)) : el("p", { class: "sub", style: "margin-top:12px" }, "There are too few past prices of this fund to test a SIP."));
    }
    // compare chart
    const COL = ["--blue", "#8B6CF0", "#D6539B", "--teal"], can = fs.filter((x) => x.tot.length > 60).sort((a, b) => b.size - a.size), slots = can.slice(0, 3).map((x) => x.s), fc = chart("funds", "fcmp", {});
    while (slots.length < 4) slots.push(null);
    function compare() {
      $("chips").replaceChildren(...can.map((x) => { const i = slots.indexOf(x.s), b = el("button", { type: "button", class: "btn chip", title: x.n, "aria-pressed": String(i >= 0), onclick: () => {
        if (i >= 0) slots[i] = null; else { const free = slots.indexOf(null); if (free < 0) return SP.toast("4 funds at most. Take one off first."); slots[free] = x.s; }
        compare(); } }, el("i", { style: i >= 0 ? "background:" + (COL[i].startsWith("--") ? "var(" + COL[i] + ")" : COL[i]) + ";outline:1.5px solid #fff" : null }), x.s); return b; }));
      const m = +$("fper").value, from = m ? SIP.addMonths(asof, -m) : "0", rel = (l) => { const k = l.filter((x) => x[0] >= from); return k.map((x) => [x[0], (x[1] / k[0][1] - 1) * 100]); };
      const L = slots.map((s, i) => { const x = s && can.find((z) => z.s === s); return x ? { name: x.s, color: COL[i], data: rel(x.tot), fmt: pc, axis: pc0 } : null; }).filter(Boolean);
      const first = L.length ? L.map((l) => l.data[0][0]).sort()[0] : from, ix = T.index.filter((x) => x[0] >= first);
      if (ix.length) L.push({ name: "NEPSE", color: IDX, data: ix.map((x) => [x[0], (x[1] / ix[0][1] - 1) * 100]), fmt: pc, axis: pc0, dash: true, width: 1.5 });
      if (L.length) fc.set([{ h: 330, lines: L }]);
    }
    $("fper").addEventListener("change", compare); if (can.length) compare();

    const want = new URLSearchParams(location.search).get("s"); if (want) $("what").value = want.toUpperCase();
    test();
  }).catch((e) => { console.error(e); $("updated").textContent = "Could not load the data. Check your internet and reload the page."; });

  /* ---- plan ahead (needs no data) ---- */
  const pz = chart("plan", "pc", { day: (d) => "Start of " + d.slice(0, 4) });
  function calc() {
    const [a, r, y, s, inf, goal] = ["pa", "pr", "py", "ps", "pi", "pg"].map((id) => parseFloat($(id).value) || 0), ok = a > 0 && y >= 1 && y <= 50 && r > -100 && r <= 100 && s >= 0 && s <= 100 && inf >= 0;
    $("pc").hidden = !ok;
    if (!ok) { $("pt").replaceChildren(); $("pp").textContent = "Fill in an amount, 1 to 50 years and a return up to 100%."; return; }
    const yrs = Math.floor(y), plan = SIP.plan(a, r, yrs, s);
    const real = plan.value / Math.pow(1 + inf / 100, yrs), need = goal > 0 ? goal / SIP.plan(1, r, yrs, s).value : 0;
    $("pt").replaceChildren(tile("After " + years(yrs), "Rs " + SP.rs(plan.value), Rs(plan.value)), tile("Money put in", "Rs " + SP.rs(plan.put), "over " + yrs * 12 + " months"), tile("Profit", "Rs " + SP.rs(Math.abs(plan.value - plan.put)), plan.value >= plan.put ? "from growth" : "lost", tone(plan.value - plan.put)), tile("In today's money", "Rs " + SP.rs(real), "after prices rise " + inf + "% a year"));
    $("pp").replaceChildren(...(goal > 0 ? ["To reach " + "Rs " + SP.rs(goal) + " in " + years(yrs) + " you need about ", el("b", {}, Rs(Math.ceil(need / 10) * 10)), " a month" + (s ? " in the first year" : "") + "."] : []));
    const y0 = new Date().getFullYear(), data = (fn) => [[y0 + "-01-01", 0], ...plan.rows.map((x) => [y0 + x.y + "-01-01", fn(x)])];
    pz.set([{ h: 280, lines: [{ name: "Worth", color: VAL, data: data((x) => x.v), fmt: rs0, axis: rsShort, width: 2.5 }, { name: "Put in", color: PUT, data: data((x) => x.put), fmt: rs0, axis: rsShort, dash: true, width: 1.5 }, { name: "In today's money", color: IDX, data: data((x) => x.v / Math.pow(1 + inf / 100, x.y)), fmt: rs0, axis: rsShort, width: 1.5 }] }]);
  }
  ["pa", "pr", "py", "ps", "pi", "pg"].forEach((id) => $(id).addEventListener("input", calc)); calc();
})();
