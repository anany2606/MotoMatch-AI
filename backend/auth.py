"""Authentication helpers: password policy, signed tokens, rate limiting, password-reset email."""
import re, time, logging, smtplib, os
from email.message import EmailMessage
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
log = logging.getLogger("motomatch")
DEFAULT_SECRET = "change-me-in-production"
TOKEN_AGE = 60 * 60 * 24 * 7; RESET_AGE = 3600
class RateLimiter:
    def __init__(self, limit, window, clock=time.time): self.limit, self.window, self.clock, self.hits = limit, window, clock, {}
    def _prune(self, k): now = self.clock(); self.hits[k] = [t for t in self.hits.get(k, []) if now - t < self.window]
    def blocked(self, k): self._prune(k); return len(self.hits[k]) >= self.limit
    def add(self, k): self._prune(k); self.hits[k].append(self.clock())
    def reset(self, k): self.hits.pop(k, None)
    def retry_after(self, k): self._prune(k); return int(self.window - (self.clock() - self.hits[k][0])) + 1 if self.hits[k] else 0
def norm_username(u): return re.sub(r"\s+", " ", (u or "").strip().lower())
def check_username(u):
    return None if re.fullmatch(r"[a-z0-9_. -]{3,30}", u) else "Username must be 3-30 characters: letters, numbers, space, dot, dash or underscore."
def check_password(p):
    if len(p or "") < 8 or not re.search(r"[A-Za-z]", p) or not re.search(r"\d", p): return "Password needs 8+ characters with at least one letter and one number."
    if len(p) > 128: return "Password is too long (max 128)."
def check_email(e): return None if not e or re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", e) else "That email address does not look valid."
def _ser(secret, salt): return URLSafeTimedSerializer(secret, salt=salt)
def make_token(secret, uid, version): return _ser(secret, "access").dumps({"uid": uid, "v": version})
def read_token(secret, token):
    try: d = _ser(secret, "access").loads(token, max_age=TOKEN_AGE); return d["uid"], d.get("v", 0)
    except (BadSignature, SignatureExpired, KeyError, TypeError): return None
def make_reset_token(secret, uid, pw_hash): return _ser(secret, "reset").dumps({"uid": uid, "fp": pw_hash[-12:]})
def read_reset_token(secret, token):
    try: d = _ser(secret, "reset").loads(token, max_age=RESET_AGE); return d["uid"], d["fp"]
    except (BadSignature, SignatureExpired, KeyError, TypeError): return None
def send_email(to, subject, body):
    """Sends via SMTP if SMTP_HOST is set, otherwise logs the message (development mode)."""
    host = os.environ.get("SMTP_HOST")
    if not host:
        if os.environ.get("MOTOMATCH_DEV") == "1": log.warning("[DEV EMAIL] to=%s subject=%s\n%s", to, subject, body)
        else: log.error("SMTP_HOST is not configured: email to %s was not sent", to)
        return False
    m = EmailMessage(); m["From"] = os.environ.get("SMTP_FROM", "no-reply@motomatch.local"); m["To"] = to; m["Subject"] = subject; m.set_content(body)
    with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT", 587)), timeout=10) as s:
        s.starttls()
        if os.environ.get("SMTP_USER"): s.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASSWORD", ""))
        s.send_message(m)
    return True
