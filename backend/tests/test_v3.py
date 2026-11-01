"""v3 features: admin access, seeded admin login, hot launches, settings, gear, budget coverage."""
import os, sqlite3, subprocess, sys, unittest
from tests.base import Base
from bikes import BIKES
import gear_catalog
from currency import COUNTRIES
BACK = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ADMIN_USER, ADMIN_PW = "AnanyRider2926", "192663"

class Admin(Base):
    def setUp(self):
        super().setUp()
        # Seed the admin the same way an operator does, with the real script.
        subprocess.run([sys.executable, "create_admin.py", ADMIN_USER, ADMIN_PW], cwd=BACK, check=True,
                       env={**os.environ, "MOTOMATCH_DB": self.app.config["DB_PATH"]}, capture_output=True)
        self.admin = self.login(ADMIN_USER, ADMIN_PW)
    def login(self, u, p):
        r = self.c.post("/api/login", json={"username": u, "password": p}); self.assertEqual(r.status_code, 200, r.get_json())
        return {"Authorization": "Bearer " + r.get_json()["token"]}, r.get_json()

    def test_seeded_admin_logs_in_with_exact_credentials(self):
        h, body = self.login(ADMIN_USER, ADMIN_PW); self.assertTrue(body["is_admin"])
        self.assertEqual(self.c.get("/api/me", headers=h).get_json()["username"], ADMIN_USER.lower())
        self.assertEqual(self.c.get("/api/admin/settings", headers=h).status_code, 200)

    def test_wrong_password_and_unknown_user_are_reported_separately(self):
        self.assertIn("Wrong password", self.c.post("/api/login", json={"username": ADMIN_USER, "password": "192664"}).get_json()["error"])
        self.assertIn("No account", self.c.post("/api/login", json={"username": "nobody1", "password": "x"}).get_json()["error"])

    def test_policy_still_blocks_six_digit_passwords_for_normal_users(self):
        r = self.c.post("/api/register", json={"username": "plainuser", "password": "192663"}); self.assertEqual(r.status_code, 400)

    def test_basic_users_cannot_reach_admin_features(self):
        h = self.reg("basicrider", "basicpass1")
        self.assertEqual(self.c.get("/api/evaluation", headers=h).status_code, 403)
        self.assertEqual(self.c.get("/api/admin/settings", headers=h).status_code, 403)
        self.assertEqual(self.jp("/api/admin/settings", h, announcement="x").status_code, 403)
        self.assertEqual(self.jp("/api/posts", h, title="t", body="b").status_code, 403)
        self.assertEqual(self.c.get("/api/me", headers=h).get_json()["is_admin"], False)

    def test_admin_settings_are_public_for_reading_only(self):
        self.jp("/api/admin/settings", self.admin[0], announcement="Ride safe", show_hot_launches=True, gear_enabled=False)
        pub = self.c.get("/api/settings").get_json()
        self.assertEqual(pub["announcement"], "Ride safe"); self.assertFalse(pub["gear_enabled"])
        self.assertNotIn("anything", pub)
        self.assertEqual(self.jp("/api/admin/settings", self.admin[0], show_hot_launches="yes").status_code, 400)

    def test_hot_launch_posts_reactions_and_comments(self):
        h, _ = self.admin; member = self.reg("member_one", "memberpass1")
        r = self.jp("/api/posts", h, title="TVS Apache RTR 160 4V update", body="Rode 300 km this week.", tag="review", bike_model="Apache RTR 160 4V")
        self.assertEqual(r.status_code, 201, r.get_json()); pid = r.get_json()["id"]
        self.assertEqual(self.jp("/api/posts", h, title="x", body="y", bike_model="Not a bike").status_code, 400)
        self.assertEqual(self.jp("/api/posts", h, title="", body="y").status_code, 400)
        self.assertEqual(self.jp("/api/posts/%d/react" % pid, member, kind="like").get_json()["reactions"]["like"], 1)
        self.assertEqual(self.jp("/api/posts/%d/react" % pid, member, kind="fire").get_json()["reactions"], {"like": 0, "fire": 1, "insightful": 0})
        self.assertEqual(self.jp("/api/posts/%d/react" % pid, member, kind="fire").get_json()["my_reaction"], None)  # toggles off
        self.assertEqual(self.jp("/api/posts/%d/react" % pid, member, kind="meh").status_code, 400)
        cm = self.jp("/api/posts/%d/comments" % pid, member, body="Nice review!"); self.assertEqual(cm.status_code, 201)
        lst = self.c.get("/api/posts/%d/comments" % pid, headers=member).get_json(); self.assertEqual(len(lst), 1); self.assertTrue(lst[0]["mine"])
        cid = lst[0]["id"]
        other = self.reg("other_one", "otherpass1")
        self.assertEqual(self.c.delete("/api/comments/%d" % cid, headers=other).status_code, 403)
        self.assertEqual(self.c.delete("/api/comments/%d" % cid, headers=member).status_code, 200)
        feed = self.c.get("/api/posts", headers=member).get_json(); self.assertEqual(feed[0]["comment_count"], 0)
        self.assertEqual(self.jp("/api/posts/%d/comments" % pid, member, body="   ").status_code, 400)
        self.assertEqual(self.c.delete("/api/posts/%d" % pid, headers=member).status_code, 403)
        self.assertEqual(self.c.delete("/api/posts/%d" % pid, headers=h).status_code, 200)
        self.assertEqual(self.c.get("/api/posts", headers=member).get_json(), [])

    def test_password_change_rules_and_session_reset(self):
        h = self.reg("pwchange", "oldpass123")
        self.assertEqual(self.jp("/api/me/password", h, current="wrong", password="newpass123").status_code, 403)
        self.assertEqual(self.jp("/api/me/password", h, current="oldpass123", password="short").status_code, 400)
        r = self.jp("/api/me/password", h, current="oldpass123", password="newpass123"); self.assertEqual(r.status_code, 200)
        self.assertEqual(self.c.get("/api/me", headers=h).status_code, 401)  # old token revoked
        self.assertEqual(self.c.post("/api/login", json={"username": "pwchange", "password": "oldpass123"}).status_code, 401)
        self.login("pwchange", "newpass123")

    def test_notification_setting_persists(self):
        h = self.reg("notifier", "notifypass1")
        self.assertTrue(self.c.get("/api/me", headers=h).get_json()["notify"])
        self.assertEqual(self.jp("/api/me/settings", h, notify=False).status_code, 200)
        self.assertFalse(self.c.get("/api/me", headers=h).get_json()["notify"])
        self.assertEqual(self.jp("/api/me/settings", h, notify="no").status_code, 400)

