"""Backup and restore for the Smart Home Energy Monitoring System.

What gets backed up (timestamped directory under backups/):
  - energy.db          SQLite telemetry DB (online backup API - safe
                       while the backend is running)
  - mosquitto.passwd   MQTT credentials file (if present)
  - manifest.json      timestamp, file sizes, sha256 checksums

Usage:
  py scripts/backup_energy.py                 # create backup
  py scripts/backup_energy.py --list          # list existing backups
  py scripts/backup_energy.py --restore <dir> # restore energy.db from dir

Restore NEVER overwrites an existing DB unless --force is given.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "energy.db"
PASSWD_PATH = ROOT / "infrastructure" / "mosquitto" / "config" / "mosquitto.passwd"
BACKUP_ROOT = ROOT / "backups"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def create_backup() -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest = BACKUP_ROOT / stamp
    dest.mkdir(parents=True, exist_ok=False)

    manifest = {"created_at": stamp, "files": {}}

    if DB_PATH.exists():
        out = dest / "energy.db"
        src = sqlite3.connect(str(DB_PATH))
        dst = sqlite3.connect(str(out))
        with dst:
            src.backup(dst)  # online, consistent backup
        dst.close()
        src.close()
        manifest["files"]["energy.db"] = {
            "bytes": out.stat().st_size, "sha256": sha256(out)}
    else:
        print(f"WARN: {DB_PATH} not found - backup contains no DB",
              file=sys.stderr)

    if PASSWD_PATH.exists():
        shutil.copy2(PASSWD_PATH, dest / "mosquitto.passwd")
        manifest["files"]["mosquitto.passwd"] = {
            "bytes": (dest / "mosquitto.passwd").stat().st_size,
            "sha256": sha256(dest / "mosquitto.passwd")}

    (dest / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"Backup written: {dest}")
    for name, meta in manifest["files"].items():
        print(f"  {name}: {meta['bytes']} bytes  sha256:{meta['sha256'][:16]}…")
    return dest


def list_backups() -> None:
    if not BACKUP_ROOT.exists():
        print("No backups directory yet.")
        return
    dirs = sorted(p for p in BACKUP_ROOT.iterdir() if p.is_dir())
    if not dirs:
        print("No backups found.")
        return
    for d in dirs:
        ok = ""
        mf = d / "manifest.json"
        if mf.exists():
            m = json.loads(mf.read_text())
            ok = f"  ({len(m['files'])} files, {m['created_at']})"
        print(f"  {d.name}{ok}")


def restore(backup_dir: Path, force: bool = False) -> None:
    src_db = backup_dir / "energy.db"
    if not src_db.exists():
        sys.exit(f"ERROR: {src_db} not found")
    if DB_PATH.exists() and not force:
        sys.exit(
            f"ERROR: {DB_PATH} already exists. Re-run with --force to "
            "overwrite (the current DB will be lost).")
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src_db, DB_PATH)
    print(f"Restored {src_db} -> {DB_PATH}")
    print("Verify with: sqlite3 data/energy.db 'select count(*) from readings;'")


def verify(backup_dir: Path) -> bool:
    mf = backup_dir / "manifest.json"
    if not mf.exists():
        print("No manifest - cannot verify")
        return False
    m = json.loads(mf.read_text())
    ok = True
    for name, meta in m["files"].items():
        p = backup_dir / name
        if not p.exists():
            print(f"  MISSING {name}")
            ok = False
        elif sha256(p) != meta["sha256"]:
            print(f"  CORRUPT  {name}")
            ok = False
        else:
            print(f"  OK      {name}")
    print("verify:", "PASS" if ok else "FAIL")
    return ok


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--restore", type=Path, metavar="DIR")
    ap.add_argument("--verify", type=Path, metavar="DIR")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    if args.list:
        list_backups()
    elif args.restore:
        restore(args.restore, force=args.force)
    elif args.verify:
        sys.exit(0 if verify(args.verify) else 1)
    else:
        create_backup()


if __name__ == "__main__":
    main()
