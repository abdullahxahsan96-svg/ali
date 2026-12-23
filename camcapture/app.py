import os, sqlite3, uuid
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort, jsonify, send_from_directory
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from PIL import Image, UnidentifiedImageError

BASE = Path(__file__).resolve().parent
DB_PATH = BASE / "camcapture.db"
UPLOAD_DIR = BASE / "static" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("CAMCAPTURE_SECRET", "change-this-development-secret")
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("COOKIE_SECURE", "0") == "1"

BRAND = os.environ.get("CAMCAPTURE_BRAND", "CamCapture")
PAGE_SLUG = os.environ.get("CAMCAPTURE_SLUG", "consent-demo").strip("/")

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS captures (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            latitude REAL,
            longitude REAL,
            created_at TEXT NOT NULL,
            consent_camera INTEGER NOT NULL,
            consent_location INTEGER NOT NULL
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY, value TEXT NOT NULL
        )""")
        if not con.execute("SELECT 1 FROM settings WHERE key='admin_hash'").fetchone():
            password = os.environ.get("CAMCAPTURE_ADMIN_PASSWORD", "ChangeMe123!")
            con.execute("INSERT INTO settings(key,value) VALUES('admin_hash',?)",
                        (generate_password_hash(password),))

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("login", next=request.path))
        return fn(*args, **kwargs)
    return wrapper

@app.after_request
def security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Permissions-Policy"] = "camera=(self), geolocation=(self)"
    return response

@app.get("/")
def home():
    return redirect(url_for("consent_page", slug=PAGE_SLUG))

@app.get("/c/<slug>")
def consent_page(slug):
    if slug != PAGE_SLUG:
        abort(404)
    return render_template("consent.html", brand=BRAND, slug=PAGE_SLUG)

@app.post("/api/capture")
def receive_capture():
    if request.form.get("consent_camera") != "yes":
        return jsonify(error="Camera consent is required."), 400
    photo = request.files.get("photo")
    if not photo or not photo.filename:
        return jsonify(error="Please take a photo first."), 400
    try:
        img = Image.open(photo.stream)
        img.verify()
        if img.format not in ("JPEG", "PNG", "WEBP"):
            raise ValueError("Unsupported image type")
        photo.stream.seek(0)
        ext = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}[img.format]
    except (UnidentifiedImageError, OSError, ValueError):
        return jsonify(error="Upload must be a valid JPEG, PNG, or WEBP image."), 400

    filename = f"{uuid.uuid4().hex}{ext}"
    photo.save(UPLOAD_DIR / filename)

    location_ok = request.form.get("consent_location") == "yes"
    lat = lon = None
    if location_ok:
        try:
            lat = float(request.form.get("latitude", ""))
            lon = float(request.form.get("longitude", ""))
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError()
        except (TypeError, ValueError):
            location_ok, lat, lon = False, None, None

    created = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with db() as con:
        con.execute("""INSERT INTO captures
            (filename, latitude, longitude, created_at, consent_camera, consent_location)
            VALUES (?,?,?,?,1,?)""", (filename, lat, lon, created, int(location_ok)))
    return jsonify(message="Your submission was received. Thank you."), 201

@app.get("/login")
def login():
    return render_template("login.html", brand=BRAND)

@app.post("/login")
def login_post():
    password = request.form.get("password", "")
    with db() as con:
        row = con.execute("SELECT value FROM settings WHERE key='admin_hash'").fetchone()
    if row and check_password_hash(row["value"], password):
        session.clear()
        session["admin"] = True
        return redirect(request.args.get("next") or url_for("dashboard"))
    flash("Incorrect password.")
    return redirect(url_for("login"))

@app.post("/logout")
@admin_required
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.get("/dashboard")
@admin_required
def dashboard():
    with db() as con:
        rows = con.execute("SELECT * FROM captures ORDER BY id DESC LIMIT 200").fetchall()
    return render_template("dashboard.html", brand=BRAND, captures=rows)

@app.post("/delete/<int:capture_id>")
@admin_required
def delete_capture(capture_id):
    with db() as con:
        row = con.execute("SELECT filename FROM captures WHERE id=?", (capture_id,)).fetchone()
        if row:
            (UPLOAD_DIR / row["filename"]).unlink(missing_ok=True)
            con.execute("DELETE FROM captures WHERE id=?", (capture_id,))
    flash("Capture deleted.")
    return redirect(url_for("dashboard"))

@app.get("/media/<filename>")
@admin_required
def media(filename):
    # Images are served only to authenticated dashboard users.
    if not filename or Path(filename).name != filename:
        abort(404)
    return send_from_directory(UPLOAD_DIR, filename)

@app.get("/health")
def health():
    return {"status": "ok"}

init_db()

if __name__ == "__main__":
    # For local testing only. Use a production WSGI server + HTTPS when deployed.
    app.run(host="127.0.0.1", port=5000, debug=False)
