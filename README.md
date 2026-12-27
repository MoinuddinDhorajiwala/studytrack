# StudyTrack

A minimal study-time tracker for a small group. Every registered user appears automatically in the community leaderboard. Users can view each other's public dashboards, but can only add/delete their own entries.

## Features
- Username/password signup and login (no email or OTP)
- Passwords are securely hashed; they are never stored as plain text
- Log custom activities, duration in minutes, date, and optional notes
- Personal dashboard: today, week, month, active days
- Community leaderboard: everyone, ranked by this week's total and daily average
- Public dashboard for every user
- Change username
- Dark/light theme toggle (preference saved in browser)

## Run locally (SQLite)
Python 3.10+ recommended.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
python main.py
```

Open http://127.0.0.1:5000

SQLite is created automatically as `studytrack.db` in the project instance folder.

## Deploy to Vercel + Neon
SQLite is fine locally, but Vercel's function filesystem is not persistent storage. Use Neon PostgreSQL for deployed records.

1. Create a free project at https://neon.com and copy the **pooled** connection string from the Connect dialog.
2. Push this folder to a GitHub repository.
3. Import that repository in Vercel.
4. In Vercel → Project → Settings → Environment Variables, add:
   - `DATABASE_URL` = your Neon pooled connection string
   - `SECRET_KEY` = a long random secret string
5. Deploy. Vercel detects Flask from `requirements.txt` and loads `main.py`.

The app automatically creates its two tables on first startup. No migrations or manual SQL setup are needed for this starter.

## Important privacy note
The leaderboard and public profile pages intentionally show usernames, activity names, dates, durations, and notes to all logged-in users. Do not put private information in notes. If you want notes to be private later, that can be changed easily.

This is a lightweight personal project, not a hardened public authentication service. Use a unique password, do not reuse an important password, and only share the site with people you trust.
