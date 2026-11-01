import unittest, json
from tests.base import Base, PROFILE
import evaluate, engine
from bikes import BIKES
from currency import COUNTRIES
class Recommend(Base):
    def test_beginner_india_gets_safe_affordable_bikes(self):
        h = self.reg(); d = self.rec(h).get_json()
        self.assertGreaterEqual(len(d["bikes"]), 2)
        for b in d["bikes"]:
            self.assertLessEqual(b["price"], 100000 * 1.1); self.assertLessEqual(b["cc"], 700); self.assertLessEqual(b["hp"], 75)
            for k in ("reasons", "tco", "gear", "readiness", "match", "slug", "price_text", "engine", "efficiency", "saved"): self.assertIn(k, b)
            self.assertTrue(40 <= b["match"] <= 99); self.assertTrue(0 <= b["readiness"] <= 100); self.assertGreaterEqual(len(b["reasons"]), 4)
    def test_experienced_track_rider_gets_premium_sports(self):
        h = self.reg(); d = self.rec(h, experience=9, budget=2500000, use="track", style="sporty").get_json()
        self.assertIn(d["bikes"][0]["model"], {"S 1000 RR", "Panigale V2"}); self.assertTrue(all(b["hp"] >= 90 for b in d["bikes"][:2]))
    def test_gearless_and_electric_filters(self):
        h = self.reg(); d = self.rec(h, license="gearless", budget=200000).get_json(); self.assertTrue(all(b["type"] == "Scooter" for b in d["bikes"]))
        d = self.rec(h, powertrain="electric", budget=200000, style="relaxed").get_json(); self.assertTrue(all(b["fuel"] == "Electric" for b in d["bikes"]))
        d = self.rec(h, powertrain="petrol", budget=200000, style="relaxed").get_json(); self.assertTrue(all(b["fuel"] == "Petrol" for b in d["bikes"]))
    def test_usa_market_and_currency(self):
        h = self.reg(); d = self.rec(h, country="US", budget=9000, experience=6, use="touring", style="relaxed").get_json()
        self.assertTrue(all(b["price_text"].startswith("$") for b in d["bikes"])); self.assertTrue(all(BIKES[BIKES.model == b["model"]].iloc[0].price_usd > 0 for b in d["bikes"]))
        india = self.rec(h, budget=2500000, experience=9).get_json(); self.assertTrue(all(b["price_text"].startswith("₹") for b in india["bikes"]))
    def test_clear_messages_when_nothing_fits(self):
        h = self.reg()
        r = self.rec(h, country="US", powertrain="electric", budget=9000); self.assertEqual(r.status_code, 404); self.assertIn("No electric bikes are listed for USA", r.get_json()["error"])
        r = self.rec(h, budget=50000); self.assertEqual(r.status_code, 404); self.assertIn("cheapest", r.get_json()["error"].lower().replace("cheapest", "cheapest"))
        r = self.rec(h, experience=0, budget=3000000, use="track", style="sporty", license="any"); self.assertEqual(r.status_code, 200, "beginners still get safe bikes within a big budget")
    def test_bad_input_is_rejected_not_crashed(self):
        h = self.reg()
        for over in [{"height": "abc"}, {"height": "nan"}, {"height": "inf"}, {"weight": None}, {"budget": ""}, {"use": "flying"}, {"style": "x"}, {"country": "XX"}, {"road": "moon"}, {"license": "x"}, {"powertrain": "x"}, {"experience": "many"}]:
            self.assertEqual(self.rec(h, **over).status_code, 400, over)
        self.assertEqual(self.c.post("/api/recommend", headers=h, json=[1, 2]).status_code, 400); self.assertEqual(self.c.post("/api/recommend", headers=h, data="x", content_type="text/plain").status_code, 400)
    def test_extreme_values_are_clamped(self):
        h = self.reg(); r = self.rec(h, height=99999, weight=1, experience=500, budget=10 ** 12); self.assertIn(r.status_code, (200, 404))
    def test_history_lifecycle_and_isolation(self):
        a = self.reg("alice"); b = self.reg("bob"); self.rec(a); self.rec(a, experience=8, budget=2500000, use="track", style="sporty"); self.rec(b)
        h = self.c.get("/api/history", headers=a).get_json(); self.assertEqual(len(h), 2); self.assertEqual(h[0]["inputs"]["use"], "track"); self.assertEqual(len(self.c.get("/api/history", headers=b).get_json()), 1)
        self.c.delete(f"/api/history?id={h[0]['id']}", headers=b); self.assertEqual(len(self.c.get("/api/history", headers=a).get_json()), 2, "bob cannot delete alice's row")
        self.c.delete(f"/api/history?id={h[0]['id']}", headers=a); self.assertEqual(len(self.c.get("/api/history", headers=a).get_json()), 1)
        self.c.delete("/api/history", headers=a); self.assertEqual(self.c.get("/api/history", headers=a).get_json(), []); self.assertEqual(len(self.c.get("/api/history", headers=b).get_json()), 1)
    def test_no_constraint_violations_on_random_riders(self):
        r = evaluate.constraint_check(n=200, seed=11); self.assertEqual(r["constraint_violations"], 0); self.assertEqual(r["failures_bike_existed_but_none_returned"], 0)
    def test_pillion_and_road_change_ranking_inputs(self):
        h = self.reg(); a = self.rec(h, experience=4, budget=400000, pillion=True, road="highway").get_json()["bikes"]; self.assertTrue(all(b["hp"] >= 10 for b in a[:2]))
        self.assertTrue(any("pillion" in r.lower() for r in a[0]["reasons"]))
