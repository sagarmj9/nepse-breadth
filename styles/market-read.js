/* Market read: Manas Arora's site formula (NEPSE rule N8). Shared by the Breadth page and the Overview.
   d = {p50: share of stocks above the 50-day average (0 to 1), net1m, net6m: new highs minus new lows, counted} */
window.MarketRead = (function () {
  const LEVELS = [["Broad strength", 0.45], ["Healthy, improving", 0.15], ["Mixed", -0.15], ["Soft", -0.45], ["Broad weakness", -Infinity]];
  const NAVY = ["#2FCBA4", "#7FD9C2", "#FFC14D", "#FF9AA2", "#FF5D6A"]; // the same five words on the navy panel
  const clip1 = (v) => Math.max(-1, Math.min(1, v));
  function score(d) {
    const n = d.counted || ((d.a50 || 0) + (d.b50 || 0));
    if (!n || d.p50 == null || isNaN(d.p50)) return null;
    return 0.4 * (d.p50 * 100 - 50) / 50 + 0.3 * clip1((d.net1m || 0) / (0.08 * n)) + 0.3 * clip1((d.net6m || 0) / (0.04 * n));
  }
  function level(d) { const sc = score(d); return sc == null ? null : LEVELS.findIndex((r) => sc > r[1]); }
  return { LEVELS, NAVY, score, level };
})();
