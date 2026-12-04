"""NeuroLab organizations, RBAC, scrypt password hashing, sessions, and API keys (Phase 5K Tracks B & C)."""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import sqlite3
import threading
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Any


class LabRole(str, Enum):
    ORG_ADMIN = "org_admin"
    PI = "pi"
    RESEARCHER = "researcher"
    STUDENT = "student"
    COLLABORATOR = "collaborator"
    REVIEWER = "reviewer"
    GUEST = "guest"


ROLE_PERMISSIONS: dict[LabRole, frozenset[str]] = {
    LabRole.ORG_ADMIN: frozenset({
        "manage_org", "manage_members", "manage_keys", "read_dataset", "create_project",
        "edit_project", "run_simulation", "approve_protocol", "submit_review", "conduct_review", "export_report",
    }),
    LabRole.PI: frozenset({
        "manage_members", "manage_keys", "read_dataset", "create_project", "edit_project",
        "run_simulation", "approve_protocol", "submit_review", "conduct_review", "export_report",
    }),
    LabRole.RESEARCHER: frozenset({
        "manage_keys", "read_dataset", "create_project", "edit_project",
        "run_simulation", "submit_review", "export_report",
    }),
    LabRole.STUDENT: frozenset({"read_dataset", "create_project", "edit_project", "run_simulation", "export_report"}),
    LabRole.COLLABORATOR: frozenset({"read_dataset", "edit_project", "run_simulation", "export_report"}),
    LabRole.REVIEWER: frozenset({"read_dataset", "conduct_review", "export_report"}),
    LabRole.GUEST: frozenset({"read_dataset"}),
}


class OIDCProviderInterface(ABC):
    """Interface for future institutional OAuth2/OIDC and university SSO integration."""

    @abstractmethod
    def exchange_authorization_code(self, code: str, redirect_uri: str) -> dict[str, Any]:
        """Exchange an OIDC authorization code for verified user claims."""


class UnconfiguredOIDCProvider(OIDCProviderInterface):
    def exchange_authorization_code(self, code: str, redirect_uri: str) -> dict[str, Any]:
        raise NotImplementedError("Institutional OIDC/SSO requires external IdP client credentials.")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _hash_password(password: str, salt_hex: str | None = None) -> tuple[str, str]:
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters.")
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return digest.hex(), salt.hex()


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


