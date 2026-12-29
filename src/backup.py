"""Create a consistent local SQLite and media backup."""
import os
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from src.db import DB_PATH


def create_backup(destination: Path) -> Path:
    source = DB_PATH.resolve()
    destination = destination.resolve()
    if not source.is_file() or destination.is_relative_to(source.parent / "uploads"):
        raise ValueError("Veritabanı bulunmalı ve yedek dizini yüklemeler dışında olmalı.")
    destination.mkdir(parents=True, exist_ok=True, mode=0o700)
    name = f"petmatch-{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{uuid4().hex}.zip"
    final = destination / name
    with tempfile.TemporaryDirectory(dir=destination) as temporary:
        temp = Path(temporary)
        snapshot = temp / "petmatch.sqlite3"
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as original:
            with closing(sqlite3.connect(snapshot)) as copy:
                original.backup(copy)
        archive = temp / "backup.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as out:
            out.write(snapshot, "petmatch.sqlite3")
            media = source.parent / "uploads"
            if media.exists():
                for path in media.rglob("*"):
                    if path.is_file() and not path.is_symlink():
                        out.write(path, "uploads/" + path.relative_to(media).as_posix())
        archive.chmod(0o600)
        os.replace(archive, final)
    return final


if __name__ == "__main__":
    print(create_backup(Path(os.environ["BACKUP_DIR"])))
