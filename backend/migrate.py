"""Safe database migration runner with automatic SQLite backup."""
from datetime import datetime, timezone
from pathlib import Path
import shutil

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from app.config import settings


def backup_sqlite_db(db_url: str, backup_dir: Path) -> Path | None:
    if not db_url.startswith("sqlite:///"):
        return None
    raw_path = db_url.replace("sqlite:///", "", 1)
    db_path = Path(raw_path)
    if not db_path.is_absolute():
        db_path = Path(__file__).resolve().parent / db_path
    if not db_path.exists():
        return None
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest = backup_dir / f"{db_path.name}.{ts}.bak"
    shutil.copy2(db_path, dest)
    return dest


def run_safe_migration(db_url: str | None = None) -> dict[str, str | None]:
    target_url = db_url or settings.DATABASE_URL
    backend_dir = Path(__file__).resolve().parent
    backup_path = backup_sqlite_db(target_url, backend_dir / "backups")

    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", target_url)

    engine = create_engine(target_url)
    try:
        tables = set(inspect(engine).get_table_names())
    finally:
        engine.dispose()

    # Existing pre-Alembic database: stamp baseline before upgrading to head
    if "users" in tables and "alembic_version" not in tables:
        command.stamp(cfg, "0001_baseline")

    command.upgrade(cfg, "head")
    return {
        "database_url": target_url,
        "backup": str(backup_path) if backup_path else None,
        "status": "upgraded_to_head",
    }


if __name__ == "__main__":
    result = run_safe_migration()
    print(f"Migration complete: {result}")
