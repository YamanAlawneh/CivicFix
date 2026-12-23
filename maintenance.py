from app import DATA, connect, now, DAY, closing
import sqlite3, shutil, sys
from datetime import datetime, timezone
from pathlib import Path


def daily():
    root = DATA / "backups"
    root.mkdir(exist_ok=True)
    dest = root / datetime.now(timezone.utc).date().isoformat()
    if (dest / "complete").exists():
        return
    cutoff = now() - 730 * DAY
    with closing(connect()) as db, db:
        db.execute("begin immediate")
        db.execute("delete from users where role='Resident' and last_seen<?", (cutoff,))
        db.execute("delete from notices where created<?", (cutoff,))
        db.execute("update audit set actor=null where created<?", (cutoff,))
        db.execute(
            "delete from followers where report in (select id from reports where created<?)",
            (cutoff,),
        )
        db.execute(
            """update reports set owner=null,lat=round(lat,3),lon=round(lon,3),description='',original=null,photo=null,note=null,reason=null,
  status=case when status='Resolved' then 'Closed' else status end where created<?""",
            (cutoff,),
        )
        keep = {
            r[0]
            for r in db.execute(
                "select photo from reports where photo is not null union select original from reports where original is not null"
            )
        }
        for p in DATA.glob("*.jpg"):
            if p.name not in keep:
                p.unlink()
    dest.mkdir(exist_ok=True)
    with closing(connect()) as db, closing(sqlite3.connect(dest / "city.db")) as target:
        db.backup(target)
        for (name,) in target.execute(
            "select photo from reports where photo is not null union select original from reports where original is not null"
        ):
            shutil.copy2(DATA / name, dest / name)
    (dest / "complete").touch()
    for p in root.glob("????-??-??"):
        if (
            p.is_dir()
            and p != dest
            and p.stat().st_mtime < datetime.now(timezone.utc).timestamp() - 7 * DAY
        ):
            shutil.rmtree(p)


def restore(source, target):
    if not (source / "complete").exists():
        raise ValueError("Incomplete snapshot")
    target.mkdir(parents=True, exist_ok=False)
    for f in [source / "city.db", *source.glob("*.jpg")]:
        shutil.copy2(f, target / f.name)
    with closing(sqlite3.connect(target / "city.db")) as db:
        if db.execute("pragma integrity_check").fetchone()[0] != "ok":
            raise ValueError("Invalid database")
        for (name,) in db.execute(
            "select photo from reports where photo is not null union select original from reports where original is not null"
        ):
            if not (target / name).is_file():
                raise ValueError("Missing photo")


if __name__ == "__main__":
    restore(Path(sys.argv[1]), Path(sys.argv[2]))
