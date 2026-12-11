"""Initialize a preloaded installation and create/reset an administrator account."""
import argparse
import getpass
import os
import re
import shutil

from app.config import PROJECT_ROOT, load_config
from app.db import get_connection, init_db
from app.security import hash_password


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--username", default="associate")
    parser.add_argument("--skip-user", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", args.username):
        parser.error("Username must contain 1 to 80 letters, digits, dots, underscores or hyphens.")
    config_path = PROJECT_ROOT / "config.yaml"
    if not config_path.exists():
        shutil.copyfile(PROJECT_ROOT / "config.example.yaml", config_path)
    cfg = load_config()
    db_path = cfg.resolve_path(cfg.database.path)
    db_path.parent.mkdir(exist_ok=True, parents=True)
    seed = PROJECT_ROOT / "seed/legal.db"
    if not db_path.exists() and seed.exists():
        shutil.copyfile(seed, db_path)
    conn = get_connection(db_path)
    init_db(conn)
    conn.execute("UPDATE evaluation_runs SET status='interrupted' WHERE status='running'")
    if not args.skip_user:
        password = os.environ.get("STATUTE_SETUP_PASSWORD")
        if password is None:
            password = getpass.getpass("New password (12 to 256 characters): ")
            if password != getpass.getpass("Confirm password: "):
                parser.error("Passwords did not match.")
        try:
            encoded = hash_password(password)
        except ValueError as exc:
            parser.error(str(exc))
        conn.execute("INSERT INTO users(username,password_hash) VALUES (?,?) ON CONFLICT(username) DO UPDATE SET password_hash=excluded.password_hash", (args.username, encoded))
        print(f"Account ready: {args.username}")
    conn.commit()
    count = conn.execute("SELECT COUNT(*) FROM sections").fetchone()[0]
    conn.close()
    print(f"Database ready: {count} provisions. Existing research preserved.")
    print("Start: python -m uvicorn app.main:app --host 127.0.0.1 --port 8000")


if __name__ == "__main__":
    main()