class SearchGapCompare(Base):
    def test_search_filters(self):
        h = self.reg(); g = lambda q: self.c.get("/api/bikes?" + q, headers=h).get_json()
        self.assertEqual([b["model"] for b in g("q=ather")], ["Ather 450X"]); self.assertTrue(all(b["category"] == "Scooter" for b in g("category=scooter")))
        self.assertTrue(all(b["fuel"] == "Electric" for b in g("fuel=electric"))); self.assertEqual(len(g("country=IN")), int((BIKES.price_inr > 0).sum())); self.assertEqual(len(g("country=US")), int((BIKES.price_usd > 0).sum()))
        self.assertEqual(len(g("country=ZZ")), len(g("country=IN")), "unknown country falls back to India"); self.assertEqual(g("q=zzzzzz"), []); self.assertTrue(all("ducati" in b["brand"].lower() for b in g("q=DUCATI")))
        self.assertEqual(g("q=%25%27%22%3Cscript%3E"), [])
    def test_skillgap_works_for_every_bike_everywhere(self):
        h = self.reg()
        for cty in ("IN", "US"):
            col = COUNTRIES[cty]["price_col"]
            for m in BIKES[BIKES[col] > 0].model:
                for exp in (0, 4, 15):
                    r = self.post("/api/skillgap", h, model=m, **{**PROFILE, "country": cty, "experience": exp, "budget": 500000 if cty == "IN" else 9000}); self.assertEqual(r.status_code, 200, (m, cty)); d = r.get_json()
                    self.assertTrue(0 <= d["readiness"] <= 100); self.assertEqual(not d["roadmap"]["phases"], max(s["gap"] for s in d["skills"]) == 0)
                    if d["roadmap"]["phases"]: self.assertEqual(d["roadmap"]["phases"][0]["phase"], "Foundation"); self.assertEqual(d["roadmap"]["phases"][-1]["phase"], "Graduation ride")
                    self.assertTrue(d["tco"]["total3"] >= d["tco"]["on_road"] > 0)
    def test_skillgap_monotonic_in_experience(self):
        h = self.reg(); r = [self.post("/api/skillgap", h, model="Panigale V2", **{**PROFILE, "experience": e, "budget": 3000000}).get_json()["readiness"] for e in (0, 3, 6, 10, 20)]
        self.assertEqual(r, sorted(r)); self.assertEqual(r[-1], 100)
    def test_skillgap_extras_and_errors(self):
        h = self.reg(); d = self.post("/api/skillgap", h, model="Classic 350", **{**PROFILE, "license": "gearless", "pillion": True, "budget": 300000}).get_json()
        self.assertTrue(any(f["check"] == "Licence" and f["status"] == "bad" for f in d["fit"])); self.assertTrue(any(f["check"] == "Pillion" for f in d["fit"]))
        self.assertEqual(self.post("/api/skillgap", h, model="Nope", **PROFILE).status_code, 404); self.assertEqual(self.post("/api/skillgap", h, model="Activa 6G", **{**PROFILE, "country": "US"}).status_code, 404)
        self.assertEqual(self.post("/api/skillgap", h, **PROFILE).status_code, 400)
    def test_cost_model_electric_is_cheaper_to_run(self):
        h = self.reg(); a = self.post("/api/skillgap", h, model="Ather 450X", **{**PROFILE, "budget": 300000}).get_json()["tco"]; b = self.post("/api/skillgap", h, model="Activa 6G", **{**PROFILE, "budget": 300000}).get_json()["tco"]
        self.assertLess(a["per_km"], b["per_km"] / 3); self.assertLess(a["monthly"], b["monthly"])
    def test_compare(self):
        h = self.reg(); p = {**PROFILE, "budget": 300000}
        r = self.post("/api/compare", h, models=["Activa 6G", "Ather 450X", "Jupiter 110"], **p); self.assertEqual(r.status_code, 200); self.assertEqual(len(r.get_json()["bikes"]), 3)
        for models in (["Activa 6G"], ["Activa 6G"] * 2, ["A", "B", "C", "D"], "Activa 6G", None): self.assertEqual(self.post("/api/compare", h, models=models, **p).status_code, 400, models)
        self.assertEqual(self.post("/api/compare", h, models=["Activa 6G", "Nope"], **p).status_code, 404); self.assertEqual(self.post("/api/compare", h, models=["Activa 6G", "Ather 450X"], **{**p, "country": "US"}).status_code, 404)
