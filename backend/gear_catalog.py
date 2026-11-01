"""Riding-gear planner. gear.csv is the catalogue (edit in Excel). Prices are estimates: verify before buying.
Availability: an item only appears for countries listed in its sold_in column. We cannot check live stock,
so every item comes with search links for e-commerce sites and, when a city is given, a local-store search."""
import os, re, pandas as pd
from urllib.parse import quote_plus
from currency import COUNTRIES, money
PATH = os.environ.get("MOTOMATCH_GEAR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "gear.csv"))
GEAR = pd.read_csv(PATH)
TIERS = ["premium", "mid", "value"]          # preference order: best affordable tier first
SPLIT = {"helmet": .25, "jacket": .25, "pants": .15, "boots": .15, "gloves": .10, "back_protector": .10}
LABEL = {"helmet": "Helmet", "jacket": "Jacket", "pants": "Pants", "boots": "Boots", "gloves": "Gloves", "back_protector": "Back protector"}
STYLES = {"sports", "commuter", "touring", "adventure"}
def _links(name, country, city):
    q = quote_plus(name)
    if country == "IN": out = [{"site": "Amazon.in", "url": f"https://www.amazon.in/s?k={q}"}, {"site": "Flipkart", "url": f"https://www.flipkart.com/search?q={q}"}]
    else: out = [{"site": "Amazon.com", "url": f"https://www.amazon.com/s?k={q}"}, {"site": "RevZilla", "url": f"https://www.revzilla.com/search?query={q}"}]
    if city: out.append({"site": f"Stores in {city}", "url": f"https://www.google.com/maps/search/{quote_plus('motorcycle riding gear ' + city)}"})
    return out
def _items(country, style):
    d = GEAR[GEAR.sold_in.str.split().apply(lambda s: country in s)]
    wants = {style, "all"} | ({"commuter"} if style == "commuter" else set())
    return d[d.styles.apply(lambda s: bool(set(s.split()) & wants))]
def plan(country, budget, style="commuter", city=""):
    """Split the budget across the kit and pick the best tier each item can afford."""
    C = COUNTRIES[country]; col = "price_inr" if country == "IN" else "price_usd"
    city = re.sub(r"[^\w\s,.-]", "", city or "").strip()[:60]
    cat = _items(country, style)
    kinds = [k for k in SPLIT if k != "back_protector" or style in ("sports", "adventure")]
    weight = sum(SPLIT[k] for k in kinds)
    kit = []
    for k in kinds:
        opts = cat[cat.item_type == k].copy()
        if opts.empty: continue
        alloc = budget * SPLIT[k] / weight
        opts["tier_rank"] = opts.tier.map({t: i for i, t in enumerate(TIERS)})
        fits = opts[opts[col] <= alloc].sort_values(["tier_rank", col], ascending=[True, False])
        pick = fits.iloc[0] if len(fits) else opts.sort_values(col).iloc[0]
        kit.append({"type": k, "label": LABEL[k], "allocation": round(alloc), "allocation_text": money(alloc, country),
                    "item": _view(pick, country, city), "within_allocation": bool(len(fits)),
                    "options": [_view(r, country, city) for _, r in opts.sort_values(col).iterrows()]})
    total = sum(x["item"]["price"] for x in kit)
    minimum = sum(min(o["price"] for o in x["options"]) for x in kit)
    return {"country": country, "budget": budget, "budget_text": money(budget, country), "style": style, "city": city,
            "kit": kit, "total": total, "total_text": money(total, country), "remaining": round(budget - total),
            "remaining_text": money(budget - total, country), "fits": total <= budget, "minimum_text": money(minimum, country),
            "minimum": minimum, "note": "Prices are estimates. Stock and local availability are not checked: use the links to confirm."}
def _view(r, country, city):
    col = "price_inr" if country == "IN" else "price_usd"; price = float(r[col])
    return {"name": r["name"], "brand": r.example_brand, "tier": r.tier, "price": round(price), "price_text": money(price, country),
            "protection": r.protection, "ce_rated": r.ce_rated == "yes", "links": _links(f"{r.example_brand} {r['name']}", country, city)}
