"""Country settings. To add a country: add an entry here + a price column in bikes.csv + a code in train_model.CTYS, retrain."""
import math
COUNTRIES = {
 "IN": {"name": "India", "code": "INR", "symbol": "₹", "per_usd": 85, "price_col": "price_inr", "gear_factor": 40,
        "budget": {"min": 50000, "max": 4000000, "step": 10000, "default": 200000}, "gear_budget": {"min": 2000, "max": 150000, "step": 500, "default": 25000},
        "fuel_price": 100, "elec_price": 8, "reg_pct": 0.10, "ins_pct": 0.025, "handling": 2500,
        "service": [(125, 3000), (200, 4500), (350, 6500), (700, 10000), (100000, 18000)], "ev_service": 1500},
 "US": {"name": "USA", "code": "USD", "symbol": "$", "per_usd": 1, "price_col": "price_usd", "gear_factor": 1,
        "budget": {"min": 2000, "max": 30000, "step": 500, "default": 8000}, "gear_budget": {"min": 50, "max": 2000, "step": 10, "default": 600},
        "fuel_price": 1.0, "elec_price": 0.17, "reg_pct": 0.07, "ins_pct": 0.03, "handling": 400,
        "service": [(125, 150), (500, 250), (1000, 400), (100000, 600)], "ev_service": 100},
}
PUBLIC_KEYS = ("name", "code", "symbol", "budget", "gear_budget")
def public_config(): return {k: {x: v[x] for x in PUBLIC_KEYS} for k, v in COUNTRIES.items()}
def money(n, country="IN"):
    n = math.floor(float(n) + 0.5)   # round half up (same as money.js)
    if country == "IN":   # Indian lakh / crore style
        if n >= 1e7: return "₹" + f"{n/1e7:.2f}".rstrip("0").rstrip(".") + " Cr"
        if n >= 1e5: return "₹" + f"{n/1e5:.2f}".rstrip("0").rstrip(".") + " L"
        return "₹" + f"{int(round(n)):,}"
    return "$" + f"{int(round(n)):,}"
