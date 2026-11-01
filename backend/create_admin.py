"""Create or promote an admin account. Run from the backend folder:
   python create_admin.py <username> <password>
The password is stored hashed. This script is the only route that skips the normal
password policy (8+ characters, a letter and a number), so use a strong password in production.
Ordinary users cannot become admins through the app."""
import os, sys, sqlite3
from werkzeug.security import generate_password_hash
import auth, db
HERE = os.path.dirname(os.path.abspath(__file__))
if len(sys.argv) != 3: sys.exit(__doc__)
user, pw = auth.norm_username(sys.argv[1]), sys.argv[2]
e = auth.check_username(user)
if e: sys.exit(e)
if len(pw) < 6 or len(pw) > 128: sys.exit("Admin password must be 6 to 128 characters.")
path = os.environ.get("MOTOMATCH_DB", os.path.join(HERE, "motomatch.db")); db.init_db(path); c = sqlite3.connect(path)
row = c.execute("SELECT id FROM users WHERE username=?", (user,)).fetchone()
if row:
    c.execute("UPDATE users SET pw=?, is_admin=1 WHERE id=?", (generate_password_hash(pw), row[0]))
    print(f"Updated password and made '{user}' an admin.")
else:
    c.execute("INSERT INTO users(username, pw, is_admin, token_version) VALUES(?,?,1,0)", (user, generate_password_hash(pw)))
    print(f"Created admin '{user}'.")
c.commit(); c.close()
