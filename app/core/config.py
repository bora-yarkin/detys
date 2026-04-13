# SPDX-FileCopyrightText: 2026 Bora Yarkın
# SPDX-License-Identifier: GPL-3.0-only

import os
import secrets

basedir = os.path.abspath(os.path.dirname(__file__))


def env_bool(key: str, default: bool = False) -> bool:
    raw = os.environ.get(key)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "t", "yes", "y", "on"}


def env_int(key: str, default: int) -> int:
    raw = os.environ.get(key)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _secret_key() -> str:
    secret = os.environ.get("SECRET_KEY")
    if secret:
        return secret
    raise RuntimeError("SECRET_KEY must be set (add it to .env).")


def _database_uri() -> str:
    uri = os.environ.get("DATABASE_URL")
    if not uri:
        raise RuntimeError("DATABASE_URL must be set (add it to .env).")
    return uri


def _max_upload_bytes(default: int = 16 * 1024 * 1024) -> int:
    return env_int("MAX_CONTENT_LENGTH", default)


def _export_folder(default_path: str) -> str:
    return os.environ.get("EXPORT_FOLDER") or default_path


class Config:
    ENV = os.environ.get("FLASK_ENV", "production")
    DEBUG = env_bool("FLASK_DEBUG", False)

    SECRET_KEY = _secret_key()
    SQLALCHEMY_DATABASE_URI = _database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = env_bool("SQLALCHEMY_TRACK_MODIFICATIONS", False)

    # Cookie hardening; override in .env as needed per environment.
    SESSION_COOKIE_HTTPONLY = env_bool("SESSION_COOKIE_HTTPONLY", True)
    REMEMBER_COOKIE_HTTPONLY = env_bool("REMEMBER_COOKIE_HTTPONLY", True)
    SESSION_COOKIE_SAMESITE = os.environ.get("SESSION_COOKIE_SAMESITE", "Lax")
    SESSION_COOKIE_SECURE = env_bool("SESSION_COOKIE_SECURE", False)
    REMEMBER_COOKIE_SECURE = env_bool("REMEMBER_COOKIE_SECURE", SESSION_COOKIE_SECURE)

    # Reject oversized uploads early (default 16 MB, override via env if needed).
    MAX_CONTENT_LENGTH = _max_upload_bytes()

    # Refresh vendored assets (fonts/icons/vendor JS) by default; set to false to skip network fetches.
    ALLOW_REMOTE_ASSET_DOWNLOADS = env_bool("ALLOW_REMOTE_ASSET_DOWNLOADS", True)
    REFRESH_FRONTEND_ASSETS_ON_STARTUP = env_bool("REFRESH_FRONTEND_ASSETS_ON_STARTUP", True)

    # Scheduler can be disabled entirely via env.
    ENABLE_SCHEDULER = env_bool("ENABLE_SCHEDULER", True)

    EXPORT_FOLDER = _export_folder(os.path.join(basedir, "..", "..", "instance", "exports"))


# Convenience for modules that import directly from this file.
EXPORT_FOLDER = Config.EXPORT_FOLDER
