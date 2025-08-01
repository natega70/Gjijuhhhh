from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import os

app = Flask(__name__, static_folder='.', template_folder='templates')
app.secret_key = os.environ.get('FLASK_SECRET', 'غير_هذا_بسِر_قوي_مؤقت')  # استبدل في الإنتاج

DB = "site.db"

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        fullname TEXT,
        email TEXT UNIQUE,
        phone TEXT,
        password TEXT,
        active INTEGER DEFAULT 1,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    ")
    cur.execute("
    CREATE TABLE IF NOT EXISTS admins (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT
    )
    ")
    cur.execute("SELECT * FROM admins WHERE username=?", ("admin",))
    if not cur.fetchone():
        cur.execute("INSERT INTO admins (username, password) VALUES (?, ?)",
                    ("admin", generate_password_hash("admin123")))
    conn.commit()
    conn.close()

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("admin_logged_in"):
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)
    return decorated

@app.route('/')
def home():
    return send_from_directory('.', 'index.html')

@app.route('/about.html')
def about_page():
    return send_from_directory('.', 'about.html')

@app.route('/support.html')
def support_page():
    return send_from_directory('.', 'support.html')

@app.route('/register.html')
def register_page():
    return send_from_directory('.', 'register.html')

@app.route('/login.html')
def login_page():
    return send_from_directory('.', 'login.html')

@app.route('/admin/login', methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        conn = get_db()
        admin = conn.execute("SELECT * FROM admins WHERE username=?", (username,)).fetchone()
        conn.close()
        if admin and check_password_hash(admin["password"], password):
            session["admin_logged_in"] = True
            return redirect(url_for("admin_dashboard"))
        flash("بيانات خاطئة")
        return redirect(url_for("admin_login"))
    return render_template("admin_login.html")

@app.route('/admin/logout')
def admin_logout():
    session.pop("admin_logged_in", None)
    return redirect(url_for("admin_login"))

@app.route('/admin')
@admin_required
def admin_dashboard():
    conn = get_db()
    users = conn.execute("SELECT * FROM users ORDER BY created_at DESC").fetchall()
    conn.close()
    return render_template("admin_dashboard.html", users=users)

@app.route('/admin/toggle/<int:user_id>')
@admin_required
def toggle_user(user_id):
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if user:
        new_state = 0 if user["active"] else 1
        conn.execute("UPDATE users SET active=? WHERE id=?", (new_state, user_id))
        conn.commit()
    conn.close()
    return redirect(url_for("admin_dashboard"))

@app.route('/admin/delete/<int:user_id>')
@admin_required
def delete_user(user_id):
    conn = get_db()
    conn.execute("DELETE FROM users WHERE id=?", (user_id,))
    conn.commit()
    conn.close()
    return redirect(url_for("admin_dashboard"))

@app.route('/register', methods=["POST"])
def register():
    fullname = request.form.get("fullname")
    email = request.form.get("email")
    phone = request.form.get("phone")
    password = request.form.get("password")
    confirm = request.form.get("confirm")
    if password != confirm:
        flash("كلمتا المرور لا تتطابقان")
        return redirect(url_for('register_page'))
    hashed = generate_password_hash(password)
    try:
        conn = get_db()
        conn.execute("INSERT INTO users (fullname, email, phone, password) VALUES (?, ?, ?, ?)",
                     (fullname, email, phone, hashed))
        conn.commit()
    except sqlite3.IntegrityError:
        flash("الإيميل مستخدم بالفعل")
        return redirect(url_for('register_page'))
    finally:
        conn.close()
    flash("تم إنشاء الحساب بنجاح، سجل دخول.")
    return redirect(url_for('login_page'))

@app.route('/login', methods=["POST"])
def login():
    email = request.form.get("email")
    password = request.form.get("password")
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    conn.close()
    if user and check_password_hash(user["password"], password) and user["active"]:
        session["user_email"] = user["email"]
        return f'مرحباً، {user["fullname"]}! لقد سجلت دخولك.'
    flash("بيانات غير صحيحة أو الحساب معطل.")
    return redirect(url_for('login_page'))


@app.route('/account')
def account():
    if not session.get("user_email"):
        return redirect(url_for('login_page'))
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE email=?", (session.get("user_email"),)).fetchone()
    conn.close()
    if not user:
        flash("المستخدم غير موجود.")
        return redirect(url_for('login_page'))
    return f"""<!DOCTYPE html>
<html lang='ar' dir='rtl'>
<head>
  <meta charset='UTF-8'/>
  <meta name='viewport' content='width=device-width, initial-scale=1.0'/>
  <title>حسابي</title>
  <link href='https://fonts.googleapis.com/css2?family=Tajawal:wght@300;500;700&display=swap' rel='stylesheet'>
  <style>
    :root {{ --primary:#1f4eab; font-family:'Tajawal',sans-serif; background:#f4f7fc; }}
    body{{ margin:0; padding:0; }}
    .wrapper{{ max-width:900px; margin:40px auto; background:white; padding:24px; border-radius:10px; box-shadow:0 16px 60px -10px rgba(31,78,171,0.15); }}
    .header{{ display:flex; justify-content:space-between; align-items:center; margin-bottom:20px; }}
    .btn{{ background:var(--primary); color:#fff; padding:10px 16px; border:none; border-radius:6px; cursor:pointer; text-decoration:none; }}
    .field{{ margin-bottom:14px; }}
    label{{ font-weight:600; display:block; margin-bottom:4px; }}
    .info{{ display:flex; gap:30px; flex-wrap:wrap; }}
    .card{{ flex:1 1 250px; background:#f9fbfd; padding:16px; border-radius:8px; }}
  </style>
</head>
<body>
  <div class='wrapper'>
    <div class='header'>
      <div><h2>حسابي</h2></div>
      <div><a href='/' class='btn'>الصفحة الرئيسية</a> <a href='/logout' class='btn' style='background:#555;'>تسجيل خروج</a></div>
    </div>
    <div class='info'>
      <div class='card'>
        <div class='field'><label>الاسم الكامل</label><div>{user['fullname']}</div></div>
        <div class='field'><label>البريد الإلكتروني</label><div>{user['email']}</div></div>
        <div class='field'><label>رقم الهاتف</label><div>{user['phone']}</div></div>
        <div class='field'><label>الحالة</label><div>{'مفعل' if user['active'] else 'معطل'}</div></div>
        <div class='field'><label>أنشئ في</label><div>{user['created_at']}</div></div>
      </div>
    </div>
  </div>
</body>
</html>"""



@app.route('/logout')
def logout():
    session.pop("user_email", None)
    return redirect(url_for('login_page'))


if __name__ == '__main__':
    init_db()
    app.run(debug=True)
