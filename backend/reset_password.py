"""Reset a user's password or list users. Run from the backend folder:
   python reset_password.py <username> <new_password>
   python reset_password.py            (lists existing usernames)"""
import os, sys, sqlite3
from werkzeug.security import generate_password_hash
c = sqlite3.connect(os.path.join(os.path.dirname(os.path.abspath(__file__)), "motomatch.db"))
c.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,username TEXT UNIQUE,pw TEXT)")
users = [r[0] for r in c.execute("SELECT username FROM users")]
if len(sys.argv) != 3: print("Existing users:", ", ".join(users) or "(none, use the Register tab)"); sys.exit()
n = c.execute("UPDATE users SET pw=? WHERE username=?", (generate_password_hash(sys.argv[2]), sys.argv[1].strip().lower())).rowcount; c.commit()
print("Password updated." if n else "No such user. Existing users: " + (", ".join(users) or "(none)"))
