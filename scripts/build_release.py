"""Create a corpus-only seed and a versioned release without private runtime data."""
from pathlib import Path
import hashlib
import json
import sqlite3
import zipfile
import argparse

from app.db import init_db

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Include cached retrieval models and Windows dependency wheels.")
    args = parser.parse_args()
    seed_dir = ROOT / "seed"
    seed_dir.mkdir(exist_ok=True)
    seed = seed_dir / "legal.db"
    # Build a fresh file rather than deleting confidential rows from a copied SQLite database.
    temporary = seed.with_suffix(".tmp")
    if temporary.exists():
        temporary.unlink()
    source = sqlite3.connect((ROOT / "data/legal.db").as_uri() + "?mode=ro", uri=True)
    target = sqlite3.connect(temporary)
    init_db(target)
    for table in ["documents", "sections", "chunks", "chunks_fts"]:
        columns = [r[1] for r in source.execute(f"PRAGMA table_info({table})")]
        names = ",".join(columns)
        rows = source.execute(f"SELECT {names} FROM {table}").fetchall()
        target.executemany(f"INSERT INTO {table}({names}) VALUES ({','.join('?' for _ in columns)})", rows)
    target.commit()
    assert target.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
    assert target.execute("SELECT COUNT(*) FROM answers").fetchone()[0] == 0
    assert target.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    target.close()
    temporary.replace(seed)
    files = []
    for folder in ["app", "templates", "tests", "eval", "scripts", "seed", "reports", "third_party", "docs"]:
        for path in (ROOT / folder).rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts and path.suffix not in {".pyc", ".log"}:
                files.append(path)
    for filename, in source.execute("SELECT source_file FROM documents"):
        path = ROOT / "corpus" / filename
        if not path.is_file():
            raise FileNotFoundError("Missing original corpus file: " + filename)
        files.append(path)
    source.close()
    files.append(ROOT / "corpus/sources.json")
    for name in ["README.md", "CHANGELOG.md", "PROGRESS.md", "CALIBRATION.md", "config.example.yaml", "requirements.txt", "pyproject.toml", "Modelfile", "install.ps1", "start.ps1", ".gitignore"]:
        files.append(ROOT / name)
    files.append(ROOT / "Modelfile.cpu")
    files.extend([ROOT / "AGENTS.md", ROOT / "agent.md"])
    if (ROOT / "requirements-lock.txt").exists():
        files.append(ROOT / "requirements-lock.txt")
    folder = ROOT / "output"
    folder.mkdir(exist_ok=True)
    if args.offline:
        for directory in ["models", "wheelhouse"]:
            if not (ROOT / directory).is_dir():
                raise FileNotFoundError(f"Missing offline bundle component: {directory}")
            files.extend(path for path in (ROOT / directory).rglob("*") if path.is_file())
    release = folder / ("statute-desk-1.0.0-windows-offline.zip" if args.offline else "statute-desk-1.0.0.zip")
    with zipfile.ZipFile(release, "w", zipfile.ZIP_DEFLATED, compresslevel=1 if args.offline else 6) as archive:
        for path in sorted(set(files)):
            archive.write(path, "statute-desk-1.0.0/" + path.relative_to(ROOT).as_posix())
    with release.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    release.with_suffix(".zip.sha256").write_text(digest + "  " + release.name + "\n", encoding="ascii")
    print(json.dumps(dict(file=str(release), bytes=release.stat().st_size, sha256=digest, private_users=0, private_answers=0), indent=2))


if __name__ == "__main__":
    main()
