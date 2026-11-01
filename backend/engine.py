"""Recommendation engine: ML category prediction + constraint filtering + fit ranking + explanations."""
import os, math, joblib, pandas as pd
from bikes import BIKES
from currency import COUNTRIES, money
from gear import gear_for
from costs import tco
from skillgap import evaluate, user_level, power_level, verdict
from view import bike_view
from train_model import prep, USES, STYLES
HERE = os.path.dirname(os.path.abspath(__file__))
_model = None
def get_model():
    global _model
    if _model is None: _model = joblib.load(os.environ.get("MOTOMATCH_MODEL", os.path.join(HERE, "model.joblib")))
    return _model
STYLE_PHRASE = {"upright": "an upright", "relaxed": "a relaxed", "sporty": "a sporty"}
USE_LABEL = {"commute": "City commuting", "touring": "Long touring", "track": "Track riding", "offroad": "Off-road", "mixed": "All-round riding"}
def _num(j, key, lo, hi, cast=float, default=None):
    v = j.get(key, default)
    if v is None or v == "": raise ValueError(f"{key} is required")
    v = float(v)
    if not math.isfinite(v): raise ValueError(f"{key} is not a number")
    return cast(max(lo, min(hi, v)))
def clean_profile(j):
    cty = j.get("country", "IN")
    if cty not in COUNTRIES: raise ValueError("Unknown country")
    B = COUNTRIES[cty]["budget"]
    use, style = j.get("use"), j.get("style")
    if use not in USES or style not in STYLES: raise ValueError("Invalid use or style")
    road = j.get("road", "city"); lic = j.get("license", "any"); pt = j.get("powertrain", "any")
    if road not in ("city", "highway", "hills") or lic not in ("any", "gearless", "geared") or pt not in ("any", "petrol", "electric"): raise ValueError("Invalid option")
    return {"country": cty, "height": _num(j, "height", 140, 210), "weight": _num(j, "weight", 35, 150), "experience": _num(j, "experience", 0, 40, int),
            "budget": _num(j, "budget", B["min"] * .5, B["max"] * 2), "use": use, "style": style, "pillion": bool(j.get("pillion", False)),
            "daily_km": _num(j, "daily_km", 1, 300, int, 20), "road": road, "license": lic, "powertrain": pt}
def market(inp):
    col = COUNTRIES[inp["country"]]["price_col"]; d = BIKES[BIKES[col] > 0].copy(); d["price"] = d[col]
    if inp["powertrain"] == "electric": d = d[d.fuel == "Electric"]
    elif inp["powertrain"] == "petrol": d = d[d.fuel == "Petrol"]
    if inp["license"] == "gearless": d = d[d.type == "Scooter"]
    return d
def reasons(r, inp, cat, p, readiness, t):
    cty = inp["country"]; reach = inp["height"] * 5; out = [f"{USE_LABEL[inp['use']]} with {STYLE_PHRASE[inp['style']]} style points to {cat} bikes ({p*100:.0f}% model confidence)."]
    out.append(f"Seat height {int(r.seat_mm)} mm is comfortable for your {inp['height']:g} cm." if r.seat_mm <= reach else f"Seat is {int(r.seat_mm - reach)} mm above your comfortable reach: practise at stops.")
    out.append(f"{money(r.price, cty)} uses {r.price / inp['budget'] * 100:.0f}% of your budget." if r.price <= inp["budget"] else f"{money(r.price - inp['budget'], cty)} over your budget (within the 10% stretch).")
    out.append(f"Skill readiness {readiness}%: {verdict(readiness).lower()} for your {inp['experience']} {'yr' if inp['experience'] == 1 else 'yrs'} of riding.")
    out.append(f"About {t['monthly_text']} a month to run at {inp['daily_km']} km/day.")
    if inp["pillion"]: out.append("Enough power for a pillion rider." if r.hp >= 8 else "Low power for a pillion rider.")
    if inp["road"] == "hills": out.append("Good torque for hills." if r.hp >= 15 else "Modest power: hills will be slow.")
    if inp["road"] == "highway": out.append("Comfortable highway cruiser." if r.hp >= 10 else "Under-powered for sustained highway speeds.")
    return out
def _safety(d, inp):
    if inp["experience"] < 2: return d[(d.cc <= 700) & (d.hp <= 75)]
    if inp["experience"] < 5: return d[d.hp <= 125]
    return d
