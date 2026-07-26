# CoderSpace — Daily Practice Streak Tracker (with Login & Admin Panel)

A Flask app where every user registers/logs in (credentials stored hashed
in the database), practices under their own language + topic streaks, and
an admin account can see every user and exactly what they're studying.

## Setup

```bash
# 1. (optional) create a virtual environment
python3 -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate

# 2. install dependencies
pip install -r requirements.txt

# 3. run it
python app.py
```

Open **http://127.0.0.1:5000** — you'll be sent straight to the login
screen. The SQLite database (`coderspace.db`) is created automatically on
first run, along with a default admin account.

### Default admin login
```
username: shridharpatil
password: prajshri@1103
```
Change this password before using the app for real — either add a
"change password" flow, or update it directly:
```bash
python3 -c "
from werkzeug.security import generate_password_hash
import sqlite3
conn = sqlite3.connect('coderspace.db')
conn.execute('UPDATE users SET password_hash = ? WHERE username = \"shridharpatil\"',
             (generate_password_hash('YOUR-NEW-PASSWORD'),))
conn.commit()
"
```

## How it works

### For regular users
1. **Register** with a username + password (or **log in** if you already
   have an account — the login page tells you if a username isn't found).
2. **Home page** — pick a language (Python, PowerBI, SQL, JavaScript,
   etc.) and topic, or type a custom topic.
3. **Practice workspace** — write code/notes, then "Submit Practice".
4. **Streaks** are tracked per user *and* per language+topic — Python/Loops
   and PowerBI/DAX (even for the same user) are completely independent:
   - Practice today after practicing yesterday → streak +1
   - Practice again same day → streak holds (no double-count)
   - Miss a day → streak resets to 1 on next practice
5. **Badges** unlock automatically at 7, 14, 21, 30, 60, 100, 365-day
   streaks per topic.
6. **Dashboard** (`/dashboard`) shows all of that user's streaks, badges,
   and recent activity.

### For the admin
Logging in as `admin` skips straight to the **Admin Panel** (`/admin`)
instead of the practice page, showing:
- every registered user
- what language/topic each one is studying, with live streak counts
- total badge count and best streak per user
- a link into each user's full detail page (`/admin/user/<id>`) with
  their complete streak table, badges, and recent practice log
- the ability to remove a user account (and all their data) if needed

## Project structure

```
coderspace/
├── app.py                  # Flask app: auth, streak/badge logic, admin routes
├── requirements.txt
├── coderspace.db             # created automatically on first run
├── templates/
│   ├── base.html            # shared layout, nav, user chip
│   ├── login.html
│   ├── register.html
│   ├── index.html            # language/topic selection + streak overview
│   ├── practice.html          # code/notes workspace
│   ├── dashboard.html
│   ├── admin.html             # all users overview
│   └── admin_user.html         # single user detail (admin only)
└── static/
    ├── style.css              # dark terminal/hacker theme
    └── script.js
```

## Customizing

- **Add languages/topics**: edit `LANGUAGE_TOPICS` in `app.py`.
- **Change badge milestones**: edit `BADGE_MILESTONES` in `app.py` — each
  entry is `(days_required, badge_name, emoji)`.
- **Colors/theme**: CSS variables at the top of `static/style.css`
  (`--green`, `--cyan`, `--yellow`, `--purple`, etc.).
- **Promote another user to admin**: run
  `UPDATE users SET is_admin = 1 WHERE username = 'someuser';` against
  `coderspace.db`, or add an admin-only UI action for it.

## Security notes

- Passwords are hashed with Werkzeug's `generate_password_hash` /
  `check_password_hash` (PBKDF2) — never stored in plain text.
- Change `app.secret_key` in `app.py` to a long random value before any
  real/public deployment.
- Change the default admin password immediately (see above).
- This uses Flask's built-in dev server (`app.run(debug=True)`) which is
  fine for local/personal use — for production, run behind a proper WSGI
  server (gunicorn, waitress, etc.) with `debug=False`.
