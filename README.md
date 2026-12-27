# StudyTrack

A minimal study-time tracker. Every registered user appears automatically in the community leaderboard. Users can view each other's public dashboards, but can only add/delete their own entries.

## Deploy to Vercel + Neon

1. Keep `main.py`, `api/index.py`, `vercel.json`, and `requirements.txt` at the repository root in the structure shown below.
2. In Vercel, open **Project → Settings → Environment Variables** and add:
   - `DATABASE_URL`: Neon PostgreSQL connection string (the full URL, including username, password, host, database, and `sslmode=require`).
   - `SECRET_KEY`: a long random secret value.
3. Apply the variables to **Production** (and Preview if you use preview deployments), save, then redeploy the latest deployment.

Expected structure:

```text
studytrack/
├── api/
│   └── index.py
├── main.py
├── requirements.txt
└── vercel.json
```

`api/index.py` is the Vercel serverless entry point. It imports the Flask `app` from `main.py`, and `vercel.json` rewrites site paths to that function so `/`, `/login`, `/signup`, and the other Flask routes reach the application.

## Run locally

```bash
pip install -r requirements.txt
python main.py
```

Open http://127.0.0.1:5000. Without `DATABASE_URL`, the app uses SQLite locally. On Vercel, use Neon because serverless local files are not persistent.

## Important

Never commit `.env` files, database connection strings, or secret keys to GitHub. The leaderboard and public profiles show activity names, dates, durations, and notes to logged-in users; do not enter private information in notes.
