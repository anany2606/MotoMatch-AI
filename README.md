# MotoMatch AI v2

AI bike and scooter recommendations for **India and the USA**, with skill-gap coaching, a week-by-week learning roadmap, ownership cost, riding-gear advice, compare, saved list, account tools and 5 languages (English, Hindi, Kannada, Tamil, Telugu).
Stack: Python (Flask + scikit-learn) backend, plain HTML/CSS/JavaScript PWA frontend, SQLite. No frontend framework or build step.

## v3: what changed
- **Home hub after login:** choose *Bikes and scooters*, *Riding gear* or *Hot launches*. The admin announcement shows here.
- **Bike budget page:** type a min and max budget or use the sliders and presets. The list updates as you type and shows every bike in that range, including the TVS Apache and Honda Hornet models.
- **Riding gear page:** its own budget, riding style and optional city. Builds a helmet, jacket, pants, boots, gloves and (for sports/adventure) back protector kit, picks the best tier each part can afford, and shows the cheapest complete kit when the budget is too small. Items link to Amazon/Flipkart (India) or Amazon/RevZilla (USA) searches, and to a Google Maps store search when a city is given.
- **Hot launches:** LinkedIn-style feed. Admins post bike launches or personal reviews (optionally tagged to a bike). Members react (like, fire, insightful) and comment, and can delete their own comments.
- **Settings:** notification on/off and password change (current password required; other devices are signed out).
- **Admin only:** Insights and the Admin page (site-wide announcement, show/hide Hot launches, turn gear recommendations on/off). Admin status is enforced on the server, not just hidden in the UI.
- **3D background:** a rotating wireframe of sports bikes drawn on a canvas (fully 3D geometry, rendered every frame). It stays still when the device asks for reduced motion.

### Creating the admin account
    cd backend
    python create_admin.py <username> <password>      # creates or promotes an admin
Admins are never created through the app. This script is the only path that skips the normal password policy, so use a strong password for real deployments.

### Gear and bike data
`backend/gear.csv` is the gear catalogue (edit in Excel). Prices are estimates. Stock and local availability are *not* checked: the app links to shop searches and says so.

### Known limits (v3)
- Notifications are a stored preference only. No push or email is sent yet.
- The Hot-launch feed has no image upload, moderation queue or edit button.
- The new pages are in English. The Hindi, Kannada, Tamil and Telugu translations fall back to English for the 13 keys that were missing (flagged for native review).
- The 3D background is an abstract wireframe, not photo-realistic bike images.

## Run it
    cd backend
    pip install -r requirements.txt
    python app.py                 # open http://localhost:5000   (model.joblib is already trained)
Optional: `python train_model.py` (retrain), `python evaluate.py` (refresh the Insights tab numbers).

## Test it
    pip install -r backend/requirements-dev.txt && python -m playwright install chromium
    ./run_tests.sh                # 67 backend/consistency tests + 88 real-browser checks
Backend only: `cd backend && python -m unittest discover -s tests -t .`

## Features
- **Recommend:** ML predicts the best category (9 classes), then bikes are filtered (budget, beginner power limits, licence, petrol/electric) and ranked by seat-height, weight, budget use and rider ability. Every card explains *why*, shows skill readiness, on-road price, monthly running cost, 3-year cost and minimum riding gear.
- **Rider profile:** height, weight, experience, budget, use, style, daily distance, road type, pillion, licence class (India: gearless-only), petrol/electric.
- **Search + skill gap:** per-skill gap, months to learn, fit checks (seat, weight, licence, pillion, budget), stepping-stone bikes, and a tick-off **learning roadmap** (progress saved on the device).
- **Compare** 2-3 bikes, **Saved** list with share (native share sheet, clipboard or WhatsApp), **History** with re-run.
- **Insights:** honest model evaluation (baselines, top-3, confusion matrix, constraint checks, real feedback count).
- **Accounts:** register/login, forgot/reset password by email, log out all devices, download my data, delete my account, login rate limiting.
- **Product:** light/dark carbon theme, onboarding, offline banner + service worker, installable PWA, keyboard/screen-reader labels, responsive to 320px.

## Configuration (environment variables, see .env.example)
`MOTOMATCH_SECRET` (required in production: the app refuses to start with the default), `MOTOMATCH_ENV=production`, `MOTOMATCH_DB`, `MOTOMATCH_URL` (reset links), `MOTOMATCH_CORS` (allowed origins), `SMTP_*` (email), `TRUST_PROXY=1` behind a reverse proxy. Without `SMTP_HOST` no email is sent: set `MOTOMATCH_DEV=1` in development to see reset links in the log.

## Deploy
`cp .env.example .env`, edit it, then `docker compose up -d --build` (serves on port 8000; put HTTPS in front, e.g. Caddy or nginx). Or `gunicorn wsgi:app` on any Python host.
The login rate limiter is in memory, so run one gunicorn worker (the Dockerfile uses 1 worker + 8 threads). For several workers, move the limiter to Redis. To use PostgreSQL, replace `db.py` (the SQL is plain and portable).

## Mobile apps (Android / iOS)
1. Deploy the backend over HTTPS. Set `window.MOTOMATCH_API` in `frontend/config.js` to its URL, and add `capacitor://localhost,http://localhost` to `MOTOMATCH_CORS`.
2. `npm install`, `npx cap add android`, `npx cap add ios`, add a 1024px `resources/icon.png`, `npx @capacitor/assets generate`, `npx cap sync`.
3. Play Store: build a signed AAB in Android Studio ($25 one-time fee). App Store: Xcode on a Mac ($99/year). Apple often rejects thin web wrappers, so add native features (push, share, biometrics) before submitting.
4. Both stores need a privacy-policy URL (`frontend/privacy.html` is a template: fill in your details and have it reviewed).

## Data and images
`backend/bikes.csv` is the catalogue (78 bikes: premium, commuters, street/sports, Royal Enfield classics, scooters, 4 EV scooters). Edit it in Excel; every row has `source` and `last_verified`. **All prices and specs are my estimates, verify before publishing.** For photos put `frontend/img/<slug>.jpg` (names in `frontend/img/README.txt`); without a photo the app draws an illustration.

## Honest limits
- The rider dataset is **synthetic** (rules + 3% noise). The 97.6% accuracy shows the model reproduces those rules, not real-world satisfaction. Collect thumbs feedback, then `python retrain_with_feedback.py` (needs 50+ helpful responses).
- Skill levels, learning times and costs are rule-of-thumb estimates, not a safety certification.
- Reason sentences from the server are English only; the interface chrome is translated. Have native speakers review the Hindi/Kannada/Tamil/Telugu strings.
- Not included: push notifications (need Firebase/APNs accounts), real bike photos (licensing), 360-degree views, PostgreSQL, a Redis rate limiter, a published store listing.
