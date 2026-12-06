# TimeBank

Say you know Python and want to learn photography. You spend half an hour helping someone write their first Python script. That earns you 30 credits, which you can spend on a photography lesson with someone else.

That’s the idea behind TimeBank. You can learn from anyone in the community, even if they don’t need the skill you teach.

## How a booking works

Everyone starts with 60 credits. One credit is worth one minute.

Under **Teaching**, you can describe a skill you’d like to share and post a time that works for you. Sessions can last 15, 30, 45 or 60 minutes. All times are shown in India Standard Time.

Under **Explore**, you can search for a skill, read reviews and request a session. If you book 45 minutes, your wallet shows 15 credits available and 45 reserved. You can still spend those 15 credits on another lesson.

If the mentor declines or either of you cancels before the lesson starts, the reserved credits go back into your available balance. After the lesson ends, both of you confirm that it took place. The mentor then receives the credits and you can leave a review.

## Run it on your computer

Open a terminal in the folder containing `manage.py`. The project was tested with Python 3.12. It uses SQLite by default, so you can try it without setting up a database server.

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver
```

### macOS and Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Open [TimeBank](http://127.0.0.1:8000/) in your browser. Keep the terminal open while you use the app.

## Try a lesson in two browser windows

The `seed_demo` command creates sample accounts and lessons. You can try a booking from both sides in a couple of minutes.

1. Sign in as `sahil` with the password `LearnTogether!42`. Find **Street photography** and request a slot.
2. Open a private browser window and sign in as `neha` with the same password. Go to **My sessions**, accept the request and enter a meeting place.
3. Return to Sahil’s window and refresh **My sessions**. You should see the meeting place Neha entered.
4. Cancel the booking before it starts. Open **Wallet** to see the credits return to your balance.

If you create your own account, look in the terminal for the activation link. During local development, Django prints emails there. Use the demo accounts only on your own computer.

## Inside the project

The backend uses Python, Django and Django REST Framework. The interface uses Django templates, HTML, CSS and JavaScript.

One question shaped the booking logic. What happens if two students request the same lesson at the same time?

On PostgreSQL, TimeBank locks both wallets in a consistent order before checking the calendars and reserving credits. A database constraint also prevents two active bookings for the same slot. The booking and wallet changes happen in one transaction. If either part fails, Django rolls back both.

You can follow that logic in [services.py](bank/services.py), see the database rules in [models.py](bank/models.py) and find the API endpoints in [urls.py](config/urls.py).

## Running the tests

With your virtual environment active, run the following commands.

```bash
python manage.py check
python manage.py test
```

On Windows, you can use `.\.venv\Scripts\python.exe` in place of `python` without activating the environment.

The [test suite](bank/tests.py) covers credit transfers, refunds, overlapping bookings and what happens when a transaction fails. SQLite runs nine tests. The tenth uses two simultaneous requests and requires PostgreSQL. GitHub Actions runs all ten on each push and pull request.

## Hosting notes

Use a fresh PostgreSQL database and set the environment variables listed in [.env.example](.env.example) on your host. Django reads them from the environment. Set `DEBUG=0`, configure HTTPS and email delivery, then run migrations and collect static files.

```bash
python manage.py migrate
python manage.py collectstatic --noinput
gunicorn config.wsgi:application --bind 0.0.0.0:$PORT
```

Schedule `python manage.py expire_requests` every few minutes to release credits for unanswered requests once their start time passes.

One limitation is worth knowing about. If a mentor accepts a lesson and only one person confirms it afterwards, the credits stay reserved. There’s currently no way to resolve that disagreement inside the app.