class Wishlist(Base):
    def test_wishlist_lifecycle(self):
        a = self.reg("alice"); b = self.reg("bob"); w = lambda c, **q: c.get("/api/wishlist?country=" + q.get("country", "IN"), headers=a if c is self.c else b).get_json()
        self.assertEqual(self.post("/api/wishlist", a, model="Activa 6G", country="IN").status_code, 200); self.post("/api/wishlist", a, model="Activa 6G", country="IN")
        self.assertEqual([x["model"] for x in self.c.get("/api/wishlist?country=IN", headers=a).get_json()], ["Activa 6G"], "adding twice keeps one row")
        self.assertEqual(self.c.get("/api/wishlist?country=IN", headers=b).get_json(), [], "other users cannot see it"); self.assertEqual(self.c.get("/api/wishlist?country=US", headers=a).get_json(), [])
        self.assertTrue(self.rec(a).get_json()["bikes"][0]["saved"] in (True, False)); self.assertTrue(any(x["saved"] for x in self.c.get("/api/bikes?q=activa", headers=a).get_json()))
        self.c.delete("/api/wishlist?model=Activa 6G&country=IN", headers=b); self.assertEqual(len(self.c.get("/api/wishlist?country=IN", headers=a).get_json()), 1, "bob cannot delete alice's bike")
        self.c.delete("/api/wishlist?model=Activa 6G&country=IN", headers=a); self.assertEqual(self.c.get("/api/wishlist?country=IN", headers=a).get_json(), [])
        self.assertEqual(self.post("/api/wishlist", a, model="Nope", country="IN").status_code, 404); self.assertEqual(self.post("/api/wishlist", a, model="Activa 6G", country="US").status_code, 404)
class FeedbackEvents(Base):
    def test_feedback_upsert_and_validation(self):
        h = self.reg(); import sqlite3
        self.assertEqual(self.post("/api/feedback", h, model="Activa 6G", country="IN", helpful=True, inputs=PROFILE).status_code, 200); self.post("/api/feedback", h, model="Activa 6G", country="IN", helpful=False, inputs=PROFILE)
        rows = sqlite3.connect(self.app.config["DB_PATH"]).execute("SELECT helpful, category FROM feedback").fetchall(); self.assertEqual(rows, [(0, "Scooter")])
        for bad in [dict(model="Nope", helpful=True), dict(model="Activa 6G", helpful="yes"), dict(model="Activa 6G"), dict(model="Activa 6G", helpful=True, inputs={"height": "x"})]: self.assertEqual(self.post("/api/feedback", h, country="IN", **bad).status_code, 400, bad)
    def test_events_whitelist(self):
        h = self.reg(); self.assertEqual(self.post("/api/event", h, name="share").status_code, 200); self.assertEqual(self.post("/api/event", h, name="drop table").status_code, 400)
if __name__ == "__main__": unittest.main()
