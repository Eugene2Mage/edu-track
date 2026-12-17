# EDUTrack

EDUTrack is an offline-first student and examination management system for Kenyan primary and junior schools using the CBC/CBE curriculum.

## Technology stack

- Python
- Django 5.2 LTS
- SQLite
- HTML5, CSS3 and Bootstrap 5
- JavaScript

## Installation

Windows PowerShell:

```powershell
cd "C:\Users\Mage Eugene\Desktop\Projects\edu-track"
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open http://127.0.0.1:8000/admin/ and sign in with the superuser account.

## Environment variables

Optional production settings:

- `DJANGO_SECRET_KEY`: Django secret key.
- `DJANGO_DEBUG`: Set to `False` for production.
- `DJANGO_ALLOWED_HOSTS`: Comma-separated hostnames.

Development defaults are safe for local use; set a real secret key for deployment.

## Database migrations

```powershell
python manage.py makemigrations accounts
python manage.py migrate
```

The SQLite database is stored at `db.sqlite3`. Existing database records are preserved by migrations.

## Offline operation

After dependencies are installed, EDUTrack runs locally using SQLite. The application does not require cloud services or runtime internet access.
