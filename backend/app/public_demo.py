"""Bootstrap the read-only, fully synthetic public Vercel demo."""

from __future__ import annotations

import hashlib
import os
import secrets
import sqlite3
import tempfile
from pathlib import Path

from app import db
from app.models import Community, User, UserCommunityAccess


DEMO_VERSION = "2026-08-20-v1"
DEMO_ACCOUNTS = {
    "energy_admin": {
        "username": "demo_energy",
        "password": "Energy-Demo-2026!",
        "display_name": "演示能耗管理员",
        "role": "energy_admin",
    },
    "project_manager": {
        "username": "demo_pm",
        "password": "Project-Demo-2026!",
        "display_name": "演示项目经理",
        "role": "project_manager",
    },
    "viewer": {
        "username": "demo_viewer",
        "password": "Viewer-Demo-2026!",
        "display_name": "演示只读用户",
        "role": "viewer",
    },
}
EXPECTED_COUNTS = {
    "communities": 1,
    "meters": 8,
    "power_records": 96,
    "logical_lines": 7,
    "supply_groups": 1,
    "recovery_customers": 3,
    "customer_meters": 4,
    "customer_meter_readings": 48,
    "customer_receivables": 36,
    "receivable_payments": 39,
    "anomaly_events": 5,
}


def _validate_database(database_path: Path) -> None:
    connection = sqlite3.connect(database_path)
    try:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise RuntimeError(f"Public demo SQLite integrity check failed: {integrity}")
        for table, expected in EXPECTED_COUNTS.items():
            actual = int(connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])
            if actual != expected:
                raise RuntimeError(f"Public demo fixture {table}: {actual} != {expected}")
    finally:
        connection.close()


def prepare_demo_database(seed_path: Path, runtime_root: Path | None = None) -> Path:
    """Materialize the immutable SQL fixture into an ephemeral SQLite file."""
    seed_path = seed_path.resolve()
    if not seed_path.is_file():
        raise FileNotFoundError(f"Public demo seed is missing: {seed_path}")
    seed_bytes = seed_path.read_bytes()
    versioned_digest = hashlib.sha256(
        seed_bytes + DEMO_VERSION.encode("utf-8")
    ).hexdigest()[:16]
    root = (runtime_root or Path(tempfile.gettempdir()) / "power-analysis-public-demo").resolve()
    root.mkdir(parents=True, exist_ok=True)
    target = root / f"public-demo-{versioned_digest}.sqlite3"
    if target.exists():
        _validate_database(target)
        return target

    temporary = root / (
        f".{target.name}.{os.getpid()}.{secrets.token_hex(4)}.tmp"
    )
    connection = sqlite3.connect(temporary)
    try:
        connection.executescript(seed_bytes.decode("utf-8"))
        connection.commit()
    finally:
        connection.close()
    _validate_database(temporary)
    os.replace(temporary, target)
    return target


def seed_demo_accounts(app) -> None:
    """Create only the three intentionally public, non-admin demo identities."""
    with app.app_context():
        community = Community.query.one()
        expected_usernames = {item["username"] for item in DEMO_ACCOUNTS.values()}
        existing = User.query.all()
        if existing:
            actual_usernames = {item.username for item in existing}
            if actual_usernames != expected_usernames or any(item.role == "admin" for item in existing):
                raise RuntimeError("Public demo account set is not the expected non-admin set")
            return

        users = {}
        for account in DEMO_ACCOUNTS.values():
            user = User(
                username=account["username"],
                display_name=account["display_name"],
                role=account["role"],
                is_active=True,
            )
            user.set_password(account["password"])
            db.session.add(user)
            users[account["role"]] = user
        db.session.flush()
        db.session.add(UserCommunityAccess(
            user_id=users["project_manager"].id,
            community_id=community.id,
        ))
        db.session.commit()
