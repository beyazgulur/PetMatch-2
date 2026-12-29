"""Prepare the mounted data directory, then run the server without root."""
import os
from pathlib import Path


def main():
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        import pwd

        data = Path(os.getenv("DATABASE_PATH", "/app/data/petmatch.sqlite3")).resolve().parent
        if str(data) not in ("/app/data", "/var/data"):
            raise RuntimeError("Container DATABASE_PATH must be under /app/data or /var/data.")
        data.mkdir(parents=True, exist_ok=True)
        app = pwd.getpwnam("app")
        os.chown(data, app.pw_uid, app.pw_gid)
        os.setgroups([])
        os.setgid(app.pw_gid)
        os.setuid(app.pw_uid)
    os.execvp("uvicorn", ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", os.getenv("PORT", "8000")])


if __name__ == "__main__":
    main()
