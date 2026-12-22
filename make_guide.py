"""Generate the bundled, printable portal guide."""
from pathlib import Path
from pdf_engine import PDF

pdf=PDF()
sections=[
    ("01","Getting started",[
        ("Run locally","Install Python 3.11 or newer. Open a terminal in the project folder and run python portal.py. Visit http://127.0.0.1:8000. The SQLite database is created on first startup."),
        ("Explore the demo","Choose a role on the sign-in screen. Demo accounts use PortalDemo123! . Classroom and subject teachers have different permissions. The parent account is linked to one child."),
        ("Your workspace","The dashboard summarizes the records your account can access. Use the navigation to open students, gradebook, attendance, announcements and inbox. On a phone, open the menu in the top bar.")]),
    ("02","Roles and privacy",[
        ("Classroom teacher","See students in assigned classrooms. Add, edit or delete student records, update attendance and enter marks across subjects in those classrooms. Send announcements and chat with linked parents."),
        ("Subject teacher","See students in assigned classrooms with marks and attendance limited to assigned subjects. Record marks and subject attendance, publish subject announcements and chat with parents."),
        ("Parent","See only linked children. Review marks, attendance and announcements, download a PDF report and message assigned teachers through the portal. No phone number is required."),
        ("Administrator","Create classrooms, subjects and accounts. Assign teachers and link parents to students. Administrators can manage all student records. Use the Administration workspace to set up access.")]),
    ("03","Daily workflows",[
        ("Student records","Open Students to search or sort. Classroom teachers can add a student in an assigned classroom. Open a profile to edit the record or download a PDF. Deleting a student also removes associated marks and messages."),
        ("Marks and attendance","Open Gradebook and choose Record marks. Select the student, subject and assessment, then enter a score and maximum. Saving the same assessment updates the existing result. Use Attendance to record subject attendance or update classroom attendance."),
        ("Announcements","Choose New announcement and select the classroom. Subject teachers also choose their assigned subject. Updates appear for the relevant classroom and linked families."),
        ("Private chat","Open Inbox, select a teacher or parent and write a message. Conversations are linked to a student and, where applicable, a subject. New messages appear automatically while the inbox is open.")]),
    ("04","Data and deployment",[
        ("Storage","The portal uses SQLite with foreign keys and automatic persistence. Tables cover users, classrooms, subjects, teaching assignments, students, child links, marks, subject attendance, announcements, messages and sessions."),
        ("Reports","Open a student profile and select PDF report. The Students page also offers CSV export. Both exports apply the signed-in account's permissions."),
        ("Deployment","For real student data, start with a fresh database and set PORTAL_DEMO=0 plus PORTAL_ADMIN_EMAIL and PORTAL_ADMIN_PASSWORD (12 or more characters). Serve behind HTTPS with PORTAL_SECURE_COOKIE=1. See README.md for deployment and backup instructions."),
        ("Legacy project","The legacy folder preserves the original C project and documentation. Linked-list add, delete, modify and display operations now correspond to scoped database operations. SQLite replaces manual binary save and load.")])
]
for number,title,items in sections:
    pdf.page()
    pdf.rect(0,720,595,122,"0.06 0.16 0.25")
    pdf.text(40,803,11,"CAMPUSBRIDGE  |  PORTAL GUIDE","0.65 0.85 1")
    pdf.text(40,756,27,title,"1 1 1")
    y=682
    for label,body in items:
        pdf.text(40,y,15,label,"0.08 0.33 0.57"); y-=23
        for line in pdf.wrap(body,14,510):
            pdf.text(40,y,14,line); y-=21
        y-=32
    pdf.rect(40,39,515,1,"0.83 0.88 0.93")
    pdf.text(40,23,9,"CampusBridge  |  Teacher and Parent Portal","0.32 0.41 0.50")
    pdf.text(520,23,9,number,"0.32 0.41 0.50")
target=Path(__file__).parent/"output"/"pdf"/"Portal Guide.pdf"
target.parent.mkdir(parents=True,exist_ok=True)
target.write_bytes(pdf.build())
print(target)
