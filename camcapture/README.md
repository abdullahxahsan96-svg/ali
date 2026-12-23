# CamCapture (consent-based)

A small Flask app for Android and desktop browsers. Visitors are told what is collected and must:
1. Click **Enable camera** and accept the browser's camera prompt.
2. Click **Take photo** to create a preview.
3. Check the photo-consent box and click **Submit my photo**.
4. Separately opt in to location sharing, then click **Request my location** and accept the browser prompt.

No photo or coordinates are uploaded before the visitor presses Submit. Location is optional. The page does not imitate another brand or conceal its purpose.

## Requirements
- Python 3.10+
- A modern browser
- HTTPS for public use (camera and geolocation APIs are restricted to secure contexts). `localhost` is allowed for local testing.

## Run locally (Windows PowerShell)
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:CAMCAPTURE_ADMIN_PASSWORD = "Choose-A-Long-Unique-Password"
$env:CAMCAPTURE_SECRET = "replace-with-a-long-random-secret"
$env:CAMCAPTURE_BRAND = "Your Clearly Identified Brand"
$env:CAMCAPTURE_SLUG = "photo-consent"
python app.py
```
Open `http://127.0.0.1:5000` to test the visitor page and `http://127.0.0.1:5000/login` for the dashboard. The dashboard password is the environment variable `CAMCAPTURE_ADMIN_PASSWORD`. If omitted on first run, the development default is `ChangeMe123!`; change it before use. The admin password hash is initialized once in the SQLite database, so deleting `camcapture.db` and restarting is needed to initialize a new password after changing the environment variable.

## Run locally (macOS/Linux)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export CAMCAPTURE_ADMIN_PASSWORD='Choose-A-Long-Unique-Password'
export CAMCAPTURE_SECRET='replace-with-a-long-random-secret'
export CAMCAPTURE_BRAND='Your Clearly Identified Brand'
export CAMCAPTURE_SLUG='photo-consent'
python app.py
```

## Public deployment
Deploy behind a production WSGI server (for example Gunicorn) and HTTPS reverse proxy. Set a strong unique `CAMCAPTURE_SECRET`, `CAMCAPTURE_ADMIN_PASSWORD`, `CAMCAPTURE_BRAND`, and `CAMCAPTURE_SLUG`; set `COOKIE_SECURE=1` when served over HTTPS. Do not use Flask's development server for public deployment. Restrict dashboard access, keep the host patched, back up the database and uploads securely, and delete submissions when no longer needed.

The visitor link will be:
`https://YOUR-DOMAIN.example/c/YOUR-SLUG`

Custom slugs make the link readable, not deceptive. Do not use another organization's identity or imply the page is an unrelated service.

## Notes
- The database stores consent flags, submission time, and optional coordinates. It does not store visitor IP addresses.
- Uploaded photos are stored on the server under `static/uploads/` and served only to authenticated dashboard users; database records are in `camcapture.db`.
- This starter does not include email, cloud storage, account recovery, or rate limiting. Add production-grade protections before exposing it publicly.
