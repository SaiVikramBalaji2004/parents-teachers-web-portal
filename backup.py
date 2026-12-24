"""Create a consistent SQLite backup without stopping the portal."""
import argparse
import csv
import os
import subprocess
import sqlite3
from pathlib import Path
import portal

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("destination",type=Path)
args=parser.parse_args()
if not portal.DB.is_file(): parser.error("Database does not exist")
destination=args.destination.expanduser().absolute()

def restrict_windows_acl(path):
    identity=subprocess.run(["whoami","/user","/fo","csv","/nh"],check=True,
                            capture_output=True,text=True)
    rows=list(csv.reader(identity.stdout.splitlines()))
    if not rows or len(rows[0])<2 or not rows[0][1].startswith("S-"):
        raise RuntimeError("Could not determine the current Windows account SID")
    account_sid=rows[0][1]
    subprocess.run(["icacls",str(path),"/inheritance:r","/grant:r",
                    f"*{account_sid}:(F)","*S-1-5-18:(F)","*S-1-5-32-544:(F)"],
                   check=True,capture_output=True,text=True)

try:
    # Create exclusively with owner-only permissions before SQLite opens it.
    fd=os.open(destination,os.O_CREAT|os.O_EXCL|os.O_RDWR,0o600)
except FileExistsError:
    parser.error("Destination already exists")
try:
    if hasattr(os,"fchmod"):
        os.fchmod(fd,0o600)
    os.close(fd)
    fd=None
    if os.name=="nt":
        restrict_windows_acl(destination)
    with sqlite3.connect(f"file:{portal.DB.resolve().as_posix()}?mode=ro",uri=True) as src:
        with sqlite3.connect(destination) as dst:
            src.backup(dst)
    if os.name=="posix":
        os.chmod(destination,0o600)
except BaseException:
    if fd is not None:
        os.close(fd)
    try:
        destination.unlink()
    except OSError:
        pass
    raise
print("Backup saved:",destination)
