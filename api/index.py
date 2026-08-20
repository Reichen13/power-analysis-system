"""Vercel WSGI entry point for the read-only synthetic pilot demo."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_ROOT = ROOT / "backend"
sys.path.insert(0, str(BACKEND_ROOT))

from app import create_app  # noqa: E402
from app.public_demo import prepare_demo_database, seed_demo_accounts  # noqa: E402
from config import Config  # noqa: E402


secret_key = os.environ.get("SECRET_KEY", "")
if len(secret_key) < 32:
    raise RuntimeError("Vercel public demo requires a SECRET_KEY of at least 32 characters")

runtime_root = Path(tempfile.gettempdir()) / "power-analysis-public-demo"
runtime_root.mkdir(parents=True, exist_ok=True)
database_path = prepare_demo_database(
    BACKEND_ROOT / "public_demo_seed.sql",
    runtime_root=runtime_root,
)
upload_root = runtime_root / "uploads"
export_root = runtime_root / "exports"
upload_root.mkdir(parents=True, exist_ok=True)
export_root.mkdir(parents=True, exist_ok=True)


class VercelDemoConfig(Config):
    APP_ENV = "public-demo"
    APP_HOST = "vercel.app"
    AUTH_REQUIRED = True
    PUBLIC_DEMO_MODE = True
    ALLOW_DESTRUCTIVE_OPERATIONS = False
    AUTO_CREATE_SCHEMA = False
    RETURN_ERROR_DETAILS = False
    SECRET_KEY = secret_key
    SESSION_COOKIE_SECURE = (
        os.environ.get("PUBLIC_DEMO_INSECURE_LOCAL", "false").lower() != "true"
    )
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_NAME = "power_analysis_public_demo"
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{database_path.as_posix()}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = str(upload_root)
    EXPORT_DIR = str(export_root)
    CORS_ORIGINS = []


app = create_app(VercelDemoConfig)
seed_demo_accounts(app)
