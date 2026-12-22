"""Create a consistent SQLite backup without stopping the portal."""
import argparse
import sqlite3
from pathlib import Path
import portal

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("destination",type=Path)
args=parser.parse_args()
if not portal.DB.is_file(): parser.error("Database does not exist")
if args.destination.exists(): parser.error("Destination already exists")
with sqlite3.connect(f"file:{portal.DB.resolve().as_posix()}?mode=ro",uri=True) as src:
    with sqlite3.connect(args.destination) as dst:
        src.backup(dst)
print("Backup saved:",args.destination)
