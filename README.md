# TimeBank

Exchange skills with other students. Teach 30 minutes of guitar, earn 30 credits, then spend them on a SQL lesson with someone else.

![TimeBank skill discovery screen](preview.png)

Built with Python 3.12, Django 5.2, Django REST Framework, PostgreSQL or SQLite, and a responsive HTML, CSS and JavaScript interface. No Node build or third-party API key is required.

## Run locally

Extract the ZIP, open the folder containing manage.py in VS Code, and start a terminal there. Install Python 3.12 first.

**Windows PowerShell**

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver
~~~

**macOS or Linux**

~~~bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
~~~

Open [localhost](http://127.0.0.1:8000/). Keep the terminal open. Press Ctrl+C to stop. For the remaining commands on Windows, use .\.venv\Scripts\python.exe in place of python.

## Try both sides of a booking

1. Sign in as **sahil** with **LearnTogether!42**. Open Street photography and request a 45-minute slot. Your 60 credits become 15 available and 45 reserved.
2. Open a private browser window and sign in as **neha** with the same demo password. Open My sessions, accept and enter a meeting link or location.
3. Return to Sahil's window and open My sessions. Reload if already there. Cancel before the start time and check that Wallet shows 60 available again.
4. For a full lesson, publish a new slot under Teaching, book it from the other account and accept. After the end time, both users confirm. The learner can now rate the mentor. The automated tests exercise this flow without waiting.
5. Register your own account. The activation link and password reset emails appear in the server terminal during local development. Demo users have no email address.

Use demo credentials only in a disposable local database. Never deploy that database. To inspect records, run **python manage.py createsuperuser** and visit [/admin/](http://127.0.0.1:8000/admin/). Exchange records are read-only there.

## How credits work

Every account starts with 60 credits. All times on the site use India Standard Time. Slots last 15, 30, 45 or 60 minutes.

| Event | Learner available | Learner reserved | Mentor available |
| --- | ---: | ---: | ---: |
| Request 30 minutes | −30 | +30 | 0 |
| Accept | 0 | 0 | 0 |
| Reject or cancel | +30 | −30 | 0 |
| Both confirm after class | 0 | −30 | +30 |

The last two rows are alternative outcomes. The history tracks changes in available credits, so settlement displays zero for the learner.

The booking service in bank/services.py locks wallets in ascending user ID order within an atomic transaction. It checks both participants for overlapping bookings, reserves funds and records the ledger entry together. A conditional unique constraint prevents two live bookings on one slot. SQLite uses immediate write transactions for local use. Use PostgreSQL for concurrent traffic.

Run **python manage.py expire_requests** periodically to refund unanswered requests at their start time. Without a scheduler either participant can still cancel pending requests manually. Accepted sessions require both confirmations after the start time. No automatic dispute resolution, video calling or real-money payments are included.

## API

Sign in at /login/ to use session authentication. Send the CSRF token from the page as X-CSRFToken for writes. Use JSON request bodies. Explore filters search results in the browser.

| Endpoint | Method | Fields or result |
| --- | --- | --- |
| /api/profile/ | GET, PATCH | Personal balance and history. Edit bio and college |
| /api/offers/ | GET, POST | Offers with open slots and reviews. Create with skill, description, level, category |
| /api/offers/{id}/ | PATCH, DELETE | Edit or archive your offer |
| /api/slots/ | POST | offer, start (ISO 8601 with offset), minutes |
| /api/slots/{id}/ | DELETE | Withdraw your free slot |
| /api/sessions/ | GET, POST | Personal bookings. Send slot ID as slot to reserve |
| /api/sessions/{id}/ | POST | action = accept, reject, cancel or confirm. Optional note for meeting details |
| /api/reviews/ | POST | booking, rating (1–5), comment |

## Test

~~~bash
python manage.py check
python manage.py test
~~~

SQLite skips the simultaneous booking test. Set DATABASE_URL to a dedicated PostgreSQL database with permission to create test databases to run all 10 tests. GitHub Actions runs the suite with PostgreSQL on pushes and pull requests.

## Push to GitHub

Create an empty GitHub repository named TimeBank. Replace YOUR_USERNAME below. Run these commands inside the extracted folder.

~~~bash
git init
git add .
git status
git commit -m "Build TimeBank skill exchange with transactional credit reservations"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/TimeBank.git
git push -u origin main
~~~

## Deployment example

Use a Python web service with PostgreSQL, HTTPS and a trusted reverse proxy that sets X-Forwarded-Proto. Configure the variables listed in .env.example in the hosting dashboard. The app reads environment variables directly. It does not load .env files. Use DEBUG=0, a fresh SECRET_KEY, a comma-separated ALLOWED_HOSTS list without schemes, DATABASE_URL and working TLS SMTP credentials for activation and reset emails. Do not run seed_demo on the host.

- Build command — python -m pip install -r requirements.txt && python manage.py collectstatic --noinput
- Release command — python manage.py migrate
- Start command — gunicorn config.wsgi:application --bind 0.0.0.0:$PORT
- Scheduled command every five minutes — python manage.py expire_requests

Run **python manage.py check --deploy** with deployment settings and review the results before opening access. For a public service add abuse controls, backups and a dispute process. This project is a portfolio implementation.
