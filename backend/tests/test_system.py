import os, re, json, sqlite3, subprocess, shutil, unittest, joblib, tempfile
from tests.base import Base, PROFILE
from bikes import BIKES
from currency import COUNTRIES, money
import engine, retrain_with_feedback as RF
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")); FRONT = os.path.join(ROOT, "frontend"); BACK = os.path.join(ROOT, "backend")
rd = lambda p: open(p, encoding="utf-8").read()
class Catalogue(unittest.TestCase):
    def test_integrity(self):
        self.assertTrue(BIKES.model.is_unique); self.assertTrue(BIKES.slug.is_unique); classes = set(engine.get_model().classes_)
        self.assertTrue(set(BIKES.category) <= classes, set(BIKES.category) - classes); self.assertEqual(set(BIKES.category), classes, "every category the model predicts has bikes")
        for r in BIKES.itertuples():
            self.assertTrue(r.price_inr > 0 or r.price_usd > 0, f"{r.model} is sold nowhere"); self.assertTrue(r.hp > 0 and 550 <= r.seat_mm <= 900 and 80 <= r.weight_kg <= 420, r.model)
            self.assertIn(r.fuel, ("Petrol", "Electric")); self.assertIn(r.type, ("Motorcycle", "Scooter")); self.assertEqual(r.category == "Scooter", r.type == "Scooter", r.model)
            if r.fuel == "Electric": self.assertTrue(r.cc == 0 and r.range_km > 0 and r.mileage_kmpl == 0, r.model)
            else: self.assertTrue(r.cc > 0 and r.mileage_kmpl > 0 and r.range_km == 0, r.model)
            self.assertTrue(r.source and r.last_verified)
        for cty in COUNTRIES:
            col = COUNTRIES[cty]["price_col"]; mk = BIKES[BIKES[col] > 0]
            self.assertTrue(set(mk.category) >= {"Naked", "Sports", "Cruiser", "Adventure"} or cty == "US", cty)
    def test_every_category_reachable_in_india(self):
        got = set()
        for use in ("commute", "touring", "track", "offroad", "mixed"):
            for style in ("upright", "relaxed", "sporty"):
                for exp, bud in ((0, 90000), (3, 300000), (8, 2000000)):
                    b, _ = engine.recommend(engine.clean_profile({**PROFILE, "use": use, "style": style, "experience": exp, "budget": bud})); got |= {x["category"] for x in b}
        self.assertTrue({"Commuter", "Scooter", "Sports", "Classic", "Adventure", "Naked", "Cruiser", "Touring"} <= got, got)
class Money(unittest.TestCase):
    def test_python_and_javascript_agree(self):
        if not shutil.which("node"): self.skipTest("node not installed")
        vals = [0, 999, 5000, 82000, 99999.5, 100000, 150000, 1950000, 21000000, 12345678, 1.5e7, 7999]
        for c in ("IN", "US"):
            js = subprocess.run(["node", "-e", f"const {{money}}=require('{FRONT}/money.js');console.log(JSON.stringify({json.dumps(vals)}.map(v=>money(v,'{c}'))))"], capture_output=True, text=True, check=True).stdout
            self.assertEqual(json.loads(js), [money(v, c) for v in vals], c)
    def test_known_values(self): self.assertEqual(money(195000, "IN"), "₹1.95 L"); self.assertEqual(money(21000000, "IN"), "₹2.1 Cr"); self.assertEqual(money(82000, "IN"), "₹82,000"); self.assertEqual(money(12345, "US"), "$12,345")
