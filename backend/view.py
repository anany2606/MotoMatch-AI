"""Turn a catalogue row into a JSON-safe dict for a given country."""
from currency import COUNTRIES, money
KEEP = ["model","brand","type","category","fuel","cc","hp","seat_mm","weight_kg","slug","last_verified","source"]
def _py(v): return v.item() if hasattr(v, "item") else v
def bike_view(b, cty):
    col = COUNTRIES[cty]["price_col"]; d = {k: _py(b[k]) for k in KEEP}
    d["price"] = _py(b[col]); d["price_text"] = money(d["price"], cty)
    ev = d["fuel"] == "Electric"
    d["engine"] = "Electric" if ev else f"{d['cc']:g} cc"
    d["efficiency"] = f"~{int(_py(b['range_km']))} km range" if ev else f"~{_py(b['mileage_kmpl']):g} kmpl"
    return d
