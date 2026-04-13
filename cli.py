# SPDX-FileCopyrightText: 2026 Bora Yarkın
# SPDX-License-Identifier: GPL-3.0-only

"""
Developer operations helper.

Usage:
  python cli.py init-instance
  python cli.py seed
  python cli.py refresh-assets
"""
import argparse
import getpass
import os
import subprocess
import sys
from pathlib import Path

from app import create_app
from app.core.assets import ensure_frontend_assets


def _write_env(instance_path: Path, db_url: str, secret: str, admin_email: str):
    env_path = instance_path / ".env"
    lines = []
    if db_url:
        lines.append(f"DATABASE_URL={db_url}")
    if secret:
        lines.append(f"SECRET_KEY={secret}")
    if admin_email:
        lines.append(f"ADMIN_EMAIL={admin_email}")
    if not lines:
        return
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote credentials to {env_path}")


def init_instance():
    base = Path(__file__).resolve().parent
    instance_path = base / "instance"
    uploads = instance_path / "uploads"
    event_resources = instance_path / "event_resources"
    exports = instance_path / "exports"
    instance_path.mkdir(exist_ok=True)
    uploads.mkdir(parents=True, exist_ok=True)
    event_resources.mkdir(parents=True, exist_ok=True)
    exports.mkdir(parents=True, exist_ok=True)
    print(f"Ensured instance folders under {instance_path}")

    print("Provide credentials to write to instance/.env (leave blank to skip):")
    db_url = input("DATABASE_URL: ").strip()
    secret = getpass.getpass("SECRET_KEY: ").strip()
    admin_email = input("Admin contact email (for reminders): ").strip()
    _write_env(instance_path, db_url, secret, admin_email)


def seed():
    base = Path(__file__).resolve().parent
    instance_path = base / "instance"
    if not instance_path.exists():
        init_instance()
    print("Seed helper will call the populate script. Make sure your database is reachable.")
    db_url = input("DATABASE_URL (leave blank to use env): ").strip()
    admin_user = input("Admin username to ensure (default: admin): ").strip() or "admin"
    admin_password = getpass.getpass("Admin password (default: admin): ").strip() or "admin"
    os.environ.setdefault("SECRET_KEY", os.environ.get("SECRET_KEY") or "dev")
    os.environ.setdefault("DATABASE_URL", db_url) if db_url else None
    os.environ.setdefault("ADMIN_USERNAME", admin_user)
    os.environ.setdefault("ADMIN_PASSWORD", admin_password)

    script = "populate_database_postgres.py" if "postgres" in (db_url or "").lower() else "populate_database_sqlite.py"
    script_path = base / script
    if not script_path.exists():
        print(f"Seed script {script} not found.")
        sys.exit(1)
    print(f"Running {script} ...")
    try:
        subprocess.check_call([sys.executable, str(script_path)])
    except subprocess.CalledProcessError as exc:
        print(f"Seed failed: {exc}")
        sys.exit(exc.returncode)
    print("Seed complete.")


def refresh_assets():
    base = Path(__file__).resolve().parent
    os.environ.setdefault("DATABASE_URL", f"sqlite:///{base / 'instance' / 'assets.db'}")
    os.environ.setdefault("SECRET_KEY", os.environ.get("SECRET_KEY") or "dev")
    app = create_app()
    with app.app_context():
        ensure_frontend_assets(app, force=True)
    print("Assets refreshed locally.")


def main():
    parser = argparse.ArgumentParser(description="DETYS developer helper CLI")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("init-instance", help="Create instance folders and prompt for credentials")
    sub.add_parser("seed", help="Seed sample data with credential prompts")
    sub.add_parser("refresh-assets", help="Re-fetch vendor assets locally")
    args = parser.parse_args()

    if args.command == "init-instance":
        init_instance()
    elif args.command == "seed":
        seed()
    elif args.command == "refresh-assets":
        refresh_assets()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