def _score(d, inp, budget, ul, reach):
    d = d.copy()
    d["fit"] = 100 - ((d.seat_mm - reach).clip(lower=0) * 0.5) - ((d.weight_kg - inp["weight"] * 3.2).clip(lower=0) * 0.15) - ((d.price - budget).clip(lower=0) / budget * 40)
    d["raw"] = d.fit - ((ul - d.hp.apply(power_level) - 0.5).clip(lower=0) * 8) + 10 * (d.price / budget).clip(upper=1) + d.hp * 0.02
    if inp["pillion"]: d["raw"] += (d.hp >= 8).map({True: 3, False: -3})
    if inp["road"] == "highway": d["raw"] -= (d.hp < 10) * 10
    if inp["road"] == "hills": d["raw"] += (d.hp >= 15) * 2 - (d.hp < 8) * 4
    if inp["road"] == "city": d["raw"] -= (d.weight_kg > 220) * 5
    return d
def _card(r, inp, cat, p):
    rows, readiness = evaluate(r, inp["experience"]); t = tco(r, inp["country"], inp["daily_km"])
    card = bike_view(r, inp["country"])
    card.update({"match": round(max(40, min(99, p * 50 + r.fit * 0.5))), "readiness": readiness, "verdict": verdict(readiness), "tco": t,
                 "reasons": reasons(r, inp, cat, p, readiness, t), "gear": gear_for(cat, inp["country"]), "pillion_ok": bool(r.hp >= 8)})
    return card
def recommend(inp, limit=6):
    """Return at least `limit` distinct in-budget bikes (when the catalogue has that many after safety filters)."""
    C = COUNTRIES[inp["country"]]; budget = inp["budget"]
    X = prep(pd.DataFrame([{**inp, "budget": budget / C["per_usd"]}]))
    proba = sorted(zip(get_model().classes_, get_model().predict_proba(X)[0]), key=lambda t: -t[1])
    mk = market(inp); out = []; seen = set()
    avail = set(mk.category); tot = sum(p for c, p in proba if c in avail)
    if 0 < tot < 0.999: proba = [(c, p / tot) for c, p in proba if c in avail]
    pmap = dict(proba); cats = {c: round(float(p) * 100, 1) for c, p in proba[:3]}
    ul = user_level(inp["experience"]); reach = inp["height"] * 10 * 0.50
    pool = _safety(mk[mk.price <= budget * 1.1], inp)
    if pool.empty: return [], cats
    scored = _score(pool, inp, budget, ul, reach)
    def take(rows, p_for_cat=None):
        for _, r in rows.iterrows():
            if r.model in seen: continue
            cat = r.category; p = p_for_cat if p_for_cat is not None else pmap.get(cat, 0.05)
            seen.add(r.model); out.append(_card(r, inp, cat, p))
            if len(out) >= limit: return True
        return False
    for cat, p in proba:
        d = scored[scored.category == cat]
        if d.empty: continue
        if take(d.sort_values("raw", ascending=False).head(3), p): break
    if len(out) < limit: take(scored.sort_values("raw", ascending=False))
    return sorted(out, key=lambda x: -x["match"])[:limit], cats
def budget_search(country, lo, hi, limit=None):
    """All bikes whose list price sits in [lo, hi], ranked by value in the band. Fast: no ML or TCO."""
    col = COUNTRIES[country]["price_col"]
    d = BIKES[(BIKES[col] > 0) & (BIKES[col] >= lo) & (BIKES[col] <= hi)].copy()
    if d.empty: return [], 0
    d["price"] = d[col]
    mid = (lo + hi) / 2
    span = max(hi - lo, 1)
    d["rank"] = 1 - (d.price - mid).abs() / span + d.hp * 0.001 - d.weight_kg * 0.0002
    d = d.sort_values(["rank", "price"], ascending=[False, True])
    n = int(len(d)); out = []
    for _, r in (d if limit is None else d.head(limit)).iterrows():
        v = bike_view(r, country); v["budget_fit"] = round(max(50, min(99, 100 - abs(r.price - hi) / hi * 40)), 1) if hi else 50
        out.append(v)
    return out, n

def diagnose(inp):
    """Why did we find nothing? Returns (feasible, message). feasible=True means a bike exists that passes all filters."""
    cty = inp["country"]; name = COUNTRIES[cty]["name"]; mk = market(inp)
    if mk.empty:
        what = "electric" if inp["powertrain"] == "electric" else "petrol" if inp["powertrain"] == "petrol" else "gearless" if inp["license"] == "gearless" else "matching"
        return False, f"No {what} bikes are listed for {name} yet. Try another country or set that filter to Any."
    d = mk[mk.price <= inp["budget"] * 1.1]
    if d.empty: return False, f"The cheapest bike matching your filters costs {money(mk.price.min(), cty)}. Raise your budget or relax a filter."
    if inp["experience"] < 2: d = d[(d.cc <= 700) & (d.hp <= 75)]
    elif inp["experience"] < 5: d = d[d.hp <= 125]
    if d.empty: return False, "For safety, riders with under 2 years of experience are limited to bikes up to 700 cc / 75 hp (under 5 years: 125 hp). Raise your budget or pick a smaller bike."
    return True, ""
