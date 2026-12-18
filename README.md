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
python manage.py makemigrations
python manage.py migrate
```

The SQLite database is stored at `db.sqlite3`. Existing database records are preserved by migrations.

## Authentication and user management

- Sign in at `/login/`.
- Change your password from the dashboard.
- Administrators can create, edit, activate, deactivate, search, filter and reset passwords for users at `/users/`.
- The development server is protected by Django authentication and server-side role checks.

## School and academic structure

Administrators can configure the school profile and logo at **School Profile**, then use the academic navigation to maintain academic years, terms, grades, streams, subjects, and class-subject assignments. Staff roles can view structures; only administrators can create, edit, or change their active status.

Suggested setup order:

1. Complete the school profile.
2. Create an academic year and activate it.
3. Add terms within that year's date range and activate the current term.
4. Configure grades with unique names and ordering (for example Grades 1–9 or your school's Pre-Primary grades).
5. Add streams under each grade and optionally assign a class teacher and capacity.
6. Create the learning areas offered by the school and assign them to grades, optionally selecting a teacher and academic year.

Years and terms are deactivated rather than deleted, preserving history. Logo files are stored under `media/school-logos/`. Install dependencies from `requirements.txt` (including Pillow for image uploads) before running the server.

Administrators can grant the Django permission **Can manage school academic structures** to a headteacher when delegated structure management is required. Other headteachers and all teachers/examination officers have read-only access. Teachers see only grades, streams, subjects, and assignments linked to their teacher account.

## Student management

After creating a school, an active academic year, and grades/streams, authorized administrators or headteachers can register learners from **Students → Register student**. Registration collects student details, one or more guardian records, and an initial grade/stream placement in the active academic year. Exact matching guardian name and telephone details reuse an existing guardian record; otherwise a new guardian is created. Guardian and special-note details are visible only to administrators and headteachers.

Student profiles retain enrolments by year. Use **Change placement** to record a promotion or stream transfer; EDUTrack closes the prior placement and adds a new enrolment plus an immutable movement history entry. Do not edit historical placement directly.

The demo data is fictional and can be created or safely reused by running:

```powershell
python manage.py seed_demo_data
```

The command seeds KAPSAMBO SCHOOL (`KPS-001`), 2027 academic records, Grades 1–9, streams, configurable learning areas, and clearly marked fictional students/guardians. It does not update an existing school profile or create user accounts. If another school is already configured, the demo school is kept as a separate school record.

## Offline operation

After dependencies are installed, EDUTrack runs locally using SQLite and local Bootstrap assets. The application does not require cloud services or runtime internet access.
