# Identity and Access Control Report (Phase 5K Track C)

**Epistemic Status:** `EXPLORATORY`  
**Module:** [`auth.py`](file:///e:/NeuroOS/src/neuroos/lab/auth.py)

## Implemented Security Primitives (Standard Library Only)

- **Password Hashing:** `hashlib.scrypt(n=16384, r=8, p=1, dklen=32)` with per-user 16-byte `secrets.token_bytes(16)` salt and constant-time `hmac.compare_digest`.
- **Sessions & API Keys:** Expiring session tokens (`secrets.token_urlsafe(32)`) and `nos_`-prefixed user-scoped API keys stored strictly as SHA-256 hashes; supports logout/revocation and `rotate_api_key`.
- **Institutional SSO:** `OIDCProviderInterface` / `UnconfiguredOIDCProvider` defined for future OAuth2/OIDC integration (`NotImplementedError` without IdP credentials).
- **Verified:** Passed in [`tests/test_phase5k_lab.py`](file:///e:/NeuroOS/tests/test_phase5k_lab.py).
