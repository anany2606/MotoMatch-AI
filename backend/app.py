"""MotoMatch AI backend. Dev: python app.py   Production: gunicorn wsgi:app  (see README)."""
import os, json, time, uuid, logging, sqlite3, math
from functools import wraps
from flask import Flask, request, jsonify, g, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.middleware.proxy_fix import ProxyFix
import db, auth, engine, gear_catalog
from bikes import BIKES
from currency import COUNTRIES, public_config
from skillgap import analyse
from view import bike_view
HERE = os.path.dirname(os.path.abspath(__file__)); FRONT = os.path.abspath(os.path.join(HERE, "..", "frontend"))
EVENT_NAMES = {"open_skillgap", "open_compare", "share", "view_roadmap", "open_insights", "install", "open_budget", "open_gear", "open_launches", "send_ux"}
POST_TAGS = {"launch", "review"}; REACTIONS = {"like", "fire", "insightful"}
SETTING_KEYS = {"announcement": "str", "show_hot_launches": "bool", "gear_enabled": "bool"}
log = logging.getLogger("motomatch")
def create_app(overrides=None):
    app = Flask(__name__, static_folder=None)
    app.config.update(DB_PATH=os.environ.get("MOTOMATCH_DB", os.path.join(HERE, "motomatch.db")), SECRET=os.environ.get("MOTOMATCH_SECRET", auth.DEFAULT_SECRET),
                      ENV=os.environ.get("MOTOMATCH_ENV", "development"), CORS=os.environ.get("MOTOMATCH_CORS", "*"), DEV=os.environ.get("MOTOMATCH_DEV") == "1",
                      PUBLIC_URL=os.environ.get("MOTOMATCH_URL", "http://localhost:5000"), MAX_CONTENT_LENGTH=1024 * 1024)
    app.config.update(overrides or {})
    if app.config["ENV"] == "production" and app.config["SECRET"] == auth.DEFAULT_SECRET: raise RuntimeError("Set MOTOMATCH_SECRET to a long random value in production.")
    if os.environ.get("TRUST_PROXY") == "1": app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(message)s")
    db.init_db(app.config["DB_PATH"]); app.teardown_appcontext(db.close_db)
    L = app.limiters = dict(login_user=auth.RateLimiter(5, 900), login_ip=auth.RateLimiter(30, 900), register=auth.RateLimiter(10, 3600), forgot=auth.RateLimiter(5, 3600))
    D = db.get_db; ip = lambda: request.remote_addr or "?"
    def body():
        j = request.get_json(silent=True); return j if isinstance(j, dict) else {}
    def err(msg, code=400, **extra): return jsonify(error=msg, **extra), code
    @app.before_request
    def _start(): g.t0 = time.time(); g.uid = None
    @app.after_request
    def _headers(r):
        o = request.headers.get("Origin"); allow = app.config["CORS"]
        if allow == "*": r.headers["Access-Control-Allow-Origin"] = "*"
        elif o and o in [x.strip() for x in allow.split(",")]: r.headers["Access-Control-Allow-Origin"] = o; r.headers["Vary"] = "Origin"
        r.headers["Access-Control-Allow-Headers"] = "Content-Type,Authorization"; r.headers["Access-Control-Allow-Methods"] = "GET,POST,DELETE,OPTIONS"
        r.headers.setdefault("X-Content-Type-Options", "nosniff"); r.headers.setdefault("X-Frame-Options", "DENY"); r.headers.setdefault("Referrer-Policy", "same-origin")
        if request.path.startswith("/docs"): csp = "default-src 'self'; script-src 'self' https://cdn.jsdelivr.net; style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' data: https:; connect-src 'self'"
        else: csp = "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; connect-src 'self' http://localhost:5000; frame-ancestors 'none'"
        r.headers.setdefault("Content-Security-Policy", csp)
        if request.path.startswith("/api/"): r.headers["Cache-Control"] = "no-store"
        elif request.path.endswith((".css", ".js", ".svg", ".woff2")): r.headers.setdefault("Cache-Control", "public, max-age=120")
        log.info("%s %s %s %dms uid=%s", request.method, request.path, r.status_code, (time.time() - g.t0) * 1000, g.uid)
        return r
    @app.errorhandler(404)
    def _404(e): return err("Not found", 404)
    @app.errorhandler(405)
    def _405(e): return err("Method not allowed", 405)
    @app.errorhandler(413)
    def _413(e): return err("Request too large", 413)
    @app.errorhandler(Exception)
    def _500(e):
        from werkzeug.exceptions import HTTPException
        if isinstance(e, HTTPException): return err(e.description, e.code)
        log.exception("Unhandled error"); return err("Server error. Please try again.", 500)
    def login_required(f):
        @wraps(f)
        def w(*a, **k):
            t = request.headers.get("Authorization", "").replace("Bearer ", "").strip(); r = auth.read_token(app.config["SECRET"], t) if t else None
            u = D().execute("SELECT id, token_version, is_admin FROM users WHERE id=?", (r[0],)).fetchone() if r else None
            if not u or (u["token_version"] or 0) != r[1]: return err("Login required", 401)
            g.uid = u["id"]; g.admin = bool(u["is_admin"]); return f(*a, **k)
        return w
    def admin_required(f):
        @wraps(f)
        def w(*a, **k):
            if not g.admin: return err("Admin access only", 403)
            return f(*a, **k)
        return login_required(w)
    def token_for(u): return jsonify(token=auth.make_token(app.config["SECRET"], u["id"], u["token_version"] or 0), username=u["username"], is_admin=bool(u["is_admin"]))
    def saved_set(cty): return {r["model"] for r in D().execute("SELECT model FROM wishlist WHERE user_id=? AND country=?", (g.uid, cty))}
    def get_country(src):
        c = src.get("country", "IN"); return c if c in COUNTRIES else "IN"
    # ---------------- accounts ----------------
    @app.post("/api/register")
    def register():
        j = body(); u = auth.norm_username(j.get("username")); p = j.get("password") or ""; email = (j.get("email") or "").strip().lower()
        if L["register"].blocked(ip()): return err("Too many sign-ups from this network. Try again later.", 429)
        e = auth.check_username(u) or auth.check_password(p) or auth.check_email(email)
        if e: return err(e)
        try: D().execute("INSERT INTO users(username,pw,email,token_version) VALUES(?,?,?,0)", (u, generate_password_hash(p), email or None)); D().commit()
        except sqlite3.IntegrityError: return err("Username already taken", 409)
        L["register"].add(ip()); return token_for(D().execute("SELECT * FROM users WHERE username=?", (u,)).fetchone())
    @app.post("/api/login")
    def login():
        j = body(); u = auth.norm_username(j.get("username")); ku = f"{ip()}|{u}"
        if L["login_user"].blocked(ku) or L["login_ip"].blocked(ip()): return err("Too many failed attempts. Please wait and try again.", 429, retry_after=L["login_user"].retry_after(ku))
        r = D().execute("SELECT * FROM users WHERE username=?", (u,)).fetchone()
        if not r or not check_password_hash(r["pw"], str(j.get("password") or "")):
            L["login_user"].add(ku); L["login_ip"].add(ip())
            return err("No account found with that username. Use the Register tab to create one." if not r else "Wrong password. Check Caps Lock and spaces, or tick Show password.", 401)
        L["login_user"].reset(ku); return token_for(r)
    @app.post("/api/forgot")
    def forgot():
        j = body(); ident = auth.norm_username(j.get("identifier") or j.get("username") or j.get("email"))
        if L["forgot"].blocked(ip()): return err("Too many requests. Try again later.", 429)
        L["forgot"].add(ip())
        r = D().execute("SELECT * FROM users WHERE username=? OR email=?", (ident, ident)).fetchone(); out = {"ok": True, "message": "If that account has an email on file, a reset link has been sent."}
        if r and r["email"]:
            tok = auth.make_reset_token(app.config["SECRET"], r["id"], r["pw"]); link = f"{app.config['PUBLIC_URL']}/?reset={tok}"
            try: auth.send_email(r["email"], "Reset your MotoMatch AI password", f"Open this link within 1 hour to choose a new password:\n{link}\n\nIf you did not ask for this, ignore this email.")
            except Exception: log.exception("Email send failed")
            if app.config["DEV"]: out["dev_token"] = tok
        return jsonify(out)
    @app.post("/api/reset")
    def reset():
        j = body(); e = auth.check_password(j.get("password") or ""); r = auth.read_reset_token(app.config["SECRET"], j.get("token") or "")
        if e: return err(e)
        u = D().execute("SELECT * FROM users WHERE id=?", (r[0],)).fetchone() if r else None
        if not u or u["pw"][-12:] != r[1]: return err("This reset link is invalid or has expired.", 400)
        D().execute("UPDATE users SET pw=?, token_version=COALESCE(token_version,0)+1 WHERE id=?", (generate_password_hash(j["password"]), u["id"])); D().commit()
        return jsonify(ok=True, message="Password changed. Please log in.")
    @app.post("/api/logout-all")
    @login_required
    def logout_all():
        D().execute("UPDATE users SET token_version=COALESCE(token_version,0)+1 WHERE id=?", (g.uid,)); D().commit()
        return token_for(D().execute("SELECT * FROM users WHERE id=?", (g.uid,)).fetchone())
    @app.get("/api/me")
    @login_required
    def me():
        r = D().execute("SELECT username,email,created,is_admin,notify FROM users WHERE id=?", (g.uid,)).fetchone(); d = dict(r); d["is_admin"] = bool(d["is_admin"]); d["notify"] = bool(d["notify"]); return jsonify(d)
    @app.get("/api/me/export")
    @login_required
    def export():
        q = lambda s: [dict(x) for x in D().execute(s, (g.uid,))]
        return jsonify(user=dict(D().execute("SELECT username,email,created FROM users WHERE id=?", (g.uid,)).fetchone()),
                       history=q("SELECT created,inputs,results FROM history WHERE user_id=?"), wishlist=q("SELECT model,country,created FROM wishlist WHERE user_id=?"),
                       feedback=q("SELECT model,country,helpful,created FROM feedback WHERE user_id=?"))
    @app.delete("/api/me")
    @login_required
    def delete_me():
        r = D().execute("SELECT pw FROM users WHERE id=?", (g.uid,)).fetchone()
        if not check_password_hash(r["pw"], str(body().get("password") or "")): return err("Password is incorrect.", 403)
        for t in ("history", "wishlist", "feedback", "events"): D().execute(f"DELETE FROM {t} WHERE user_id=?", (g.uid,))
        D().execute("DELETE FROM users WHERE id=?", (g.uid,)); D().commit(); return jsonify(ok=True)
    # ---------------- recommendations ----------------
    @app.post("/api/recommend")
    @login_required
    def recommend():
        try: inp = engine.clean_profile(body())
        except (ValueError, TypeError): return err("Please fill every field with valid values")
        bikes, cats = engine.recommend(inp)
        if not bikes: return err(engine.diagnose(inp)[1] or "No bike fits those filters. Try a higher budget or relax a filter.", 404)
        s = saved_set(inp["country"])
        for b in bikes: b["saved"] = b["model"] in s
        D().execute("INSERT INTO history(user_id,inputs,results) VALUES(?,?,?)", (g.uid, json.dumps(inp), json.dumps([{"model": b["model"], "brand": b["brand"], "price_text": b["price_text"], "match": b["match"]} for b in bikes]))); D().commit()
        return jsonify(bikes=bikes, categories=cats)
    @app.get("/api/bikes")
    @login_required
    def search_bikes():
        cty = get_country(request.args); col = COUNTRIES[cty]["price_col"]; d = BIKES[BIKES[col] > 0]
        for k in ("category", "type", "fuel"):
            v = request.args.get(k)
            if v: d = d[d[k].str.lower() == v.lower()]
        hay = (d.model + " " + d.brand + " " + d.category + " " + d.type + " " + d.fuel).str.lower()
        for w in (request.args.get("q") or "").lower().split(): d = d[hay.loc[d.index].str.contains(w, regex=False)]
        s = saved_set(cty); out = []
        for _, r in d.sort_values(["brand", "model"]).iterrows(): v = bike_view(r, cty); v["saved"] = v["model"] in s; out.append(v)
        return jsonify(out)
    @app.get("/api/budget-bikes")
    @login_required
    def budget_bikes():
        cty = get_country(request.args); B = COUNTRIES[cty]["budget"]
        try: hi = float(request.args.get("max") or B["default"]); lo = float(request.args.get("min") or 0)
        except (TypeError, ValueError): return err("Invalid budget")
        if not math.isfinite(lo) or not math.isfinite(hi): return err("Invalid budget")
        lo, hi = min(lo, hi), max(lo, hi)
        lo = max(0, lo); hi = min(B["max"] * 2, max(hi, B["min"] * 0.5))
        bikes, total = engine.budget_search(cty, lo, hi)  # every bike in range
        if not bikes: return err(f"No bikes listed between {lo:.0f} and {hi:.0f} in this market. Widen the range.", 404)
        s = saved_set(cty)
        for b in bikes: b["saved"] = b["model"] in s
        return jsonify(bikes=bikes, total=total, min=lo, max=hi)
    @app.post("/api/ux-feedback")
    @login_required
    def ux_feedback():
        j = body(); rating = j.get("rating"); note = str(j.get("comment") or "").strip()[:500]; area = str(j.get("area") or "general")[:40]
        if not isinstance(rating, (int, float)) or not 1 <= float(rating) <= 5: return err("Pick a rating from 1 to 5")
        D().execute("INSERT INTO ux_feedback(user_id,rating,comment,area) VALUES(?,?,?,?)", (g.uid, int(round(float(rating))), note, area)); D().commit()
        return jsonify(ok=True)
    def profile_args(j):
        j = dict(j); j.setdefault("use", "commute"); j.setdefault("style", "upright"); return engine.clean_profile(j)
    @app.post("/api/skillgap")
    @login_required
    def skillgap():
        j = body()
        try: p = profile_args(j); model = str(j["model"])
        except (KeyError, ValueError, TypeError): return err("Invalid input")
        r = analyse(model, p["height"], p["weight"], p["experience"], p["budget"], p["country"], {"daily_km": p["daily_km"], "license": p["license"], "pillion": p["pillion"]})
        if not r: return err("Bike not found in this country", 404)
        r["bike"]["saved"] = model in saved_set(p["country"]); return jsonify(r)
    @app.post("/api/compare")
    @login_required
    def compare():
        j = body()
        try: p = profile_args(j)
        except (ValueError, TypeError): return err("Invalid input")
        models = j.get("models")
        if not isinstance(models, list) or len(set(map(str, models))) != len(models) or not 2 <= len(models) <= 3: return err("Pick 2 or 3 different bikes to compare.")
        out = []
        for m in models:
            r = analyse(str(m), p["height"], p["weight"], p["experience"], p["budget"], p["country"], {"daily_km": p["daily_km"], "license": p["license"], "pillion": p["pillion"]})
            if not r: return err(f"{m} is not sold in {COUNTRIES[p['country']]['name']}", 404)
            out.append({"bike": r["bike"], "readiness": r["readiness"], "verdict": r["verdict"], "tco": r["tco"], "time": r["time"], "fit": r["fit"],
                        "gear_min_text": r["gear"]["min_budget_text"], "needed_level": r["needed_level"], "your_level": r["your_level"]})
        return jsonify(bikes=out)
    # ---------------- wishlist, feedback, events, history ----------------
    @app.get("/api/wishlist")
    @login_required
    def wl_get():
        cty = get_country(request.args); col = COUNTRIES[cty]["price_col"]; out = []
        for r in D().execute("SELECT model FROM wishlist WHERE user_id=? AND country=? ORDER BY id DESC", (g.uid, cty)):
            b = BIKES[(BIKES.model == r["model"]) & (BIKES[col] > 0)]
            if not b.empty: v = bike_view(b.iloc[0], cty); v["saved"] = True; out.append(v)
        return jsonify(out)
    @app.post("/api/wishlist")
    @login_required
    def wl_add():
        j = body(); cty = get_country(j); col = COUNTRIES[cty]["price_col"]; m = str(j.get("model") or "")
        if BIKES[(BIKES.model == m) & (BIKES[col] > 0)].empty: return err("Bike not found in this country", 404)
        if D().execute("SELECT COUNT(*) c FROM wishlist WHERE user_id=?", (g.uid,)).fetchone()["c"] >= 100: return err("Saved list is full (100 bikes).")
        D().execute("INSERT OR IGNORE INTO wishlist(user_id,model,country) VALUES(?,?,?)", (g.uid, m, cty)); D().commit(); return jsonify(ok=True)
    @app.delete("/api/wishlist")
    @login_required
    def wl_del():
        D().execute("DELETE FROM wishlist WHERE user_id=? AND model=? AND country=?", (g.uid, request.args.get("model", ""), get_country(request.args))); D().commit(); return jsonify(ok=True)
    @app.post("/api/feedback")
    @login_required
    def feedback():
        j = body(); cty = get_country(j); m = str(j.get("model") or ""); b = BIKES[BIKES.model == m]
        if b.empty or not isinstance(j.get("helpful"), bool): return err("Invalid feedback")
        try: inp = engine.clean_profile(j["inputs"]) if j.get("inputs") else {}
        except (ValueError, TypeError, KeyError): return err("Invalid inputs")
        D().execute("DELETE FROM feedback WHERE user_id=? AND model=? AND country=?", (g.uid, m, cty))
        D().execute("INSERT INTO feedback(user_id,model,country,helpful,category,inputs) VALUES(?,?,?,?,?,?)", (g.uid, m, cty, int(j["helpful"]), b.iloc[0].category, json.dumps(inp))); D().commit(); return jsonify(ok=True)
    @app.post("/api/event")
    @login_required
    def event():
        n = body().get("name")
        if n not in EVENT_NAMES: return err("Unknown event")
        D().execute("INSERT INTO events(user_id,name) VALUES(?,?)", (g.uid, n)); D().commit(); return jsonify(ok=True)
    @app.get("/api/history")
    @login_required
    def hist():
        rows = D().execute("SELECT id,created,inputs,results FROM history WHERE user_id=? ORDER BY id DESC LIMIT 50", (g.uid,)).fetchall(); out = []
        for r in rows:
            res = json.loads(r["results"]); out.append({"id": r["id"], "created": r["created"], "inputs": json.loads(r["inputs"]), "top": res[0]["model"] if res else "", "models": [x["model"] for x in res]})
        return jsonify(out)
    @app.delete("/api/history")
    @login_required
    def hist_clear():
        i = request.args.get("id")
        if i: D().execute("DELETE FROM history WHERE user_id=? AND id=?", (g.uid, i))
        else: D().execute("DELETE FROM history WHERE user_id=?", (g.uid,))
        D().commit(); return jsonify(ok=True)
    # ---------------- account settings ----------------
    @app.post("/api/me/password")
    @login_required
    def change_password():
        j = body(); r = D().execute("SELECT pw FROM users WHERE id=?", (g.uid,)).fetchone()
        if not check_password_hash(r["pw"], str(j.get("current") or "")): return err("Current password is incorrect.", 403)
        e = auth.check_password(str(j.get("password") or ""))
        if e: return err(e)
        D().execute("UPDATE users SET pw=?, token_version=COALESCE(token_version,0)+1 WHERE id=?", (generate_password_hash(j["password"]), g.uid)); D().commit()
        return token_for(D().execute("SELECT * FROM users WHERE id=?", (g.uid,)).fetchone())
    @app.post("/api/me/settings")
    @login_required
    def my_settings():
        j = body()
        if not isinstance(j.get("notify"), bool): return err("Invalid setting")
        D().execute("UPDATE users SET notify=? WHERE id=?", (int(j["notify"]), g.uid)); D().commit(); return jsonify(ok=True, notify=j["notify"])
    # ---------------- app settings (admin edits, everyone reads the public part) ----------------
    def read_settings():
        out = {"announcement": "", "show_hot_launches": True, "gear_enabled": True}
        for r in D().execute("SELECT key, value FROM app_settings"):
            if r["key"] in SETTING_KEYS: out[r["key"]] = json.loads(r["value"])
        return out
    @app.get("/api/settings")
    def public_settings():
        s = read_settings(); return jsonify({k: s[k] for k in ("announcement", "show_hot_launches", "gear_enabled")})
    @app.get("/api/admin/settings")
    @admin_required
    def admin_settings_get(): return jsonify(read_settings())
    @app.post("/api/admin/settings")
    @admin_required
    def admin_settings_set():
        j = body(); out = {}
        for k, kind in SETTING_KEYS.items():
            if k not in j: continue
            v = j[k]
            if kind == "bool":
                if not isinstance(v, bool): return err(f"{k} must be on or off")
            else:
                v = str(v or "").strip()[:200]
            out[k] = v
        for k, v in out.items(): D().execute("INSERT OR REPLACE INTO app_settings(key,value) VALUES(?,?)", (k, json.dumps(v)))
        D().commit(); return jsonify(read_settings())
    # ---------------- hot launches: admin posts, members react and comment ----------------
    def post_view(r):
        rx = {k: 0 for k in REACTIONS}; mine = None
        for x in D().execute("SELECT kind, COUNT(*) n, MAX(CASE WHEN user_id=? THEN 1 ELSE 0 END) m FROM post_reactions WHERE post_id=? GROUP BY kind", (g.uid, r["id"])):
            rx[x["kind"]] = x["n"]
            if x["m"]: mine = x["kind"]
        cc = D().execute("SELECT COUNT(*) c FROM post_comments WHERE post_id=?", (r["id"],)).fetchone()["c"]
        return {"id": r["id"], "title": r["title"], "body": r["body"], "tag": r["tag"], "bike_model": r["bike_model"], "created": r["created"],
                "author": r["author"], "reactions": rx, "my_reaction": mine, "comment_count": cc}
    @app.get("/api/posts")
    @login_required
    def posts_list():
        rows = D().execute("SELECT p.*, u.username author FROM posts p JOIN users u ON u.id=p.author_id ORDER BY p.id DESC LIMIT 100").fetchall()
        return jsonify([post_view(r) for r in rows])
    @app.post("/api/posts")
    @admin_required
    def posts_create():
        j = body(); title = str(j.get("title") or "").strip()[:120]; text = str(j.get("body") or "").strip()[:2000]
        tag = j.get("tag") if j.get("tag") in POST_TAGS else "launch"; model = str(j.get("bike_model") or "").strip()[:60] or None
        if not title or not text: return err("A post needs a title and a message.")
        if model and BIKES[BIKES.model == model].empty: return err("That bike is not in the catalogue.")
        cur = D().execute("INSERT INTO posts(author_id,tag,title,body,bike_model) VALUES(?,?,?,?,?)", (g.uid, tag, title, text, model)); D().commit()
        r = D().execute("SELECT p.*, u.username author FROM posts p JOIN users u ON u.id=p.author_id WHERE p.id=?", (cur.lastrowid,)).fetchone()
        return jsonify(post_view(r)), 201
    @app.delete("/api/posts/<int:pid>")
    @admin_required
    def posts_delete(pid):
        for t in ("post_reactions", "post_comments", "posts"): D().execute(f"DELETE FROM {t} WHERE {'id' if t == 'posts' else 'post_id'}=?", (pid,))
        D().commit(); return jsonify(ok=True)
    @app.post("/api/posts/<int:pid>/react")
    @login_required
    def posts_react(pid):
        kind = body().get("kind")
        if kind not in REACTIONS: return err("Unknown reaction")
        if D().execute("SELECT 1 FROM posts WHERE id=?", (pid,)).fetchone() is None: return err("Post not found", 404)
        cur = D().execute("SELECT kind FROM post_reactions WHERE post_id=? AND user_id=?", (pid, g.uid)).fetchone()
        D().execute("DELETE FROM post_reactions WHERE post_id=? AND user_id=?", (pid, g.uid))
        if not cur or cur["kind"] != kind: D().execute("INSERT INTO post_reactions(post_id,user_id,kind) VALUES(?,?,?)", (pid, g.uid, kind))
        D().commit(); r = D().execute("SELECT p.*, u.username author FROM posts p JOIN users u ON u.id=p.author_id WHERE p.id=?", (pid,)).fetchone()
        return jsonify(post_view(r))
    @app.get("/api/posts/<int:pid>/comments")
    @login_required
    def comments_list(pid):
        rows = D().execute("SELECT c.id, c.body, c.created, c.user_id, u.username author FROM post_comments c JOIN users u ON u.id=c.user_id WHERE c.post_id=? ORDER BY c.id LIMIT 200", (pid,)).fetchall()
        return jsonify([{"id": r["id"], "body": r["body"], "created": r["created"], "author": r["author"], "mine": r["user_id"] == g.uid or g.admin} for r in rows])
    @app.post("/api/posts/<int:pid>/comments")
    @login_required
    def comments_add(pid):
        text = str(body().get("body") or "").strip()[:500]
        if not text: return err("Write a comment first.")
        if D().execute("SELECT 1 FROM posts WHERE id=?", (pid,)).fetchone() is None: return err("Post not found", 404)
        D().execute("INSERT INTO post_comments(post_id,user_id,body) VALUES(?,?,?)", (pid, g.uid, text)); D().commit(); return jsonify(ok=True), 201
    @app.delete("/api/comments/<int:cid>")
    @login_required
    def comments_delete(cid):
        r = D().execute("SELECT user_id FROM post_comments WHERE id=?", (cid,)).fetchone()
        if r is None: return err("Comment not found", 404)
        if r["user_id"] != g.uid and not g.admin: return err("You can only delete your own comments.", 403)
        D().execute("DELETE FROM post_comments WHERE id=?", (cid,)); D().commit(); return jsonify(ok=True)
    # ---------------- riding gear ----------------
    @app.get("/api/gear")
    @login_required
    def gear_plan():
        cty = get_country(request.args)
        if not read_settings()["gear_enabled"]: return err("Gear recommendations are switched off by the admin.", 404)
        B = COUNTRIES[cty]["gear_budget"]
        try: budget = float(request.args.get("budget") or B["default"])
        except (TypeError, ValueError): return err("Invalid budget")
        if not math.isfinite(budget): return err("Invalid budget")
        budget = max(B["min"], min(B["max"], budget)); style = request.args.get("style") or "commuter"
        if style not in ("sports", "commuter", "touring", "adventure"): return err("Unknown riding style")
        return jsonify(gear_catalog.plan(cty, budget, style, request.args.get("city", "")))
    # ---------------- public ----------------
    @app.get("/api/config")
    def config(): return jsonify(public_config())
    @app.get("/api/evaluation")
    @admin_required
    def evaluation():
        p = os.path.join(HERE, "evaluation.json"); ev = json.load(open(p)) if os.path.exists(p) else {"available": False}
        f = D().execute("SELECT COUNT(*) n, COALESCE(SUM(helpful),0) h FROM feedback").fetchone(); ev["feedback"] = {"total": f["n"], "helpful": f["h"]}; return jsonify(ev)
    @app.get("/api/health")
    def health():
        D().execute("SELECT 1"); engine.get_model()
        m = open(os.path.join(HERE, "metrics.txt")).read().strip() if os.path.exists(os.path.join(HERE, "metrics.txt")) else ""
        return jsonify(ok=True, bikes=len(BIKES), metrics=m, version="2.1")
    @app.get("/api/openapi.json")
    def openapi(): return send_from_directory(HERE, "openapi.json")
    @app.get("/docs")
    def docs(): return send_from_directory(FRONT, "docs.html")
    @app.get("/")
    def index(): return send_from_directory(FRONT, "index.html")
    @app.get("/<path:p>")
    def static_files(p):
        if p.startswith("api/"): return err("Not found", 404)
        return send_from_directory(FRONT, p)
    return app
if __name__ == "__main__": create_app().run(host=os.environ.get("HOST", "0.0.0.0"), port=int(os.environ.get("PORT", 5000)))
