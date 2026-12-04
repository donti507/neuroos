"""Database schema migrations, SQLite backup/restore, PostgreSQL config, and Local Test OIDC IdP (Section 6)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from neuroos.lab.auth import OIDCProviderInterface


@dataclass(frozen=True)
class PostgresPoolConfig:
    """Optional PostgreSQL deployment configuration (requires psycopg & live PostgreSQL server)."""

    dsn: str = "postgresql://neuroos:CHANGE_ME@localhost:5432/neuroos"
    min_pool_size: int = 2
    max_pool_size: int = 10

    def connect_pool(self) -> Any:
        try:
            import psycopg  # noqa: F401
        except ImportError as exc:
            raise ImportError(
                "PostgreSQL backend requires 'psycopg' package (pip install psycopg[binary]); "
                "using SQLite WAL workstation backend."
            ) from exc
        raise NotImplementedError("Live PostgreSQL connection requires an authorized external PostgreSQL instance.")


class DatabaseMigrator:
    """Idempotent versioned SQLite schema migrations and online backup/restore."""

    MIGRATIONS: list[tuple[int, str, str]] = [
        (1, "init_migration_table", "CREATE TABLE IF NOT EXISTS schema_meta (key TEXT PRIMARY KEY, value TEXT);"),
        (2, "add_org_quotas", "CREATE TABLE IF NOT EXISTS org_quotas (org_id TEXT PRIMARY KEY, max_jobs INTEGER NOT NULL DEFAULT 100);"),
        (3, "add_artifact_retention", "CREATE TABLE IF NOT EXISTS retention_policies (policy_id TEXT PRIMARY KEY, days INTEGER NOT NULL DEFAULT 365);"),
    ]

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def apply_migrations(self) -> dict[str, Any]:
        applied: list[int] = []
        with sqlite3.connect(str(self.db_path), timeout=30.0) as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_utc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
            )
            existing = {r[0] for r in conn.execute("SELECT version FROM schema_migrations").fetchall()}
            for ver, name, sql in self.MIGRATIONS:
                if ver not in existing:
                    conn.executescript(sql)
                    conn.execute("INSERT INTO schema_migrations (version, name) VALUES (?, ?)", (ver, name))
                    applied.append(ver)
            conn.commit()
            current_ver = conn.execute("SELECT COALESCE(MAX(version), 0) FROM schema_migrations").fetchone()[0]
        return {"db_path": str(self.db_path), "current_version": int(current_ver), "newly_applied": applied}

    def backup_to(self, backup_path: str | Path) -> dict[str, Any]:
        dest = Path(backup_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(str(self.db_path)) as src, sqlite3.connect(str(dest)) as dst:
            src.backup(dst)
        sha = hashlib.sha256(dest.read_bytes()).hexdigest()
        return {"backup_path": str(dest), "size_bytes": dest.stat().st_size, "sha256": sha}

    def restore_from(self, backup_path: str | Path) -> dict[str, Any]:
        src_p = Path(backup_path)
        if not src_p.exists():
            raise FileNotFoundError(f"Backup file not found: {src_p}")
        with sqlite3.connect(str(src_p)) as src, sqlite3.connect(str(self.db_path)) as dst:
            src.backup(dst)
        return {"restored_db": str(self.db_path), "from_backup": str(src_p)}


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(txt: str) -> bytes:
    pad = "=" * ((4 - len(txt) % 4) % 4)
    return base64.urlsafe_b64decode(txt + pad)


class LocalTestOIDCProvider(OIDCProviderInterface):
    """Local HMAC-SHA256 OIDC test IdP (NOT an institutional university SSO)."""

    def __init__(self, *, issuer: str = "https://local-test-idp.neuroos", client_id: str = "neuroos-local", secret: str | None = None) -> None:
        self.issuer = issuer
        self.client_id = client_id
        self._secret = (secret or secrets.token_hex(16)).encode("utf-8")
        self._codes: dict[str, dict[str, Any]] = {}

    def issue_test_authorization_code(self, *, sub: str, email: str, role: str = "researcher") -> str:
        code = secrets.token_urlsafe(16)
        self._codes[code] = {"sub": sub, "email": email, "role": role}
        return code

    def exchange_authorization_code(self, code: str, redirect_uri: str) -> dict[str, Any]:
        if code not in self._codes:
            raise PermissionError("Invalid or expired OIDC authorization code.")
        claims = self._codes.pop(code)
        now = int(time.time())
        header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
        payload_dict = {
            "iss": self.issuer,
            "aud": self.client_id,
            "sub": claims["sub"],
            "email": claims["email"],
            "role": claims["role"],
            "iat": now,
            "exp": now + 3600,
            "redirect_uri": redirect_uri,
        }
        payload = _b64url(json.dumps(payload_dict).encode("utf-8"))
        signing_input = f"{header}.{payload}".encode("ascii")
        sig = _b64url(hmac.new(self._secret, signing_input, hashlib.sha256).digest())
        return {
            "provider_kind": "local_test_idp_not_institutional_sso",
            "id_token": f"{header}.{payload}.{sig}",
            "claims": payload_dict,
        }

    def verify_id_token(self, id_token: str) -> dict[str, Any]:
        parts = id_token.split(".")
        if len(parts) != 3:
            raise PermissionError("Malformed JWT token.")
        header_b64, payload_b64, sig_b64 = parts
        expected_sig = _b64url(hmac.new(self._secret, f"{header_b64}.{payload_b64}".encode("ascii"), hashlib.sha256).digest())
        if not hmac.compare_digest(expected_sig, sig_b64):
            raise PermissionError("Invalid ID token signature.")
        claims = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if claims.get("iss") != self.issuer or claims.get("aud") != self.client_id:
            raise PermissionError("Issuer or audience mismatch.")
        if int(claims.get("exp", 0)) <= int(time.time()):
            raise PermissionError("ID token expired.")
        return claims
