# USMS frontend setup

This package adds an HTML/CSS/JavaScript browser interface to the existing Flask/MySQL project. It is not a replacement backend.

1. Commit the already-tested events, notices and dashboard backend files first.
2. Extract this archive. Copy its `backend/usms_web.py` into your existing USMS `backend` folder. Copy the three files in its `frontend` folder into your existing USMS `frontend` folder. Do not replace `backend/app.py`, `.env` or the database.
3. In `backend/app.py`, add `from usms_web import web_bp` alongside the other imports.
4. Immediately after the other Blueprint registrations, add `app.register_blueprint(web_bp)`. Save the file.
5. In Terminal 1, stop the previous Flask process with Ctrl+C and run:
   ```powershell
   python -m py_compile backend/usms_web.py backend/app.py
   python backend/app.py
   ```
6. Visit http://127.0.0.1:5000/app in your browser. Do not open index.html directly. The original root health-check API remains unchanged.
7. Sign in as the existing student, sports administrator or system administrator. Use the passwords you set locally. The student registration UI also fetches departments from MySQL using the new read-only /api/departments endpoint.

## Smoke checks
- Student: sign in, view dashboard, search equipment, borrow one available item, inspect borrowings and waiting requests, view fines, events and notices.
- Sports administrator: sign in, view the same inventory and active loans, verify the test return, add/edit a test notice and event; check dashboard totals.
- System administrator: sign in and check the additional user/department statistics.
- Logout and refresh; the sign-in screen should reappear.
- When stock changes, the interface uses your already implemented API logic.

## Notes
- This is a local-development UI using same-origin session cookies. It is not production-ready: add CSRF protection, rate limiting, HTTPS, secure deployment settings and complete integration/concurrency tests before public deployment. Never put your credentials into frontend source.
- No additional Python/JavaScript package is required for the frontend. The web module assumes the same db.py and MySQL schema already implemented in your USMS repository.
- Event and borrowing date display preserves the local wall-clock values returned by the existing Flask backend. Timezone handling should be standardized before deployment.
- System administrator sees system-level statistics plus sports-admin capabilities, but dedicated account-management APIs are not yet implemented.
- Match results and team tournaments are outside this package.
- Python syntax and JavaScript syntax checks passed. Live integration with your Windows MySQL/Flask server has not been tested in this workspace. Browser smoke testing was blocked here by a missing Chromium executable.