class Budget(Base):
    def test_every_bike_in_budget_is_listed_including_apache_and_hornet(self):
        h = self.reg("budgetrider", "budgetpass1")
        r = self.c.get("/api/budget-bikes?country=IN&min=0&max=2000000", headers=h); self.assertEqual(r.status_code, 200)
        d = r.get_json(); names = {f"{b['brand']} {b['model']}" for b in d["bikes"]}
        self.assertEqual(len(d["bikes"]), d["total"], "no silent cap on the list")
        self.assertIn("TVS Apache RTR 160 4V", names); self.assertIn("Honda Hornet 2.0", names); self.assertIn("Honda CB Hornet 160R", names)
        col = COUNTRIES["IN"]["price_col"]; expected = len(BIKES[(BIKES[col] > 0) & (BIKES[col] <= 2000000)])
        self.assertEqual(d["total"], expected)
    def test_manual_min_max_limits_the_list(self):
        h = self.reg("budgetrider2", "budgetpass1")
        d = self.c.get("/api/budget-bikes?country=IN&min=120000&max=150000", headers=h).get_json()
        self.assertTrue(all(120000 <= b["price"] <= 150000 for b in d["bikes"]))
    def test_bike_recommendations_are_budget_safe(self):
        h = self.reg("budgetrider3", "budgetpass1")
        d = self.c.get("/api/budget-bikes?country=US&min=0&max=8000", headers=h).get_json()
        self.assertTrue(all(b["price"] <= 8000 for b in d["bikes"]))

class Gear(Base):
    def test_kit_is_tailored_to_budget_and_style(self):
        h = self.reg("gearrider", "gearpass123")
        d = self.c.get("/api/gear?country=IN&budget=100000&style=sports&city=Bengaluru", headers=h).get_json()
        types = {k["type"] for k in d["kit"]}
        self.assertTrue({"helmet", "jacket", "pants", "boots", "gloves", "back_protector"} <= types)
        self.assertTrue(d["fits"]); self.assertLessEqual(d["total"], 100000)
        helmet = next(k for k in d["kit"] if k["type"] == "helmet")["item"]
        self.assertTrue(helmet["ce_rated"]); self.assertTrue(any("amazon.in" in l["url"] for l in helmet["links"]))
        self.assertTrue(any("google.com/maps" in l["url"] and "Bengaluru" in l["url"] for l in helmet["links"]))
    def test_budget_too_small_is_reported_not_faked(self):
        h = self.reg("gearrider2", "gearpass123")
        d = self.c.get("/api/gear?country=IN&budget=5000&style=commuter", headers=h).get_json()
        self.assertFalse(d["fits"]); self.assertGreater(d["minimum"], 5000)
    def test_us_items_only_for_us_and_bad_input_rejected(self):
        h = self.reg("gearrider3", "gearpass123")
        d = self.c.get("/api/gear?country=US&budget=600&style=commuter", headers=h).get_json()
        for k in d["kit"]:
            for o in k["options"]: self.assertNotIn("₹", o["price_text"])
        self.assertEqual(self.c.get("/api/gear?country=US&budget=600&style=unknown", headers=h).status_code, 400)
        self.assertEqual(self.c.get("/api/gear?country=US&budget=abc", headers=h).status_code, 400)
    def test_planner_never_returns_a_missing_kit_part(self):
        for cty in COUNTRIES:
            for style in ("sports", "commuter", "touring", "adventure"):
                p = gear_catalog.plan(cty, COUNTRIES[cty]["gear_budget"]["default"], style)
                self.assertTrue({"helmet", "jacket", "pants", "boots", "gloves"} <= {k["type"] for k in p["kit"]}, (cty, style))
                self.assertTrue(all(k["item"]["price"] > 0 for k in p["kit"]), (cty, style))

if __name__ == "__main__": unittest.main()
