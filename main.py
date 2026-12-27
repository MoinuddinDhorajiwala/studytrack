import os
from datetime import date, datetime, timedelta
from functools import wraps

from flask import Flask, request, redirect, url_for, session, flash, render_template_string, abort
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import func

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-local-secret")

database_url = os.environ.get("DATABASE_URL", "sqlite:///studytrack.db")
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql+psycopg://", 1)
elif database_url.startswith("postgresql://"):
    database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)

app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}
db = SQLAlchemy(app)


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(30), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    entries = db.relationship("Entry", backref="user", cascade="all, delete-orphan")


class Entry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    activity = db.Column(db.String(60), nullable=False)
    minutes = db.Column(db.Integer, nullable=False)
    notes = db.Column(db.String(250), default="")
    study_date = db.Column(db.Date, nullable=False, default=date.today, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


with app.app_context():
    db.create_all()


def current_user():
    uid = session.get("user_id")
    return db.session.get(User, uid) if uid else None


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def week_start(day=None):
    day = day or date.today()
    return day - timedelta(days=day.weekday())


def minutes_for(user_id, start, end):
    return db.session.query(func.coalesce(func.sum(Entry.minutes), 0)).filter(
        Entry.user_id == user_id, Entry.study_date >= start, Entry.study_date <= end
    ).scalar() or 0


def fmt_minutes(value):
    value = int(value or 0)
    return f"{value // 60}h {value % 60:02d}m"


BASE = """
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ title }} · StudyTrack</title>
<style>
:root{color-scheme:dark;--bg:#0b1020;--panel:#131b2e;--panel2:#1a2540;--text:#edf2ff;--muted:#98a6c5;--line:#293653;--accent:#8b9cff;--green:#48d6a0;--red:#ff7185}
[data-theme="light"]{color-scheme:light;--bg:#f4f6fb;--panel:#fff;--panel2:#edf1fa;--text:#172033;--muted:#68748b;--line:#dce2ee;--accent:#5268df;--green:#168b66;--red:#d94d64}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 Inter,ui-sans-serif,system-ui,-apple-system,Segoe UI,sans-serif}
a{color:inherit;text-decoration:none}.wrap{max-width:1050px;margin:auto;padding:24px 18px 60px}
nav{display:flex;align-items:center;justify-content:space-between;margin-bottom:28px;gap:12px}.brand{font-size:21px;font-weight:800;letter-spacing:-.6px}.brand span{color:var(--accent)}
.navright{display:flex;align-items:center;gap:14px;color:var(--muted);font-size:14px}
button,.btn{border:0;border-radius:10px;background:var(--accent);color:white;padding:10px 14px;font-weight:700;cursor:pointer;font:inherit}
button.ghost,.btn.ghost{background:var(--panel2);color:var(--text);border:1px solid var(--line)}
button.danger{background:transparent;color:var(--red);padding:5px 8px}
h1{font-size:30px;line-height:1.15;letter-spacing:-1px;margin:0 0 7px}h2{font-size:17px;margin:0 0 14px}
.sub{color:var(--muted);margin:0 0 24px}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:13px;margin:20px 0}
.card{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:17px;min-width:0}
.metric{font-size:25px;font-weight:800;letter-spacing:-.8px;margin-top:6px}.muted{color:var(--muted);font-size:13px}
.layout{display:grid;grid-template-columns:1.1fr .9fr;gap:15px}.field{display:flex;flex-direction:column;gap:6px;margin-bottom:12px}
label{font-size:13px;color:var(--muted)}input,textarea{width:100%;background:var(--bg);color:var(--text);border:1px solid var(--line);border-radius:10px;padding:11px 12px;font:inherit;outline:none}
input:focus,textarea:focus{border-color:var(--accent)}textarea{resize:vertical;min-height:70px}
form.inline{display:flex;gap:8px;align-items:center}form.inline button{padding:7px 10px}
table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:11px 7px;border-bottom:1px solid var(--line)}th{color:var(--muted);font-size:12px;font-weight:600}
.right{text-align:right}.rank{color:var(--muted);width:25px}.userlink{font-weight:700}.pill{display:inline-block;background:var(--panel2);border:1px solid var(--line);border-radius:30px;padding:3px 9px;color:var(--muted);font-size:12px}
.flash{padding:10px 13px;border-radius:10px;background:var(--panel2);margin-bottom:12px;color:var(--text)}
.auth{max-width:420px;margin:8vh auto}.auth .card{padding:25px}.auth h1{margin-bottom:5px}
.sectionhead{display:flex;align-items:center;justify-content:space-between;gap:10px;margin:25px 0 12px}
.barlist{display:flex;flex-direction:column;gap:12px}.barrow{display:grid;grid-template-columns:76px 1fr 65px;align-items:center;gap:10px;font-size:13px}
.bar{height:9px;background:var(--panel2);border-radius:20px;overflow:hidden}.fill{height:100%;background:var(--accent);border-radius:20px}
.empty{color:var(--muted);padding:18px 0;text-align:center}
@media(max-width:720px){.grid{grid-template-columns:repeat(2,1fr)}.layout{grid-template-columns:1fr}.wrap{padding:18px 13px 45px}h1{font-size:26px}.navright{gap:8px}}
@media(max-width:390px){.grid{gap:8px}.card{padding:13px}.metric{font-size:21px}}
</style>
<script>
(function(){const t=localStorage.getItem('studytrack-theme')||'dark';document.documentElement.dataset.theme=t;})();
function toggleTheme(){const d=document.documentElement;const t=d.dataset.theme==='dark'?'light':'dark';d.dataset.theme=t;localStorage.setItem('studytrack-theme',t);}
</script>
</head>
<body><div class="wrap">
<nav><a class="brand" href="{{ url_for('home') }}">Study<span>Track</span></a>
<div class="navright"><button class="ghost" onclick="toggleTheme()" type="button">◐ Theme</button>
{% if me %}<a href="{{ url_for('settings') }}">{{ me.username }}</a><a href="{{ url_for('logout') }}">Logout</a>{% endif %}
</div></nav>
{% with messages=get_flashed_messages() %}{% for message in messages %}<div class="flash">{{ message }}</div>{% endfor %}{% endwith %}
{{ body|safe }}
</div></body></html>
"""


def page(title, body, **context):
    # Shared template helper: every page that displays durations gets this formatter.
    context.setdefault("fmt", fmt_minutes)
    return render_template_string(BASE, title=title, body=render_template_string(body, **context),
                                  me=current_user())


@app.route("/")
def home():
    if current_user():
        return redirect(url_for("dashboard"))
    body = """
    <section style="max-width:760px;margin:9vh auto 0;text-align:center;padding:20px 8px">
      <div class="pill" style="margin-bottom:18px">YOUR STUDY JOURNEY, IN ONE PLACE</div>
      <h1 style="font-size:clamp(38px,7vw,64px);line-height:1.05;letter-spacing:-2px">Make every study<br><span style="color:var(--accent)">session count.</span></h1>
      <p class="sub" style="font-size:17px;max-width:570px;margin:20px auto 28px">Track your study time, build consistent habits, and see how you compare with the StudyTrack community.</p>
      <div style="display:flex;justify-content:center;gap:12px;flex-wrap:wrap">
        <a class="btn" href="{{ url_for('signup') }}">Get started</a>
        <a class="btn ghost" href="{{ url_for('login') }}">Log in</a>
      </div>
      <div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(180px,1fr));text-align:left;margin-top:58px">
        <div class="card"><div class="metric">01</div><b>Log your sessions</b><p class="muted">Record what you studied and how long you spent.</p></div>
        <div class="card"><div class="metric">02</div><b>See your progress</b><p class="muted">Review daily, weekly, and monthly study totals.</p></div>
        <div class="card"><div class="metric">03</div><b>Stay motivated</b><p class="muted">Compare weekly progress on the community leaderboard.</p></div>
      </div>
    </section>
    """
    return page("Track your study time", body)


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if len(username) < 3 or len(username) > 30:
            flash("Username must be 3–30 characters.")
        elif len(password) < 6:
            flash("Use a password with at least 6 characters.")
        elif User.query.filter(func.lower(User.username) == username.lower()).first():
            flash("That username is already taken.")
        else:
            user = User(username=username, password_hash=generate_password_hash(password))
            db.session.add(user); db.session.commit()
            session["user_id"] = user.id
            return redirect(url_for("dashboard"))
    body = """
    <div class="auth"><div class="card"><h1>Create account</h1><p class="sub">Start tracking your time.</p>
    <form method="post"><div class="field"><label>Username</label><input name="username" minlength="3" maxlength="30" required autocomplete="username"></div>
    <div class="field"><label>Password</label><input name="password" type="password" minlength="6" required autocomplete="new-password"></div>
    <button style="width:100%">Sign up</button></form><p class="muted">Already have an account? <a href="{{ url_for('login') }}">Log in</a></p></div></div>
    """
    return page("Sign up", body)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        user = User.query.filter(func.lower(User.username) == username.lower()).first()
        if user and check_password_hash(user.password_hash, request.form.get("password", "")):
            session.clear(); session["user_id"] = user.id
            return redirect(url_for("dashboard"))
        flash("Incorrect username or password.")
    body = """
    <div class="auth"><div class="card"><h1>Welcome back</h1><p class="sub">Log in to your study space.</p>
    <form method="post"><div class="field"><label>Username</label><input name="username" required autocomplete="username"></div>
    <div class="field"><label>Password</label><input name="password" type="password" required autocomplete="current-password"></div>
    <button style="width:100%">Log in</button></form><p class="muted">New here? <a href="{{ url_for('signup') }}">Create an account</a></p></div></div>
    """
    return page("Log in", body)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    me = current_user()
    today = date.today()
    ws = week_start(today)
    month_start = today.replace(day=1)
    today_total = minutes_for(me.id, today, today)
    week_total = minutes_for(me.id, ws, today)
    month_total = minutes_for(me.id, month_start, today)
    active_days = db.session.query(func.count(func.distinct(Entry.study_date))).filter(
        Entry.user_id == me.id, Entry.study_date >= ws, Entry.study_date <= today).scalar() or 0
    entries = Entry.query.filter_by(user_id=me.id).order_by(Entry.study_date.desc(), Entry.created_at.desc()).limit(12).all()
    week_avg = week_total / 7
    body = """
    <h1>Hey, {{ me.username }} 👋</h1><p class="sub">A little progress every day adds up.</p>
    <div class="grid">
      <div class="card"><div class="muted">Today</div><div class="metric">{{ fmt(today_total) }}</div></div>
      <div class="card"><div class="muted">This week</div><div class="metric">{{ fmt(week_total) }}</div></div>
      <div class="card"><div class="muted">This month</div><div class="metric">{{ fmt(month_total) }}</div></div>
      <div class="card"><div class="muted">Active days · week</div><div class="metric">{{ active_days }}/7</div></div>
    </div>
    <div class="layout">
      <div class="card"><h2>Log your time</h2>
        <form method="post" action="{{ url_for('add_entry') }}">
          <div class="field"><label>What did you work on?</label><input name="activity" placeholder="e.g. LeetCode, GATE, project" maxlength="60" required></div>
          <div class="field"><label>Duration (minutes)</label><input name="minutes" type="number" min="1" max="1440" placeholder="90" required></div>
          <div class="field"><label>Date</label><input name="study_date" type="date" value="{{ today.isoformat() }}" required></div>
          <div class="field"><label>Notes (optional)</label><textarea name="notes" maxlength="250" placeholder="What did you accomplish?"></textarea></div>
          <button style="width:100%">+ Add activity</button>
        </form>
      </div>
      <div class="card"><h2>Your weekly average</h2><div class="metric">{{ fmt(week_avg) }}</div><p class="muted">Average per calendar day, including days with zero hours.</p>
        <div class="sectionhead"><h2 style="margin:0">Quick links</h2></div>
        <p><a class="btn ghost" href="{{ url_for('leaderboard') }}">View community leaderboard →</a></p>
        <p><a class="btn ghost" href="{{ url_for('settings') }}">Account settings →</a></p>
      </div>
    </div>
    <div class="sectionhead"><h2>Recent activity</h2><a class="muted" href="{{ url_for('history') }}">View all →</a></div>
    <div class="card">
    {% if entries %}<table><tr><th>ACTIVITY</th><th>DATE</th><th class="right">TIME</th><th></th></tr>
    {% for e in entries %}<tr><td><b>{{ e.activity }}</b>{% if e.notes %}<div class="muted">{{ e.notes }}</div>{% endif %}</td><td>{{ e.study_date.strftime('%d %b') }}</td><td class="right">{{ fmt(e.minutes) }}</td><td class="right"><form class="inline" method="post" action="{{ url_for('delete_entry', entry_id=e.id) }}"><button class="danger" title="Delete">×</button></form></td></tr>{% endfor %}</table>
    {% else %}<div class="empty">No activity logged yet. Add your first session above.</div>{% endif %}
    </div>
    """
    return page("Dashboard", body, me=me, today=today, today_total=today_total, week_total=week_total,
                month_total=month_total, active_days=active_days, week_avg=week_avg, entries=entries, fmt=fmt_minutes)


@app.route("/entry", methods=["POST"])
@login_required
def add_entry():
    activity = request.form.get("activity", "").strip()
    try:
        minutes = int(request.form.get("minutes", "0"))
        study_date = date.fromisoformat(request.form.get("study_date", date.today().isoformat()))
    except (ValueError, TypeError):
        flash("Please enter a valid duration and date."); return redirect(url_for("dashboard"))
    if not activity or minutes < 1 or minutes > 1440:
        flash("Please enter an activity and a duration from 1 to 1440 minutes.")
    else:
        db.session.add(Entry(user_id=current_user().id, activity=activity, minutes=minutes,
                             study_date=study_date, notes=request.form.get("notes", "").strip()))
        db.session.commit(); flash("Activity added.")
    return redirect(url_for("dashboard"))


@app.route("/entry/<int:entry_id>/delete", methods=["POST"])
@login_required
def delete_entry(entry_id):
    entry = Entry.query.filter_by(id=entry_id, user_id=current_user().id).first_or_404()
    db.session.delete(entry); db.session.commit(); flash("Activity deleted.")
    return redirect(request.referrer or url_for("dashboard"))


@app.route("/history")
@login_required
def history():
    entries = Entry.query.filter_by(user_id=current_user().id).order_by(Entry.study_date.desc(), Entry.created_at.desc()).all()
    body = """
    <h1>Your history</h1><p class="sub">Every session you've logged.</p><div class="card">
    {% if entries %}<table><tr><th>ACTIVITY</th><th>DATE</th><th class="right">DURATION</th><th></th></tr>
    {% for e in entries %}<tr><td><b>{{ e.activity }}</b>{% if e.notes %}<div class="muted">{{ e.notes }}</div>{% endif %}</td><td>{{ e.study_date.strftime('%d %b %Y') }}</td><td class="right">{{ fmt(e.minutes) }}</td><td class="right"><form class="inline" method="post" action="{{ url_for('delete_entry', entry_id=e.id) }}"><button class="danger">×</button></form></td></tr>{% endfor %}</table>
    {% else %}<div class="empty">No sessions yet.</div>{% endif %}</div>
    """
    return page("History", body, entries=entries, fmt=fmt_minutes)


@app.route("/leaderboard")
@login_required
def leaderboard():
    today = date.today(); ws = week_start(today)
    users = User.query.order_by(User.username.asc()).all()
    rows = []
    for user in users:
        total = minutes_for(user.id, ws, today)
        rows.append({"user": user, "total": total, "average": total / 7})
    rows.sort(key=lambda x: (-x["total"], x["user"].username.lower()))
    body = """
    <h1>Community leaderboard</h1><p class="sub">Everyone on StudyTrack. Weekly totals reset every Monday.</p>
    <div class="card"><table><tr><th>#</th><th>USER</th><th class="right">WEEKLY TOTAL</th><th class="right">DAILY AVG.</th></tr>
    {% for row in rows %}<tr><td class="rank">{{ loop.index }}</td><td><a class="userlink" href="{{ url_for('public_profile', user_id=row.user.id) }}">{{ row.user.username }}</a>{% if row.user.id == me.id %} <span class="pill">You</span>{% endif %}</td><td class="right"><b>{{ fmt(row.total) }}</b></td><td class="right">{{ fmt(row.average) }}</td></tr>{% endfor %}
    </table></div>
    """
    return page("Leaderboard", body, rows=rows, me=current_user(), fmt=fmt_minutes)


@app.route("/user/<int:user_id>")
@login_required
def public_profile(user_id):
    user = db.session.get(User, user_id)
    if not user: abort(404)
    today = date.today(); ws = week_start(today); ms = today.replace(day=1)
    week = minutes_for(user.id, ws, today)
    month = minutes_for(user.id, ms, today)
    total = db.session.query(func.coalesce(func.sum(Entry.minutes), 0)).filter_by(user_id=user.id).scalar() or 0
    entries = Entry.query.filter_by(user_id=user.id).order_by(Entry.study_date.desc(), Entry.created_at.desc()).limit(15).all()
    body = """
    <p class="muted"><a href="{{ url_for('leaderboard') }}">← Community leaderboard</a></p>
    <h1>{{ user.username }}</h1><p class="sub">Public study dashboard</p>
    <div class="grid"><div class="card"><div class="muted">This week</div><div class="metric">{{ fmt(week) }}</div></div>
    <div class="card"><div class="muted">Weekly daily avg.</div><div class="metric">{{ fmt(week / 7) }}</div></div>
    <div class="card"><div class="muted">This month</div><div class="metric">{{ fmt(month) }}</div></div>
    <div class="card"><div class="muted">All-time total</div><div class="metric">{{ fmt(total) }}</div></div></div>
    <div class="card"><h2>Recent activity</h2>{% if entries %}<table><tr><th>ACTIVITY</th><th>DATE</th><th class="right">TIME</th></tr>
    {% for e in entries %}<tr><td><b>{{ e.activity }}</b>{% if e.notes %}<div class="muted">{{ e.notes }}</div>{% endif %}</td><td>{{ e.study_date.strftime('%d %b') }}</td><td class="right">{{ fmt(e.minutes) }}</td></tr>{% endfor %}</table>{% else %}<div class="empty">No activity logged yet.</div>{% endif %}</div>
    """
    return page(user.username, body, user=userr()
    today = date.today()
    ws = week_start(today)
    month_start = today.replace(day=1)
    today_total = minutes_for(me.id, today, today)
    week_total = minutes_for(me.id, ws, today)
    month_total = minutes_for(me.id, month_start, today)
    active_days = db.session.query(func.count(func.distinct(Entry.study_date))).filter(
        Entry.user_id == me.id, Entry.study_date >= ws, Entry.study_date <= today).scalar() or 0
    entries = Entry.query.filter_by(user_id=me.id).order_by(Entry.study_date.desc(), Entry.created_at.desc()).limit(12).all()
    week_avg = week_total / 7
    body = """
    <h1>Hey, {{ me.username }} 👋</h1><p class="sub">A little progress every day adds up.</p>
    <div class="grid">
      <div class="card"><div class="muted">Today</div><div class="metric">{{ fmt(today_total) }}</div></div>
      <div class="card"><div class="muted">This week</div><div class="metric">{{ fmt(week_total) }}</div></div>
      <div class="card"><div class="muted">This month</div><div class="metric">{{ fmt(month_total) }}</div></div>
      <div class="card"><div class="muted">Active days · week</div><div class="metric">{{ active_days }}/7</div></div>
    </div>
    <div class="layout">
      <div class="card"><h2>Log your time</h2>
        <form method="post" action="{{ url_for('add_entry') }}">
          <div class="field"><label>What did you work on?</label><input name="activity" placeholder="e.g. LeetCode, GATE, project" maxlength="60" required></div>
          <div class="field"><label>Duration (minutes)</label><input name="minutes" type="number" min="1" max="1440" placeholder="90" required></div>
          <div class="field"><label>Date</label><input name="study_date" type="date" value="{{ today.isoformat() }}" required></div>
          <div class="field"><label>Notes (optional)</label><textarea name="notes" maxlength="250" placeholder="What did you accomplish?"></textarea></div>
          <button style="width:100%">+ Add activity</button>
        </form>
      </div>
      <div class="card"><h2>Your weekly average</h2><div class="metric">{{ fmt(week_avg) }}</div><p class="muted">Average per calendar day, including days with zero hours.</p>
        <div class="sectionhead"><h2 style="margin:0">Quick links</h2></div>
        <p><a class="btn ghost" href="{{ url_for('leaderboard') }}">View community leaderboard →</a></p>
        <p><a class="btn ghost" href="{{ url_for('settings') }}">Account settings →</a></p>
      </div>
    </div>
    <div class="sectionhead"><h2>Recent activity</h2><a class="muted" href="{{ url_for('history') }}">View all →</a></div>
    <div class="card">
    {% if entries %}<table><tr><th>ACTIVITY</th><th>DATE</th><th class="right">TIME</th><th></th></tr>
    {% for e in entries %}<tr><td><b>{{ e.activity }}</b>{% if e.notes %}<div class="muted">{{ e.notes }}</div>{% endif %}</td><td>{{ e.study_date.strftime('%d %b') }}</td><td class="right">{{ fmt(e.minutes) }}</td><td class="right"><form class="inline" method="post" action="{{ url_for('delete_entry', entry_id=e.id) }}"><button class="danger" title="Delete">×</button></form></td></tr>{% endfor %}</table>
    {% else %}<div class="empty">No activity logged yet. Add your first session above.</div>{% endif %}
    </div>
    """
    return page("Dashboard", body, me=me, today=today, today_total=today_total, week_total=week_total,
                month_total=month_total, active_days=active_days, week_avg=week_avg, entries=entries, fmt=fmt)


@app.route("/entry", methods=["POST"])
@login_required
def add_entry():
    activity = request.form.get("activity", "").strip()
    try:
        minutes = int(request.form.get("minutes", "0"))
        study_date = date.fromisoformat(request.form.get("study_date", date.today().isoformat()))
    except (ValueError, TypeError):
        flash("Please enter a valid duration and date."); return redirect(url_for("dashboard"))
    if not activity or minutes < 1 or minutes > 1440:
        flash("Please enter an activity and a duration from 1 to 1440 minutes.")
    else:
        db.session.add(Entry(user_id=current_user().id, activity=activity, minutes=minutes,
                             study_date=study_date, notes=request.form.get("notes", "").strip()))
        db.session.commit(); flash("Activity added.")
    return redirect(url_for("dashboard"))


@app.route("/entry/<int:entry_id>/delete", methods=["POST"])
@login_required
def delete_entry(entry_id):
    entry = Entry.query.filter_by(id=entry_id, user_id=current_user().id).first_or_404()
    db.session.delete(entry); db.session.commit(); flash("Activity deleted.")
    return redirect(request.referrer or url_for("dashboard"))


@app.route("/history")
@login_required
def history():
    entries = Entry.query.filter_by(user_id=current_user().id).order_by(Entry.study_date.desc(), Entry.created_at.desc()).all()
    body = """
    <h1>Your history</h1><p class="sub">Every session you've logged.</p><div class="card">
    {% if entries %}<table><tr><th>ACTIVITY</th><th>DATE</th><th class="right">DURATION</th><th></th></tr>
    {% for e in entries %}<tr><td><b>{{ e.activity }}</b>{% if e.notes %}<div class="muted">{{ e.notes }}</div>{% endif %}</td><td>{{ e.study_date.strftime('%d %b %Y') }}</td><td class="right">{{ fmt(e.minutes) }}</td><td class="right"><form class="inline" method="post" action="{{ url_for('delete_entry', entry_id=e.id) }}"><button class="danger">×</button></form></td></tr>{% endfor %}</table>
    {% else %}<div class="empty">No sessions yet.</div>{% endif %}</div>
    """
    return page("History", body, entries=entries, fmt=fmt)


@app.route("/leaderboard")
@login_required
def leaderboard():
    today = date.today(); ws = week_start(today)
    users = User.query.order_by(User.username.asc()).all()
    rows = []
    for user in users:
        total = minutes_for(user.id, ws, today)
        rows.append({"user": user, "total": total, "average": total / 7})
    rows.sort(key=lambda x: (-x["total"], x["user"].username.lower()))
    body = """
    <h1>Community leaderboard</h1><p class="sub">Everyone on StudyTrack. Weekly totals reset every Monday.</p>
    <div class="card"><table><tr><th>#</th><th>USER</th><th class="right">WEEKLY TOTAL</th><th class="right">DAILY AVG.</th></tr>
    {% for row in rows %}<tr><td class="rank">{{ loop.index }}</td><td><a class="userlink" href="{{ url_for('public_profile', user_id=row.user.id) }}">{{ row.user.username }}</a>{% if row.user.id == me.id %} <span class="pill">You</span>{% endif %}</td><td class="right"><b>{{ fmt(row.total) }}</b></td><td class="right">{{ fmt(row.average) }}</td></tr>{% endfor %}
    </table></div>
    """
    return page("Leaderboard", body, rows=rows, me=current_user(), fmt=fmt)


@app.route("/user/<int:user_id>")
@login_required
def public_profile(user_id):
    user = db.session.get(User, user_id)
    if not user: abort(404)
    today = date.today(); ws = week_start(today); ms = today.replace(day=1)
    week = minutes_for(user.id, ws, today)
    month = minutes_for(user.id, ms, today)
    total = db.session.query(func.coalesce(func.sum(Entry.minutes), 0)).filter_by(user_id=user.id).scalar() or 0
    entries = Entry.query.filter_by(user_id=user.id).order_by(Entry.study_date.desc(), Entry.created_at.desc()).limit(15).all()
    body = """
    <p class="muted"><a href="{{ url_for('leaderboard') }}">← Community leaderboard</a></p>
    <h1>{{ user.username }}</h1><p class="sub">Public study dashboard</p>
    <div class="grid"><div class="card"><div class="muted">This week</div><div class="metric">{{ fmt(week) }}</div></div>
    <div class="card"><div class="muted">Weekly daily avg.</div><div class="metric">{{ fmt(week / 7) }}</div></div>
    <div class="card"><div class="muted">This month</div><div class="metric">{{ fmt(month) }}</div></div>
    <div class="card"><div class="muted">All-time total</div><div class="metric">{{ fmt(total) }}</div></div></div>
    <div class="card"><h2>Recent activity</h2>{% if entries %}<table><tr><th>ACTIVITY</th><th>DATE</th><th class="right">TIME</th></tr>
    {% for e in entries %}<tr><td><b>{{ e.activity }}</b>{% if e.notes %}<div class="muted">{{ e.notes }}</div>{% endif %}</td><td>{{ e.study_date.strftime('%d %b') }}</td><td class="right">{{ fmt(e.minutes) }}</td></tr>{% endfor %}</table>{% else %}<div class="empty">No activity logged yet.</div>{% endif %}</div>
    """
    return page(user.username, body, user=user, week=week, month=month, total=total, entries=entries, fmt=fmt)


@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    me = current_user()
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        if len(username) < 3 or len(username) > 30:
            flash("Username must be 3–30 characters.")
        elif User.query.filter(User.id != me.id, func.lower(User.username) == username.lower()).first():
            flash("That username is already taken.")
        else:
            me.username = username; db.session.commit(); flash("Username updated.")
            return redirect(url_for("settings"))
    body = """
    <h1>Account settings</h1><p class="sub">Change how your name appears to the community.</p>
    <div class="card" style="max-width:520px"><form method="post"><div class="field"><label>Username</label><input name="username" value="{{ me.username }}" minlength="3" maxlength="30" required></div><button>Save username</button></form>
    <p class="muted" style="margin-top:16px">Your study records stay attached to your account when you change your username.</p></div>
    """
    return page("Settings", body, me=me)


if __name__ == "__main__":
    app.run(debug=True, port=5000)r()
    today = date.today()
    ws = week_start(today)
    month_start = today.replace(day=1)
    today_total = minutes_for(me.id, today, today)
    week_total = minutes_for(me.id, ws, today)
    month_total = minutes_for(me.id, month_start, today)
    active_days = db.session.query(func.count(func.distinct(Entry.study_date))).filter(
        Entry.user_id == me.id, Entry.study_date >= ws, Entry.study_date <= today).scalar() or 0
    entries = Entry.query.filter_by(user_id=me.id).order_by(Entry.study_date.desc(), Entry.created_at.desc()).limit(12).all()
    week_avg = week_total / 7
    body = """
    <h1>Hey, {{ me.username }} 👋</h1><p class="sub">A little progress every day adds up.</p>
    <div class="grid">
      <div class="card"><div class="muted">Today</div><div class="metric">{{ fmt(today_total) }}</div></div>
      <div class="card"><div class="muted">This week</div><div class="metric">{{ fmt(week_total) }}</div></div>
      <div class="card"><div class="muted">This month</div><div class="metric">{{ fmt(month_total) }}</div></div>
      <div class="card"><div class="muted">Active days · week</div><div class="metric">{{ active_days }}/7</div></div>
    </div>
    <div class="layout">
      <div class="card"><h2>Log your time</h2>
        <form method="post" action="{{ url_for('add_entry') }}">
          <div class="field"><label>What did you work on?</label><input name="activity" placeholder="e.g. LeetCode, GATE, project" maxlength="60" required></div>
          <div class="field"><label>Duration (minutes)</label><input name="minutes" type="number" min="1" max="1440" placeholder="90" required></div>
          <div class="field"><label>Date</label><input name="study_date" type="date" value="{{ today.isoformat() }}" required></div>
          <div class="field"><label>Notes (optional)</label><textarea name="notes" maxlength="250" placeholder="What did you accomplish?"></textarea></div>
          <button style="width:100%">+ Add activity</button>
        </form>
      </div>
      <div class="card"><h2>Your weekly average</h2><div class="metric">{{ fmt(week_avg) }}</div><p class="muted">Average per calendar day, including days with zero hours.</p>
        <div class="sectionhead"><h2 style="margin:0">Quick links</h2></div>
        <p><a class="btn ghost" href="{{ url_for('leaderboard') }}">View community leaderboard →</a></p>
        <p><a class="btn ghost" href="{{ url_for('settings') }}">Account settings →</a></p>
      </div>
    </div>
    <div class="sectionhead"><h2>Recent activity</h2><a class="muted" href="{{ url_for('history') }}">View all →</a></div>
    <div class="card">
    {% if entries %}<table><tr><th>ACTIVITY</th><th>DATE</th><th class="right">TIME</th><th></th></tr>
    {% for e in entries %}<tr><td><b>{{ e.activity }}</b>{% if e.notes %}<div class="muted">{{ e.notes }}</div>{% endif %}</td><td>{{ e.study_date.strftime('%d %b') }}</td><td class="right">{{ fmt(e.minutes) }}</td><td class="right"><form class="inline" method="post" action="{{ url_for('delete_entry', entry_id=e.id) }}"><button class="danger" title="Delete">×</button></form></td></tr>{% endfor %}</table>
    {% else %}<div class="empty">No activity logged yet. Add your first session above.</div>{% endif %}
    </div>
    """
    return page("Dashboard", body, me=me, today=today, today_total=today_total, week_total=week_total,
                month_total=month_total, active_days=active_days, week_avg=week_avg, entries=entries, fmt=fmt)


@app.route("/entry", methods=["POST"])
@login_required
def add_entry():
    activity = request.form.get("activity", "").strip()
    try:
        minutes = int(request.form.get("minutes", "0"))
        study_date = date.fromisoformat(request.form.get("study_date", date.today().isoformat()))
    except (ValueError, TypeError):
        flash("Please enter a valid duration and date."); return redirect(url_for("dashboard"))
    if not activity or minutes < 1 or minutes > 1440:
        flash("Please enter an activity and a duration from 1 to 1440 minutes.")
    else:
        db.session.add(Entry(user_id=current_user().id, activity=activity, minutes=minutes,
                             study_date=study_date, notes=request.form.get("notes", "").strip()))
        db.session.commit(); flash("Activity added.")
    return redirect(url_for("dashboard"))


@app.route("/entry/<int:entry_id>/delete", methods=["POST"])
@login_required
def delete_entry(entry_id):
    entry = Entry.query.filter_by(id=entry_id, user_id=current_user().id).first_or_404()
    db.session.delete(entry); db.session.commit(); flash("Activity deleted.")
    return redirect(request.referrer or url_for("dashboard"))


@app.route("/history")
@login_required
def history():
    entries = Entry.query.filter_by(user_id=current_user().id).order_by(Entry.study_date.desc(), Entry.created_at.desc()).all()
    body = """
    <h1>Your history</h1><p class="sub">Every session you've logged.</p><div class="card">
    {% if entries %}<table><tr><th>ACTIVITY</th><th>DATE</th><th class="right">DURATION</th><th></th></tr>
    {% for e in entries %}<tr><td><b>{{ e.activity }}</b>{% if e.notes %}<div class="muted">{{ e.notes }}</div>{% endif %}</td><td>{{ e.study_date.strftime('%d %b %Y') }}</td><td class="right">{{ fmt(e.minutes) }}</td><td class="right"><form class="inline" method="post" action="{{ url_for('delete_entry', entry_id=e.id) }}"><button class="danger">×</button></form></td></tr>{% endfor %}</table>
    {% else %}<div class="empty">No sessions yet.</div>{% endif %}</div>
    """
    return page("History", body, entries=entries, fmt=fmt)


@app.route("/leaderboard")
@login_required
def leaderboard():
    today = date.today(); ws = week_start(today)
    users = User.query.order_by(User.username.asc()).all()
    rows = []
    for user in users:
        total = minutes_for(user.id, ws, today)
        rows.append({"user": user, "total": total, "average": total / 7})
    rows.sort(key=lambda x: (-x["total"], x["user"].username.lower()))
    body = """
    <h1>Community leaderboard</h1><p class="sub">Everyone on StudyTrack. Weekly totals reset every Monday.</p>
    <div class="card"><table><tr><th>#</th><th>USER</th><th class="right">WEEKLY TOTAL</th><th class="right">DAILY AVG.</th></tr>
    {% for row in rows %}<tr><td class="rank">{{ loop.index }}</td><td><a class="userlink" href="{{ url_for('public_profile', user_id=row.user.id) }}">{{ row.user.username }}</a>{% if row.user.id == me.id %} <span class="pill">You</span>{% endif %}</td><td class="right"><b>{{ fmt(row.total) }}</b></td><td class="right">{{ fmt(row.average) }}</td></tr>{% endfor %}
    </table></div>
    """
    return page("Leaderboard", body, rows=rows, me=current_user(), fmt=fmt)


@app.route("/user/<int:user_id>")
@login_required
def public_profile(user_id):
    user = db.session.get(User, user_id)
    if not user: abort(404)
    today = date.today(); ws = week_start(today); ms = today.replace(day=1)
    week = minutes_for(user.id, ws, today)
    month = minutes_for(user.id, ms, today)
    total = db.session.query(func.coalesce(func.sum(Entry.minutes), 0)).filter_by(user_id=user.id).scalar() or 0
    entries = Entry.query.filter_by(user_id=user.id).order_by(Entry.study_date.desc(), Entry.created_at.desc()).limit(15).all()
    body = """
    <p class="muted"><a href="{{ url_for('leaderboard') }}">← Community leaderboard</a></p>
    <h1>{{ user.username }}</h1><p class="sub">Public study dashboard</p>
    <div class="grid"><div class="card"><div class="muted">This week</div><div class="metric">{{ fmt(week) }}</div></div>
    <div class="card"><div class="muted">Weekly daily avg.</div><div class="metric">{{ fmt(week / 7) }}</div></div>
    <div class="card"><div class="muted">This month</div><div class="metric">{{ fmt(month) }}</div></div>
    <div class="card"><div class="muted">All-time total</div><div class="metric">{{ fmt(total) }}</div></div></div>
    <div class="card"><h2>Recent activity</h2>{% if entries %}<table><tr><th>ACTIVITY</th><th>DATE</th><th class="right">TIME</th></tr>
    {% for e in entries %}<tr><td><b>{{ e.activity }}</b>{% if e.notes %}<div class="muted">{{ e.notes }}</div>{% endif %}</td><td>{{ e.study_date.strftime('%d %b') }}</td><td class="right">{{ fmt(e.minutes) }}</td></tr>{% endfor %}</table>{% else %}<div class="empty">No activity logged yet.</div>{% endif %}</div>
    """
    return page(user.username, body, user=user, week=week, month=month, total=total, entries=entries, fmt=fmt)


@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    me = current_user()
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        if len(username) < 3 or len(username) > 30:
            flash("Username must be 3–30 characters.")
        elif User.query.filter(User.id != me.id, func.lower(User.username) == username.lower()).first():
            flash("That username is already taken.")
        else:
            me.username = username; db.session.commit(); flash("Username updated.")
            return redirect(url_for("settings"))
    body = """
    <h1>Account settings</h1><p class="sub">Change how your name appears to the community.</p>
    <div class="card" style="max-width:520px"><form method="post"><div class="field"><label>Username</label><input name="username" value="{{ me.username }}" minlength="3" maxlength="30" required></div><button>Save username</button></form>
    <p class="muted" style="margin-top:16px">Your study records stay attached to your account when you change your username.</p></div>
    """
    return page("Settings", body, me=me)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
