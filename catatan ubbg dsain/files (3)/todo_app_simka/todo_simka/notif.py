import json
from pywebpush import webpush, WebPushException


# ─── Browser Push ────────────────────────────────────────────────────────────

def send_push_notification(subscription: dict, message: str,
                            private_key: str, public_key: str, claims: dict):
    """Kirim browser push notification ke satu subscriber."""
    payload = json.dumps({
        "title": "⏰ Pengingat Tugas UBBG",
        "body": message,
        "url": "/"
    })
    try:
        webpush(
            subscription_info=subscription,
            data=payload,
            vapid_private_key=private_key,
            vapid_claims=claims,
        )
        print(f"[PUSH] Terkirim: {message}")
    except WebPushException as e:
        print(f"[PUSH] Gagal: {e}")


# ─── Email ───────────────────────────────────────────────────────────────────

def send_email_notification(app, to_email: str, username: str,
                             task_title: str, task_date: str):
    """Kirim email pengingat deadline tugas."""
    import smtplib
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText

    mail_user = app.config.get("MAIL_USERNAME")
    mail_pass = app.config.get("MAIL_PASSWORD")
    mail_server = app.config.get("MAIL_SERVER", "smtp.gmail.com")
    mail_port = app.config.get("MAIL_PORT", 587)

    if not mail_user or not mail_pass:
        print("[EMAIL] Konfigurasi email belum diisi, skip.")
        return

    subject = f"⏰ Pengingat: Tugas '{task_title}' Deadline Besok!"
    html_body = f"""
    <html>
    <body style="font-family: Poppins, Arial, sans-serif; background: #f5f7ff; padding: 30px;">
      <div style="max-width:480px; margin:auto; background:#fff; border-radius:12px;
                  box-shadow:0 4px 20px rgba(74,108,247,0.1); overflow:hidden;">

        <!-- Header -->
        <div style="background:linear-gradient(135deg,#4a6cf7,#6a3de8);
                    padding:28px 32px; text-align:center;">
          <h1 style="color:#fff; font-size:20px; margin:0; letter-spacing:-0.3px;">
            ⏰ Pengingat Tugas
          </h1>
          <p style="color:rgba(255,255,255,0.8); font-size:12px; margin:6px 0 0;">
            Universitas Bina Bangsa Getsempena
          </p>
        </div>

        <!-- Body -->
        <div style="padding:28px 32px;">
          <p style="color:#444; font-size:14px; margin:0 0 16px;">
            Halo <strong>{username}</strong>,
          </p>
          <p style="color:#444; font-size:14px; margin:0 0 20px;">
            Jangan sampai lupa! Kamu punya tugas yang deadline-nya <strong>besok</strong>:
          </p>

          <!-- Task card -->
          <div style="background:#f0f3ff; border-left:4px solid #4a6cf7;
                      border-radius:8px; padding:16px 20px; margin-bottom:24px;">
            <p style="font-size:15px; font-weight:600; color:#1a1a2e; margin:0 0 6px;">
              📋 {task_title}
            </p>
            <p style="font-size:12px; color:#666; margin:0;">
              📅 Deadline: <strong>{task_date}</strong>
            </p>
          </div>

          <p style="color:#888; font-size:12px; margin:0 0 20px;">
            Segera selesaikan dan upload tugasmu sebelum deadline ya!
          </p>

          <a href="http://localhost:5000"
             style="display:inline-block; background:linear-gradient(135deg,#4a6cf7,#6a3de8);
                    color:#fff; text-decoration:none; padding:11px 24px;
                    border-radius:6px; font-size:13px; font-weight:600;">
            Lihat Tugas →
          </a>
        </div>

        <!-- Footer -->
        <div style="padding:16px 32px; background:#f9f9f9; border-top:1px solid #eee;
                    text-align:center;">
          <p style="color:#aaa; font-size:11px; margin:0;">
            © 2026 To-Do App UBBG · Email ini dikirim otomatis, jangan dibalas.
          </p>
        </div>
      </div>
    </body>
    </html>
    """

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = f"To-Do UBBG <{mail_user}>"
    msg["To"]      = to_email
    msg.attach(MIMEText(html_body, "html"))

    try:
        with smtplib.SMTP(mail_server, mail_port) as server:
            server.ehlo()
            server.starttls()
            server.login(mail_user, mail_pass)
            server.sendmail(mail_user, to_email, msg.as_string())
        print(f"[EMAIL] Terkirim ke {to_email}")
    except Exception as e:
        print(f"[EMAIL] Gagal ke {to_email}: {e}")
