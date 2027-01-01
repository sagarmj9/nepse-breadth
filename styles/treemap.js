/* Boxes sized by value and packed as squares (squarified treemap). Used by the heat maps on Overview and Sectors.
   squarify([{v: size, ...}], x, y, width, height, put) calls put(item, x, y, width, height) for each box. */
function squarify(items, x, y, w, h, put) {
  let list = items.filter((i) => i.v > 0).sort((a, b) => b.v - a.v), total = list.reduce((s, i) => s + i.v, 0);
  while (list.length) {
    const side = Math.min(w, h), k = (w * h) / total; let n = 1, best = Infinity;
    for (; n <= list.length; n++) { const s = list.slice(0, n).reduce((q, i) => q + i.v, 0) * k, t = s / side; const worst = Math.max(...[list[0].v, list[n - 1].v].map((v) => { const l = (v * k) / t; return Math.max(l / t, t / l); })); if (worst > best) break; best = worst; }
    n--; if (n < 1) n = 1; const row = list.slice(0, n), sum = row.reduce((q, i) => q + i.v, 0), t = (sum * k) / side; let o = 0;
    row.forEach((i) => { const l = (i.v / sum) * side; w >= h ? put(i, x, y + o, t, l) : put(i, x + o, y, l, t); o += l; });
    if (w >= h) { x += t; w -= t; } else { y += t; h -= t; } total -= sum; list = list.slice(n);
  }
}
