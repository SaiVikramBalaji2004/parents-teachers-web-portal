# CampusBridge — Teacher & Parent Portal

A responsive school portal evolved from the original C student record manager. Python, SQLite, HTML, CSS and JavaScript power the local application. No package installation is needed for the local demo.

## Start locally

Install Python 3.11 or newer. From this folder run

~~~powershell
python portal.py
~~~

Open http://127.0.0.1:8000. The database, `portal.sqlite3`, is created on first run. Stop the server with Ctrl+C.

Choose a role on the sign-in screen for the demo. All demo accounts use `PortalDemo123!`.

| Role | Email |
| --- | --- |
| Classroom teacher | classroom@school.test |
| Subject teacher | subject@school.test |
| Parent | parent@school.test |
| Administrator | admin@school.test |

Other seeded accounts include science@school.test, classb@school.test and parent2@school.test. The demo contains fictional students.

## Workspaces

- Classroom teachers manage students and classroom attendance in assigned classes, enter marks, post class announcements and chat with linked parents.
- Subject teachers see students in assigned classes and only their assigned subjects' marks and attendance. They can record those results, post subject announcements and chat with linked parents.
- Parents see only linked children, their results, attendance and relevant announcements. They can download PDF reports and chat with assigned teachers without sharing phone numbers.
- Administrators create classrooms, subjects and accounts, assign teachers, link parents to students, revoke assignments and links, and reset passwords.
- Student search and sorting, CSV export, PDF reports and private inbox conversations are available in the portal. Inbox updates are checked every eight seconds while open.

To onboard a school, sign in as an administrator, create classrooms and subjects, create teacher and parent accounts, assign teachers, add students and link parents. Teachers can then enter marks and attendance.

## Database and access control

SQLite uses foreign keys, WAL mode and immediate persistence. Tables are `users`, `classrooms`, `subjects`, `teaching`, `students`, `children`, `marks`, `subject_attendance`, `announcements`, `messages` and `sessions`.

The server filters student records by authenticated account. Subject access is checked against the classroom and subject assignment for reads, writes and exports. Chat recipients must be linked to the relevant student. Passwords use salted PBKDF2-SHA256. Sessions use random tokens in HttpOnly, SameSite=Strict cookies, with CSRF protection on writes. Login attempts are rate limited in the local process.

## Original C project

The `legacy/` folder preserves the original source and documentation. The original `stud_add`, `stud_del`, `stud_mod` and `stud_show` operations correspond to the student API and views. SQL sorting replaces linked-list sorting. SQLite transactions replace `stud_save` and `stud_load`.

If you have a trusted original `student.dat`, the optional importer supports common Windows C struct layouts. Confirm the original compiler's layout and text encoding first. Create the destination classroom and subject before importing. Run a dry run, for example

~~~powershell
python import_legacy.py student.dat --layout win64 --class-id 1 --subject-id 1
~~~

Add `--apply` to insert the validated records. Roll numbers are preserved, and conflicts roll back the import. The old overall percentage is stored as a "Legacy overall" assessment in the chosen subject. Attendance defaults to 100% and must be verified. Use `--layout win32` for a 32-bit layout and `--encoding` if needed. Back up the database before importing.

## PDF documents

The printable guide is in `output/pdf/Portal Guide.pdf` and is available from the portal sidebar. Student profiles provide individual PDF downloads. Regenerate the guide with

~~~powershell
python make_guide.py
~~~

PDFs embed an available system TrueType font. Set `PORTAL_PDF_FONT` to a suitable TrueType font path for additional language coverage. The lightweight writer does not perform complex-script shaping. Without a font, it falls back to Windows-1252.

## Production deployment

Use a fresh database for real data. Demo accounts and their public passwords must never be used for a real school. Set the environment before the first startup

~~~text
PORTAL_DEMO=0
PORTAL_DB=/persistent/path/portal.sqlite3
PORTAL_ADMIN_EMAIL=admin@your-school.example
PORTAL_ADMIN_PASSWORD=<unique password of at least 12 characters>
PORTAL_SECURE_COOKIE=1
~~~

The initial administrator is created only when the database has no users. Changing `PORTAL_DEMO` on an existing demo database does not remove demo accounts. Keep credentials in a secret manager.

The included Dockerfile runs Gunicorn behind an HTTPS reverse proxy. Mount a persistent volume at `/data` and supply the administrator variables through your deployment secret configuration. For a local HTTP-only container run, set `PORTAL_SECURE_COOKIE=0`. For a non-container Linux deployment, install Gunicorn with `python -m pip install "gunicorn>=23,<24"` and run

~~~sh
gunicorn --preload --workers 2 --threads 4 --bind 127.0.0.1:8000 wsgi:application
~~~

Terminate TLS at a trusted reverse proxy. Restrict direct access to the application port and database files. Before handling real student data, configure centralized rate limiting, monitoring, account lifecycle procedures, retention policies and security review. The built-in Python server is intended for local development. SQLite suits a single host; use a managed relational database and shared session/rate-limit infrastructure for multi-host scaling.

The manifest and service worker support installation where browsers permit it. Only public application assets are cached. Academic data and chat require a live connection.

## Backups

Create a consistent backup while the server is running

~~~powershell
python backup.py portal-backup.sqlite3
~~~

Store backups securely, schedule them regularly and verify restoration on a separate instance.
