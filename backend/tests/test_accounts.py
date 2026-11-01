import os, sqlite3, time, unittest
from werkzeug.security import generate_password_hash
from tests.base import Base
import auth
from app import create_app
class Accounts(Base):
    def test_register_login_basics(self):
        h = self.reg("Asha Rao"); self.assertEqual(self.c.get("/api/me", headers=h).get_json()["username"], "asha rao")
        self.assertEqual(self.c.post("/api/register", json={"username": "asha rao", "password": "pass1234"}).status_code, 409)
        self.assertEqual(self.c.post("/api/login", json={"username": "  ASHA   RAO ", "password": "pass1234"}).status_code, 200)
    def test_validation(self):
        for body in [{"username": "ab", "password": "pass1234"}, {"username": "ok name", "password": "short1"}, {"username": "ok name", "password": "nodigitshere"}, {"username": "ok name", "password": "12345678"},
                     {"username": "bad<name>", "password": "pass1234"}, {"username": "ok name", "password": "pass1234", "email": "not-an-email"}, {}, {"username": None, "password": None}]:
            self.assertEqual(self.c.post("/api/register", json=body).status_code, 400, body)
        self.assertEqual(self.c.post("/api/register", data="not json", content_type="text/plain").status_code, 400)
    def test_login_errors_are_specific(self):
        self.reg("rider")
        self.assertIn("No account", self.c.post("/api/login", json={"username": "ghost", "password": "x"}).get_json()["error"])
        r = self.c.post("/api/login", json={"username": "rider", "password": "Pass1234"}); self.assertEqual(r.status_code, 401); self.assertIn("Wrong password", r.get_json()["error"])
        self.assertEqual(self.c.post("/api/login", json={"username": "rider"}).status_code, 401)
    def test_rate_limit_blocks_then_recovers(self):
        self.reg("rider"); now = [1000.0]
        for k in ("login_user", "login_ip"): self.app.limiters[k].clock = lambda: now[0]
        for _ in range(5): self.assertEqual(self.c.post("/api/login", json={"username": "rider", "password": "bad"}).status_code, 401)
        r = self.c.post("/api/login", json={"username": "rider", "password": "pass1234"}); self.assertEqual(r.status_code, 429); self.assertGreater(r.get_json()["retry_after"], 0)
        now[0] += 901; self.assertEqual(self.c.post("/api/login", json={"username": "rider", "password": "pass1234"}).status_code, 200)
    def test_register_rate_limit(self):
        for i in range(10): self.assertEqual(self.c.post("/api/register", json={"username": f"user{i}", "password": "pass1234"}).status_code, 200)
        self.assertEqual(self.c.post("/api/register", json={"username": "user99", "password": "pass1234"}).status_code, 429)
    def test_protected_routes_need_valid_token(self):
        for m, p in [("get", "/api/me"), ("post", "/api/recommend"), ("get", "/api/bikes"), ("post", "/api/skillgap"), ("post", "/api/compare"), ("get", "/api/wishlist"), ("get", "/api/history"), ("post", "/api/feedback"), ("delete", "/api/me")]:
            self.assertEqual(getattr(self.c, m)(p).status_code, 401, p); self.assertEqual(getattr(self.c, m)(p, headers={"Authorization": "Bearer garbage"}).status_code, 401, p)
    def test_password_reset_flow(self):
        old = self.reg("rider", email="r@example.com"); r = self.c.post("/api/forgot", json={"identifier": "R@Example.com"}).get_json(); tok = r["dev_token"]
        self.assertEqual(self.c.post("/api/reset", json={"token": tok, "password": "weak"}).status_code, 400)
        self.assertEqual(self.c.post("/api/reset", json={"token": tok, "password": "newpass99"}).status_code, 200)
        self.assertEqual(self.c.post("/api/reset", json={"token": tok, "password": "another99"}).status_code, 400, "reset token must be single-use")
        self.assertEqual(self.c.post("/api/login", json={"username": "rider", "password": "pass1234"}).status_code, 401)
        self.assertEqual(self.c.post("/api/login", json={"username": "rider", "password": "newpass99"}).status_code, 200)
        self.assertEqual(self.c.get("/api/me", headers=old).status_code, 401, "old sessions are revoked after reset")
    def test_reset_token_expiry_and_garbage(self):
        self.reg("rider", email="r@example.com"); tok = self.c.post("/api/forgot", json={"identifier": "rider"}).get_json()["dev_token"]
        for bad in ["", "garbage", tok + "x"]: self.assertEqual(self.c.post("/api/reset", json={"token": bad, "password": "newpass99"}).status_code, 400)
        auth.RESET_AGE = -1
        try: self.assertEqual(self.c.post("/api/reset", json={"token": tok, "password": "newpass99"}).status_code, 400)
        finally: auth.RESET_AGE = 3600
    def test_forgot_does_not_reveal_accounts(self):
        self.reg("rider", email="r@example.com"); a = self.c.post("/api/forgot", json={"identifier": "ghost"}).get_json(); b = self.c.post("/api/forgot", json={"identifier": "rider"}).get_json()
        self.assertEqual(a["message"], b["message"]); self.assertNotIn("dev_token", a)
    def test_forgot_rate_limit(self):
        for _ in range(5): self.assertEqual(self.c.post("/api/forgot", json={"identifier": "x"}).status_code, 200)
        self.assertEqual(self.c.post("/api/forgot", json={"identifier": "x"}).status_code, 429)
    def test_logout_all_revokes_old_tokens(self):
        h = self.reg("rider"); r = self.c.post("/api/logout-all", headers=h); self.assertEqual(r.status_code, 200)
        self.assertEqual(self.c.get("/api/me", headers=h).status_code, 401); self.assertEqual(self.c.get("/api/me", headers={"Authorization": "Bearer " + r.get_json()["token"]}).status_code, 200)
    def test_export_and_delete_account(self):
        a = self.reg("alice"); b = self.reg("bob"); self.rec(a); self.post("/api/wishlist", a, model="Activa 6G", country="IN"); self.rec(b)
        ex = self.c.get("/api/me/export", headers=a).get_json(); self.assertEqual(ex["user"]["username"], "alice"); self.assertEqual(len(ex["history"]), 1); self.assertEqual(ex["wishlist"][0]["model"], "Activa 6G"); self.assertNotIn("pw", ex["user"])
        self.assertEqual(self.c.delete("/api/me", headers=a, json={"password": "wrong"}).status_code, 403)
        self.assertEqual(self.c.delete("/api/me", headers=a, json={"password": "pass1234"}).status_code, 200)
        self.assertEqual(self.c.get("/api/me", headers=a).status_code, 401); self.assertEqual(self.c.post("/api/login", json={"username": "alice", "password": "pass1234"}).status_code, 401)
        con = sqlite3.connect(self.app.config["DB_PATH"]); self.assertEqual(con.execute("SELECT COUNT(*) FROM history").fetchone()[0], 1, "only bob's row remains"); self.assertEqual(con.execute("SELECT COUNT(*) FROM wishlist").fetchone()[0], 0)
        self.assertEqual(len(self.c.get("/api/history", headers=b).get_json()), 1)
    def test_production_requires_secret(self):
        with self.assertRaises(RuntimeError): create_app({"DB_PATH": os.path.join(self.tmp, "p.db"), "ENV": "production"})
        create_app({"DB_PATH": os.path.join(self.tmp, "p.db"), "ENV": "production", "SECRET": "x" * 40})
    def test_old_database_is_migrated(self):
        p = os.path.join(self.tmp, "old.db"); con = sqlite3.connect(p); con.executescript("CREATE TABLE users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, pw TEXT); CREATE TABLE history(id INTEGER PRIMARY KEY, user_id INT, created TEXT DEFAULT CURRENT_TIMESTAMP, inputs TEXT, results TEXT);")
        con.execute("INSERT INTO users(username,pw) VALUES(?,?)", ("legacy", generate_password_hash("oldpass1"))); con.commit(); con.close()
        c = create_app({"DB_PATH": p, "TESTING": True}).test_client(); r = c.post("/api/login", json={"username": "legacy", "password": "oldpass1"}); self.assertEqual(r.status_code, 200)
        self.assertEqual(c.get("/api/me", headers={"Authorization": "Bearer " + r.get_json()["token"]}).status_code, 200)
    def test_tokens_from_other_secret_rejected(self):
        h = self.reg("rider"); other = create_app({"DB_PATH": os.path.join(self.tmp, "o.db"), "SECRET": "different-secret-value-123456789", "TESTING": True}).test_client()
        self.assertEqual(other.get("/api/me", headers=h).status_code, 401)
if __name__ == "__main__": unittest.main()
