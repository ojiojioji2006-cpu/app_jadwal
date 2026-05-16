import os
import json
import sqlite3
from datetime import timedelta, date, datetime

from flask import Flask, render_template, request, redirect, session, flash, jsonify
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from auth import AuthService
from service import TaskService
from notif import send_email_notification, send_push_notification

app = Flask(__name__)

# ─── Config ──────────────────────────────────────────────────────────────────
app.secret_key = os.environ.get("SECRET_KEY", os.urandom(24))
app.permanent_session_lifetime = timedelta(minutes=30)

# Email (gunakan env variable, jangan hardcode)
app.config["MAIL_SERVER"]   = os.environ.get("MAIL_SERVER", "smtp.gmail.com")
app.config["MAIL_PORT"]     = int(os.environ.get("MAIL_PORT", 587))
app.config["MAIL_USE_TLS"]  = True
app.config["MAIL_USERNAME"] = os.environ.get("MAIL_USERNAME", "")  # email pengirim
app.config["MAIL_PASSWORD"] = os.environ.get("MAIL_PASSWORD", "")  # app password Gmail

# VAPID keys untuk browser push (generate sekali, simpan di env)
VAPID_PRIVATE_KEY = os.environ.get("VAPID_PRIVATE_KEY", "MIGHAgEAMBMGByqGSM49AgEGCCqGSM49AwEHBG0wawIBAQQgQ6s8R3gWJilmT4hVABnPwpuA51lmUAcZzO7qk5RC7kmhRANCAARzfkrkx3gbzWKYhx00ZSBkCiXxxZPGCfDxjguHZwWMqR86r6fqSuChkenS3sJKtVV4cFst9/M6SpY6KLYwWWNe")
VAPID_PUBLIC_KEY  = os.environ.get("VAPID_PUBLIC_KEY",  "BHN-SuTHeBvNYpiHHTRlIGQKJfHFk8YJ8PGOC4dnBYypHzqvp-pK4KGR6dLewkq1VXhwWy338zpKljootjBZY14")
VAPID_CLAIMS      = {"sub": "mailto:admin@ubbg.ac.id"}

auth_service = AuthService()

# ─── Helper ──────────────────────────────────────────────────────────────────

def login_required():
    if "username" not in session:
        return redirect("/login")
    return None

def get_task_service():
    return TaskService(session["username"])

def get_db():
    return sqlite3.connect("database.db")

# ─── Scheduler: cek tugas H-1 setiap hari pukul 08.00 ───────────────────────

def check_deadlines():
    """Kirim notifikasi untuk tugas yang deadline-nya besok."""
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    conn = get_db()
    rows = conn.execute("""
        SELECT t.id, t.title, t.date, u.username, u.email, u.push_subscription
        FROM tasks t
        JOIN users u ON t.username = u.username
        WHERE t.date = ?
    """, (tomorrow,)).fetchall()
    conn.close()

    for row in rows:
        task_id, title, task_date, username, email, push_sub = row
        msg = f"Tugas '{title}' deadline besok ({task_date})!"

        # Email
        if email:
            send_email_notification(
                app, email, username, title, task_date
            )

        # Browser push
        if push_sub:
            try:
                sub = json.loads(push_sub)
                send_push_notification(sub, msg, VAPID_PRIVATE_KEY, VAPID_PUBLIC_KEY, VAPID_CLAIMS)
            except Exception as e:
                print(f"Push error untuk {username}: {e}")

# Jalankan scheduler saat app start
scheduler = BackgroundScheduler()
scheduler.add_job(
    check_deadlines,
    CronTrigger(hour=8, minute=0),
    id="deadline_check",
    replace_existing=True
)
scheduler.start()

# ─── Auth Routes ─────────────────────────────────────────────────────────────

