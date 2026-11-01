"""Usage statistics (no personal data). Run: python stats.py"""
import os, sqlite3, json, collections
c = sqlite3.connect(os.environ.get("MOTOMATCH_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "motomatch.db")))
q = lambda s: c.execute(s).fetchall()
print("Users:", q("SELECT COUNT(*) FROM users")[0][0], "| Searches:", q("SELECT COUNT(*) FROM history")[0][0], "| Saved bikes:", q("SELECT COUNT(*) FROM wishlist")[0][0])
f = q("SELECT COUNT(*), COALESCE(SUM(helpful),0) FROM feedback")[0]; print("Feedback:", f[0], "| helpful:", f[1], f"({f[1]/f[0]*100:.0f}%)" if f[0] else "")
print("Events:", dict(q("SELECT name, COUNT(*) FROM events GROUP BY name")))
top = collections.Counter(json.loads(r[0])[0]["model"] for r in q("SELECT results FROM history") if json.loads(r[0])); print("Most recommended:", top.most_common(5))