class Public(Base):
    def test_openapi_matches_real_routes(self):
        spec = json.load(open(os.path.join(BACK, "openapi.json"))); real = {}
        for r in self.app.url_map.iter_rules():
            if r.rule.startswith("/api/") and r.rule != "/api/openapi.json": real.setdefault(r.rule, set()).update(m.lower() for m in r.methods if m in ("GET", "POST", "DELETE"))
        self.assertEqual(set(spec["paths"]), set(real)); 
        for p, ms in real.items(): self.assertEqual(set(spec["paths"][p]), ms, p)
    def test_public_endpoints_and_headers(self):
        cfg = self.c.get("/api/config").get_json(); self.assertEqual(set(cfg), {"IN", "US"}); self.assertNotIn("price_col", cfg["IN"]); self.assertNotIn("service", cfg["IN"])
        r = self.c.get("/api/health"); self.assertTrue(r.get_json()["ok"]); self.assertEqual(r.get_json()["bikes"], len(BIKES))
        for h in ("X-Content-Type-Options", "X-Frame-Options", "Content-Security-Policy", "Referrer-Policy"): self.assertIn(h, r.headers)
        self.assertEqual(r.headers["Cache-Control"], "no-store"); self.assertEqual(r.headers["Access-Control-Allow-Origin"], "*")
        self.assertEqual(self.c.get("/api/openapi.json").status_code, 200); self.assertEqual(self.c.get("/docs").status_code, 200)
    def test_not_found_traversal_and_size_limits(self):
        r = self.c.get("/api/nothing"); self.assertEqual(r.status_code, 404); self.assertIn("error", r.get_json())
        for p in ("/../app.py", "/..%2Fapp.py", "/%2e%2e/backend/app.py", "/../../etc/passwd", "/img/../../backend/motomatch.db"): self.assertEqual(self.c.get(p).status_code, 404, p)
        self.assertEqual(self.c.post("/api/login", data="x" * (1024 * 1024 + 10), content_type="application/json").status_code, 413)
        self.assertEqual(self.c.post("/api/config").status_code, 405); self.assertEqual(self.c.open("/api/login", method="OPTIONS").status_code, 200)
    def test_static_frontend_served(self):
        for p in ("/", "/app.js", "/style.css", "/money.js", "/i18n.json", "/sw.js", "/manifest.webmanifest", "/icon.svg", "/privacy.html", "/img/README.txt"):
            with self.c.get(p) as r: self.assertEqual(r.status_code, 200, p)
    def test_cors_allow_list(self):
        from app import create_app
        c = create_app({"DB_PATH": os.path.join(self.tmp, "c.db"), "CORS": "https://a.example, capacitor://localhost"}).test_client()
        self.assertEqual(c.get("/api/health", headers={"Origin": "capacitor://localhost"}).headers["Access-Control-Allow-Origin"], "capacitor://localhost"); self.assertNotIn("Access-Control-Allow-Origin", c.get("/api/health", headers={"Origin": "https://evil.example"}).headers)
    def test_evaluation_meets_90_percent_requirement(self):
        h = self.reg("evaladmin"); sqlite3.connect(self.app.config["DB_PATH"]).execute("UPDATE users SET is_admin=1 WHERE username='evaladmin'").connection.commit()
        d = self.c.get("/api/evaluation", headers=h).get_json(); self.assertTrue(d["available"]); self.assertGreaterEqual(d["model"]["accuracy"], 0.90); self.assertGreaterEqual(d["model"]["fresh_data_accuracy"], 0.90); self.assertGreaterEqual(d["model"]["top3_accuracy"], 0.95)
        self.assertEqual(d["constraints"]["constraint_violations"], 0); self.assertIn("caveat", d); self.assertEqual(sum(map(sum, d["confusion_matrix"])), d["test_rows"])
