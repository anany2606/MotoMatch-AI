// Currency formatting shared by the app and the tests. Mirrors backend/currency.py money().
function money(n, c) {
  n = Math.floor(+n + 0.5);   // round half up (same as the Python version)
  if (c === "IN") { const f = x => x.toFixed(2).replace(/\.?0+$/, ""); return n >= 1e7 ? "₹" + f(n / 1e7) + " Cr" : n >= 1e5 ? "₹" + f(n / 1e5) + " L" : "₹" + Math.round(n).toLocaleString("en-IN"); }
  return "$" + Math.round(n).toLocaleString("en-US");
}
if (typeof module !== "undefined") module.exports = { money };
