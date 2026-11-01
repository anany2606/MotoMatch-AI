"""Skill-gap engine. Levels: 1 Beginner, 2 Novice, 3 Intermediate, 4 Advanced, 5 Expert.
Rule-of-thumb heuristics for guidance, not a validated safety standard."""
import math
from bikes import BIKES
from currency import COUNTRIES, money
from costs import tco
from gear import gear_for
from view import bike_view
LABEL = ["", "Beginner", "Novice", "Intermediate", "Advanced", "Expert"]
CORNER = {"Sports": 5, "Naked": 4, "Scrambler": 3, "Adventure": 3, "Touring": 3, "Cruiser": 2, "Classic": 2, "Commuter": 1, "Scooter": 1}
def user_level(exp): return min(5.0, 1 + exp * 0.45)          # 0 yrs -> 1.0, 10 yrs -> 5.0
def power_level(hp): return 1 if hp <= 30 else 2 if hp <= 50 else 3 if hp <= 80 else 4 if hp <= 120 else 5
def weight_level(w, seat):
    lv = 1 if w <= 180 else 2 if w <= 210 else 3 if w <= 240 else 4 if w <= 300 else 5
    return min(5, lv + (1 if seat >= 845 else 0))
def skills_for(b):
    p = power_level(b.hp); w = weight_level(b.weight_kg, b.seat_mm)
    s = [("Throttle & clutch control" if b.type != "Scooter" else "Throttle & balance control", p, "Practise smooth starts and holding steady throttle in an empty parking lot."),
         ("Braking & emergency stops", p, "Practise progressive front+rear braking and stopping from 40 km/h in a straight line."),
         ("Low-speed balance & manoeuvring", w, "Practise slow-speed figure-8s, U-turns and parking."),
         ("Cornering & lean control", max(1, min(5, round(0.4 * CORNER[b.category] + 0.6 * p))), "Take a cornering clinic; look through the turn and lean in smoothly.")]
    if b.category == "Adventure": s.append(("Off-road & loose-surface riding", 4 if b.hp > 100 else 3, "Take an off-road skills course; start on gravel, then dirt tracks."))
    if b.category == "Scrambler": s.append(("Off-road & loose-surface riding", 2, "Practise on easy gravel roads with a friend."))
    if b.category in ("Touring", "Adventure"): s.append(("Highway & long-distance riding", 4 if b.hp > 100 else 3, "Build up to 200+ km days; practise lane positioning, wind and fatigue management."))
    return s
def evaluate(b, exp):
    ul = user_level(exp); rows = []
    for name, req, tip in skills_for(b):
        cur = round(min(5.0, max(1.0, ul * 0.6) if "Off-road" in name else ul), 1)
        rows.append({"skill": name, "required": req, "current": cur, "gap": round(max(0, req - cur), 1), "tip": tip})
    return rows, round(100 * sum(min(r["current"], r["required"]) for r in rows) / sum(r["required"] for r in rows))
def verdict(r): return "Ready to ride" if r >= 90 else "Almost ready" if r >= 75 else "Needs structured training" if r >= 55 else "Too big a step: start smaller"
def roadmap(rows, structured_years, hours_per_week=4):
    gaps = [r for r in rows if r["gap"] > 0]
    if not gaps: return {"total_weeks": 0, "phases": []}
    total = min(156, max(4, math.ceil(structured_years * 52))); sg = sum(r["gap"] for r in gaps)
    ph = [{"phase": "Foundation", "start": 1, "weeks": 1, "tasks": ["Enrol in a certified rider-training course in your city", "Buy the minimum riding gear listed for this bike"]}]; wk = 2
    for r in sorted(gaps, key=lambda r: -r["gap"]):
        w = max(2, round(total * r["gap"] / sg))
        ph.append({"phase": r["skill"], "start": wk, "weeks": w, "tasks": [r["tip"], f"Practise about {w * hours_per_week} hours across these {w} weeks", "Self-check: repeat without mistakes in 5 sessions in a row"]}); wk += w
    ph.append({"phase": "Graduation ride", "start": wk, "weeks": 1, "tasks": ["Test-ride this bike with an experienced rider", "Re-run the skill-gap check in the app"]})
    return {"total_weeks": wk, "phases": ph}
def analyse(model, height, weight, exp, budget, country="IN", extras=None):
    extras = extras or {}; C = COUNTRIES[country]; col = C["price_col"]
    m = BIKES[(BIKES.model == model) & (BIKES[col] > 0)]
    if m.empty: return None
    b = m.iloc[0]; rows, ready = evaluate(b, exp); price = float(b[col])
    max_gap = max(r["gap"] for r in rows); structured = round(max_gap * 0.6, 1); casual = round(max_gap * 2.2, 1)
    reach = height * 10 * 0.50; seat_gap = int(b.seat_mm - reach)
    fit = [{"check": "Seat height", "status": "ok" if seat_gap <= 0 else "warn" if seat_gap <= 40 else "bad",
            "note": "Comfortable reach to the ground." if seat_gap <= 0 else "Tiptoe at stops: practise, or look for a lowering kit." if seat_gap <= 40 else "Too tall for you: hard to hold at stops. Consider a lower bike."},
           {"check": "Bike weight", "status": "ok" if b.weight_kg <= weight * 3.2 else "warn",
            "note": f"{int(b.weight_kg)} kg bike. " + ("Manageable for your build." if b.weight_kg <= weight * 3.2 else "Heavy for your build: practise picking up and pushing it.")},
           {"check": "Budget", "status": "ok" if price <= budget else "warn",
            "note": "Within budget." if price <= budget else f"About {money(price - budget, country)} above your budget."}]
    if extras.get("license") == "gearless" and b.type != "Scooter":
        fit.append({"check": "Licence", "status": "bad", "note": "You said your licence is gearless-only. This bike has gears: you would need a geared licence first."})
    if extras.get("pillion"):
        ok = b.hp >= 8; fit.append({"check": "Pillion", "status": "ok" if ok else "warn", "note": "Enough power to carry a passenger." if ok else "Low power: a passenger will make it slow on hills and highways."})
    steps = []
    for o in BIKES.itertuples():
        op = getattr(o, col)
        if o.model == model or op <= 0: continue
        _, rd = evaluate(o, exp)
        if rd >= 90 and op <= budget * 1.1 and o.hp < b.hp: steps.append((o.hp, o))
    steps = [{"model": o.model, "brand": o.brand, "hp": float(o.hp), "slug": o.slug, "price_text": money(getattr(o, col), country)} for _, o in sorted(steps, key=lambda t: -t[0])[:2]]
    bd = bike_view(b, country)
    return {"bike": bd, "readiness": ready, "verdict": verdict(ready), "skills": rows,
            "your_level": LABEL[round(user_level(exp))], "needed_level": LABEL[max(r["required"] for r in rows)],
            "time": {"structured_years": structured, "casual_years": casual, "practice_hours": int(structured * 52 * 4), "hours_per_week": 4},
            "fit": fit, "stepping_stones": steps, "roadmap": roadmap(rows, structured),
            "tco": tco(b, country, extras.get("daily_km", 20)), "gear": gear_for(b.category, country),
            "training_search_url": "https://www.google.com/maps/search/motorcycle+riding+school+near+me"}