@app.route("/login", methods=["GET", "POST"])
def login():
    if "username" in session:
        return redirect("/")
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        ip = request.remote_addr

        blocked, wait = auth_service.is_rate_limited(ip)
        if blocked:
            flash(f"Terlalu banyak percobaan. Coba lagi dalam {wait} detik.", "error")
            return render_template("login.html")

        if auth_service.login(username, password):
            auth_service.reset_attempts(ip)
            session.permanent = True
            session["username"] = username
            return redirect("/")
        else:
            auth_service.record_failed(ip)
            remaining = auth_service.remaining_attempts(ip)
            flash(f"Username atau password salah. Sisa percobaan: {remaining}.", "error")

    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if "username" in session:
        return redirect("/")
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm  = request.form.get("confirm", "")
        email    = request.form.get("email", "").strip()

        if not username or not password:
            flash("Username dan password wajib diisi.", "error")
        elif len(username) < 3:
            flash("Username minimal 3 karakter.", "error")
        elif len(password) < 6:
            flash("Password minimal 6 karakter.", "error")
        elif password != confirm:
            flash("Konfirmasi password tidak cocok.", "error")
        elif auth_service.register(username, password, email):
            flash("Akun berhasil dibuat! Silakan login.", "success")
            return redirect("/login")
        else:
            flash("Username sudah digunakan.", "error")

    return render_template("register.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

# ─── Task Routes ─────────────────────────────────────────────────────────────

@app.route("/")
def index():
    redir = login_required()
    if redir: return redir
    tasks = get_task_service().get_all()
    today = date.today().isoformat()
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    return render_template("index.html",
        tasks=tasks,
        username=session["username"],
        today=today,
        tomorrow=tomorrow,
        vapid_public_key=VAPID_PUBLIC_KEY
    )


@app.route("/add", methods=["POST"])
def add():
    redir = login_required()
    if redir: return redir
    title = request.form.get("task", "").strip()
    date_ = request.form.get("date", "").strip()
    time_ = request.form.get("time", "").strip()
    if title and date_:
        get_task_service().add_task(title, date_, time_)
    return redirect("/")


@app.route("/delete/<int:task_id>")
def delete(task_id):
    redir = login_required()
    if redir: return redir
    get_task_service().delete_task(task_id)
    return redirect("/")

# ─── Push Subscription ───────────────────────────────────────────────────────

@app.route("/subscribe", methods=["POST"])
def subscribe():
    redir = login_required()
    if redir: return jsonify({"error": "unauthorized"}), 401
    data = request.get_json()
    sub_json = json.dumps(data)
    conn = get_db()
    conn.execute(
        "UPDATE users SET push_subscription = ? WHERE username = ?",
        (sub_json, session["username"])
    )
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})


@app.route("/unsubscribe", methods=["POST"])
def unsubscribe():
    redir = login_required()
    if redir: return jsonify({"error": "unauthorized"}), 401
    conn = get_db()
    conn.execute(
        "UPDATE users SET push_subscription = NULL WHERE username = ?",
        (session["username"],)
    )
    conn.commit()
    conn.close()
    return jsonify({"status": "ok"})


@app.route("/vapid-public-key")
def vapid_public_key():
    return jsonify({"key": VAPID_PUBLIC_KEY})

# ─── Service Worker ──────────────────────────────────────────────────────────

@app.route("/sw.js")
def service_worker():
    from flask import Response
    sw_code = """
self.addEventListener('push', function(event) {
    const data = event.data ? event.data.json() : {};
    const title = data.title || 'To-Do App UBBG';
    const options = {
        body: data.body || 'Ada tugas yang akan deadline!',
        icon: '/static/icon.png',
        badge: '/static/icon.png',
        vibrate: [200, 100, 200],
        data: { url: data.url || '/' }
    };
    event.waitUntil(self.registration.showNotification(title, options));
});

self.addEventListener('notificationclick', function(event) {
    event.notification.close();
    event.waitUntil(clients.openWindow(event.notification.data.url));
});
"""
    return Response(sw_code, mimetype="application/javascript")


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG", "false").lower() == "true")
