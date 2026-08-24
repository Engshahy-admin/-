# Miyar Exam — Online MVP

Arabic RTL online exam platform for **مِعيار**.

## Included
- Admin and Student login
- Question bank
- Student accounts
- Exam creation with Easy/Medium/Hard distribution
- Different randomized questions per student
- Randomized answer order
- Countdown timer with server-side deadline
- Autosave of answers every 10 seconds
- Automatic grading and results
- PostgreSQL support for online deployment
- SQLite fallback for local testing
- Responsive mobile interface

## Default demo admin
- Username: `admin`
- Password: `admin123`

For production, set `ADMIN_PASSWORD` and `SECRET_KEY` environment variables.

## Local run
```bash
pip install -r requirements.txt
python app.py
```
Open `http://127.0.0.1:5000`.

## Render deployment
The included `render.yaml` creates a web service and PostgreSQL database. After deploying, set `ADMIN_PASSWORD` when prompted.
