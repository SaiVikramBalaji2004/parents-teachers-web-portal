"""Import a trusted student.dat from the original C project. Dry-run by default."""
import argparse
import math
import struct
import portal

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("file")
parser.add_argument("--layout",choices=["win32","win64"],required=True,help="Original compiler's struct layout")
parser.add_argument("--class-id",type=int,required=True)
parser.add_argument("--subject-id",type=int,required=True,help="Subject for the original overall percentage")
parser.add_argument("--encoding",default="utf-8")
parser.add_argument("--apply",action="store_true")
args=parser.parse_args()
fmt=struct.Struct("<i50s2xfI" if args.layout=="win32" else "<i50s2xf4xQ")
with open(args.file,"rb") as f:
    data=f.read()
if len(data)%fmt.size: parser.error("File size does not match the selected struct layout")
records=[]
for roll,name,score,_ in fmt.iter_unpack(data):
    name=name.split(b"\0",1)[0].decode(args.encoding).strip()
    if roll<=0 or not name or len(name)>100 or not math.isfinite(score) or not 0<=score<=100:
        parser.error("Invalid record; verify the original compiler layout and encoding")
    records.append((roll,name,score))
if len({r[0] for r in records})!=len(records): parser.error("Duplicate roll numbers")
print(f"Validated {len(records)} records")
if args.apply:
    with portal.database() as c:
        if not c.execute("SELECT 1 FROM classrooms WHERE id=?",(args.class_id,)).fetchone(): parser.error("Unknown classroom")
        if not c.execute("SELECT 1 FROM subjects WHERE id=?",(args.subject_id,)).fetchone(): parser.error("Unknown subject")
        for roll,name,score in records:
            c.execute("INSERT INTO students(id,name,class_id,attendance) VALUES(?,?,?,100)",(roll,name,args.class_id))
            c.execute("INSERT INTO marks(student_id,subject_id,exam,score,maximum,remarks) VALUES(?,?,'Legacy overall',?,100,'Imported from student.dat')",
                      (roll,args.subject_id,score))
    print("Imported successfully. Attendance defaults to 100% and should be verified.")
else:
    print("Dry run only. Add --apply to write to the portal database.")