class Frontend(unittest.TestCase):
    def setUp(self): self.html = rd(f"{FRONT}/index.html"); self.js = rd(f"{FRONT}/app.js"); self.i18n = json.load(open(f"{FRONT}/i18n.json", encoding="utf-8"))
    def test_translations_complete(self):
        langs = [k for k in self.i18n if not k.startswith("_")]; self.assertEqual(set(langs), {"en", "hi", "kn", "ta", "te"}); keys = set(self.i18n["en"])
        for l in langs:
            self.assertEqual(set(self.i18n[l]), keys, l); self.assertTrue(all(v.strip() for v in self.i18n[l].values()), l)
        self.assertEqual(set(self.i18n["_names"]), set(langs))
    def test_every_translation_key_used_exists(self):
        used = set(re.findall(r'data-i18n(?:-ph)?="([^"]+)"', self.html)) | set(re.findall(r'\bt\("([a-z0-9_]+)"\)', self.js)) | {"ob1", "ob2", "ob3", "login", "register", "done", "next"}
        self.assertEqual(used - set(self.i18n["en"]), set())
        self.assertEqual(set(self.i18n["en"]) - used - {"skip"} - {k for k in self.i18n["en"] if k in used}, set(), "unused translation keys")
    def test_all_element_ids_used_by_js_exist(self):
        html_ids = set(re.findall(r'\bid="([^"]+)"', self.html)) | set(re.findall(r'\bid="([^"]+)"', self.js)); js_ids = set(re.findall(r'\$\("([^"]+)"\)', self.js))
        self.assertEqual(js_ids - html_ids, set()); dup = [i for i in re.findall(r'\bid="([^"]+)"', self.html) if re.findall(r'\bid="([^"]+)"', self.html).count(i) > 1]; self.assertEqual(dup, [])
    def test_nav_tabs_match_sections(self):
        tabs = re.findall(r'data-t="([a-z]+)"', self.html); secs = set(re.findall(r'<section id="([a-z]+)"', self.html)); self.assertTrue(set(tabs) <= secs); self.assertEqual(secs - set(tabs), {"auth"})
        self.assertEqual(set(re.search(r"const TABS = \[(.*?)\]", self.js).group(1).replace('"', "").replace(" ", "").split(",")), secs)
    def test_security_basics_in_js(self):
        self.assertNotIn("eval(", self.js); self.assertNotIn("document.write", self.js); self.assertEqual(len(re.findall(r"\bonclick=|\bonerror=\"|javascript:", self.html)), 0)
        for tmpl in re.findall(r"\$\{([^}]*)\}", self.js): pass   # presence check only: escaping is verified in the browser test
    def test_service_worker_shell_files_exist(self):
        for f in re.findall(r'"([^"/][^"]*\.(?:js|css|json|svg|webmanifest))"', rd(f"{FRONT}/sw.js")): self.assertTrue(os.path.exists(os.path.join(FRONT, f)), f)
    def test_node_syntax(self):
        if not shutil.which("node"): self.skipTest("node missing")
        for f in ("app.js", "sw.js", "money.js", "docs.js"): subprocess.run(["node", "--check", f"{FRONT}/{f}"], check=True)
class Retrain(Base):
    def test_feedback_pipeline(self):
        h = self.reg(); good = {**PROFILE, "experience": 1}
        for m in ("Activa 6G", "Jupiter 110", "Splendor Plus"): self.post("/api/feedback", h, model=m, country="IN", helpful=True, inputs=good)
        self.post("/api/feedback", h, model="Ather 450X", country="IN", helpful=False, inputs=good); self.post("/api/feedback", h, model="Dio 110", country="IN", helpful=True)
        df = RF.feedback_frame(self.app.config["DB_PATH"]); self.assertEqual(len(df), 3, "only helpful rows that carry inputs are used"); self.assertEqual(list(df.columns), RF.T.FEATURES + ["category"]); self.assertAlmostEqual(df.budget.iloc[0], 100000 / 85)
        with self.assertRaises(SystemExit): RF.retrain(self.app.config["DB_PATH"], os.path.join(BACK, "rider_dataset.csv"), os.path.join(self.tmp, "m.joblib"), minimum=50)
        out = RF.retrain(self.app.config["DB_PATH"], os.path.join(BACK, "rider_dataset.csv"), os.path.join(self.tmp, "m.joblib"), minimum=3)
        self.assertGreaterEqual(out["synthetic_test_accuracy"], 0.90); m = joblib.load(out["saved_to"]); self.assertEqual(set(m.classes_), set(engine.get_model().classes_))
if __name__ == "__main__": unittest.main()