class LabAuthManager:
    """SQLite-backed identity, organization isolation, RBAC, session, and API key manager."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    email TEXT NOT NULL DEFAULT '',
                    pw_hash TEXT NOT NULL,
                    pw_salt TEXT NOT NULL,
                    default_role TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                    expires_at_utc TEXT NOT NULL,
                    revoked INTEGER NOT NULL DEFAULT 0,
                    created_at_utc TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS api_keys (
                    key_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                    key_hash TEXT UNIQUE NOT NULL,
                    label TEXT NOT NULL,
                    revoked INTEGER NOT NULL DEFAULT 0,
                    created_at_utc TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS organizations (
                    org_id TEXT PRIMARY KEY,
                    name TEXT UNIQUE NOT NULL,
                    settings_json TEXT NOT NULL DEFAULT '{}',
                    created_at_utc TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS org_memberships (
                    org_id TEXT NOT NULL REFERENCES organizations(org_id) ON DELETE CASCADE,
                    user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
                    role TEXT NOT NULL,
                    PRIMARY KEY (org_id, user_id)
                );
                CREATE TABLE IF NOT EXISTS auth_audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_type TEXT NOT NULL,
                    user_id TEXT,
                    org_id TEXT,
                    detail TEXT NOT NULL,
                    timestamp_utc TEXT NOT NULL
                );
                """
            )

    def _audit(self, conn: sqlite3.Connection, event_type: str, user_id: str | None, org_id: str | None, detail: str) -> None:
        conn.execute(
            "INSERT INTO auth_audit_log (event_type, user_id, org_id, detail, timestamp_utc) VALUES (?, ?, ?, ?, ?)",
            (event_type, user_id, org_id, detail, _utc_now().isoformat()),
        )

    def register_user(
        self,
        username: str,
        password: str,
        *,
        role: LabRole = LabRole.RESEARCHER,
        email: str = "",
    ) -> dict[str, Any]:
        pw_hash, pw_salt = _hash_password(password)
        user_id = str(uuid.uuid4())
        now = _utc_now().isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO users (user_id, username, email, pw_hash, pw_salt, default_role, created_at_utc) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (user_id, username.strip(), email.strip(), pw_hash, pw_salt, role.value, now),
            )
            self._audit(conn, "user_registered", user_id, None, f"username={username}, role={role.value}")
            conn.commit()
        return {"user_id": user_id, "username": username.strip(), "role": role.value, "created_at_utc": now}

    def authenticate(self, username: str, password: str, *, ttl_s: int = 3600) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE username = ?", (username.strip(),)).fetchone()
            if row is None:
                self._audit(conn, "login_failed", None, None, f"unknown_user={username}")
                conn.commit()
                raise PermissionError("Invalid username or password.")
            candidate_hash, _ = _hash_password(password, salt_hex=row["pw_salt"])
            if not hmac.compare_digest(candidate_hash, row["pw_hash"]):
                self._audit(conn, "login_failed", row["user_id"], None, "bad_password")
                conn.commit()
                raise PermissionError("Invalid username or password.")

            raw_token = secrets.token_urlsafe(32)
            now = _utc_now()
            expires = (now + timedelta(seconds=ttl_s)).isoformat()
            conn.execute(
                "INSERT INTO sessions (token_hash, user_id, expires_at_utc, revoked, created_at_utc) VALUES (?, ?, ?, 0, ?)",
                (_hash_token(raw_token), row["user_id"], expires, now.isoformat()),
            )
            self._audit(conn, "login_success", row["user_id"], None, "session_issued")
            conn.commit()
            return {
                "token": raw_token,
                "user_id": row["user_id"],
                "username": row["username"],
                "role": row["default_role"],
                "expires_at_utc": expires,
            }

    def validate_session(self, raw_token: str) -> dict[str, Any]:
        t_hash = _hash_token(raw_token)
        with self._lock, self._connect() as conn:
            row = conn.execute(
                """
                SELECT s.user_id, s.expires_at_utc, s.revoked, u.username, u.default_role
                FROM sessions s JOIN users u ON s.user_id = u.user_id
                WHERE s.token_hash = ?
                """,
                (t_hash,),
            ).fetchone()
            if row is None or int(row["revoked"]) == 1:
                raise PermissionError("Invalid or revoked session token.")
            if datetime.fromisoformat(row["expires_at_utc"]) <= _utc_now():
                raise PermissionError("Session token has expired.")
            return {"user_id": row["user_id"], "username": row["username"], "role": row["default_role"]}

    def revoke_session(self, raw_token: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("UPDATE sessions SET revoked = 1 WHERE token_hash = ?", (_hash_token(raw_token),))
            conn.commit()

    def create_api_key(self, user_id: str, label: str = "default") -> dict[str, Any]:
        raw_key = "nos_" + secrets.token_urlsafe(24)
        key_id = str(uuid.uuid4())
        now = _utc_now().isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO api_keys (key_id, user_id, key_hash, label, revoked, created_at_utc) VALUES (?, ?, ?, ?, 0, ?)",
                (key_id, user_id, _hash_token(raw_key), label, now),
            )
            self._audit(conn, "api_key_created", user_id, None, f"key_id={key_id}")
            conn.commit()
        return {"key_id": key_id, "api_key": raw_key, "label": label}

    def rotate_api_key(self, key_id: str, user_id: str) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            conn.execute("UPDATE api_keys SET revoked = 1 WHERE key_id = ? AND user_id = ?", (key_id, user_id))
            self._audit(conn, "api_key_revoked", user_id, None, f"rotated key_id={key_id}")
            conn.commit()
        return self.create_api_key(user_id, label=f"rotated_{key_id[:8]}")

    def authenticate_api_key(self, raw_key: str) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                """
                SELECT k.user_id, k.revoked, u.username, u.default_role
                FROM api_keys k JOIN users u ON k.user_id = u.user_id
                WHERE k.key_hash = ?
                """,
                (_hash_token(raw_key),),
            ).fetchone()
            if row is None or int(row["revoked"]) == 1:
                raise PermissionError("Invalid or revoked API key.")
            return {"user_id": row["user_id"], "username": row["username"], "role": row["default_role"]}

    def create_organization(self, name: str, owner_user_id: str, *, settings: dict[str, Any] | None = None) -> dict[str, Any]:
        org_id = str(uuid.uuid4())
        now = _utc_now().isoformat()
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO organizations (org_id, name, settings_json, created_at_utc) VALUES (?, ?, ?, ?)",
                (org_id, name.strip(), json.dumps(settings or {}), now),
            )
            conn.execute(
                "INSERT INTO org_memberships (org_id, user_id, role) VALUES (?, ?, ?)",
                (org_id, owner_user_id, LabRole.ORG_ADMIN.value),
            )
            self._audit(conn, "org_created", owner_user_id, org_id, f"name={name}")
            conn.commit()
        return {"org_id": org_id, "name": name.strip(), "owner_user_id": owner_user_id}

    def add_org_member(self, org_id: str, user_id: str, role: LabRole, *, actor_user_id: str) -> dict[str, Any]:
        self.require_permission(actor_user_id, org_id, "manage_members")
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO org_memberships (org_id, user_id, role) VALUES (?, ?, ?)",
                (org_id, user_id, role.value),
            )
            self._audit(conn, "member_added", actor_user_id, org_id, f"target={user_id}, role={role.value}")
            conn.commit()
        return {"org_id": org_id, "user_id": user_id, "role": role.value}

    def require_permission(self, user_id: str, org_id: str, permission: str) -> LabRole:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT role FROM org_memberships WHERE org_id = ? AND user_id = ?",
                (org_id, user_id),
            ).fetchone()
            if row is None:
                self._audit(conn, "permission_denied", user_id, org_id, f"not_a_member:{permission}")
                conn.commit()
                raise PermissionError(f"User {user_id!r} is not a member of organization {org_id!r}.")
            role = LabRole(row["role"])
            if permission not in ROLE_PERMISSIONS[role]:
                self._audit(conn, "permission_denied", user_id, org_id, f"role={role.value}, missing={permission}")
                conn.commit()
                raise PermissionError(f"Role {role.value!r} lacks permission {permission!r}.")
            return role

    def list_audit_events(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM auth_audit_log ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            return [dict(r) for r in rows]
