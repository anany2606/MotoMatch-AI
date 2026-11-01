"""Ownership-cost estimates (on-road price, running cost, 3-year total). All numbers are rough estimates."""
from currency import COUNTRIES, money
EV_KWH_PER_KM = 0.035
def tco(b, country, daily_km=20):
    C = COUNTRIES[country]; price = float(b[C["price_col"]]); ev = b["fuel"] == "Electric"
    per_km = C["elec_price"] * EV_KWH_PER_KM if ev else C["fuel_price"] / max(float(b["mileage_kmpl"]), 1)
    fuel_year = per_km * daily_km * 365
    svc = C["ev_service"] if ev else next(v for lim, v in C["service"] if float(b["cc"]) <= lim)
    ins = price * C["ins_pct"]
    on_road = price * (1 + C["reg_pct"]) + ins + C["handling"]
    monthly = (fuel_year + svc + ins) / 12
    total3 = on_road + 3 * (fuel_year + svc) + 2 * ins
    m = lambda x: money(x, country)
    return {"on_road": round(on_road), "on_road_text": m(on_road), "per_km": round(per_km, 2), "per_km_text": f"{C['symbol']}{per_km:.2f}/km",
            "monthly": round(monthly), "monthly_text": m(monthly), "total3": round(total3), "total3_text": m(total3),
            "daily_km": daily_km, "note": "Estimate: state taxes, fuel price and insurance vary."}
