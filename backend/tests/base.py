import os, sys, tempfile, unittest, shutil, logging
logging.disable(logging.CRITICAL)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import create_app
PROFILE = dict(country="IN", height=170, weight=70, experience=1, budget=100000, use="commute", style="upright")
class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); self.app = create_app({"DB_PATH": os.path.join(self.tmp, "t.db"), "TESTING": True, "DEV": True}); self.c = self.app.test_client()
    def tearDown(self): shutil.rmtree(self.tmp, ignore_errors=True)
    def reg(self, u="rider", pw="pass1234", email=None):
        r = self.c.post("/api/register", json={"username": u, "password": pw, "email": email}); self.assertEqual(r.status_code, 200, r.get_json()); return {"Authorization": "Bearer " + r.get_json()["token"]}
    def post(self, path, h, **j): return self.c.post(path, headers=h, json=j)
    def jp(self, path, h=None, **j): return self.c.post(path, headers=h or {}, json=j)
    def rec(self, h, **over): return self.c.post("/api/recommend", headers=h, json={**PROFILE, **over})
