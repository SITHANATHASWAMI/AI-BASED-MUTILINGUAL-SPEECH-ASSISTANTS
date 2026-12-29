"""Module 9: Authentication & Google OAuth 2.0 Sign-In (artifacts saved in output/)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import httpx

from modules.module1_voice_ai.backend.config.settings import settings, write_module_output
from modules.module2_database_auth.backend.repository import repo

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"

_SIGNED_TOKEN_PREFIX = "vt1."


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(encoded: str) -> bytes:
    pad = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + pad)


def _sign_payload(payload: Dict[str, Any]) -> str:
    body = _b64url_encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    sig = hmac.new(settings.auth_secret_key.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest()
    return f"{_SIGNED_TOKEN_PREFIX}{body}.{_b64url_encode(sig)}"


def _verify_payload(token: str) -> Optional[Dict[str, Any]]:
    if not token or not token.startswith(_SIGNED_TOKEN_PREFIX):
        return None
    try:
        rest = token[len(_SIGNED_TOKEN_PREFIX) :]
        body, sig_b64 = rest.split(".", 1)
        expected = hmac.new(
            settings.auth_secret_key.encode("utf-8"), body.encode("ascii"), hashlib.sha256
        ).digest()
        if not hmac.compare_digest(_b64url_encode(expected), sig_b64):
            return None
        data = json.loads(_b64url_decode(body).decode("utf-8"))
        if not isinstance(data, dict) or data.get("exp", 0) < time.time():
            return None
        return data
    except Exception:
        return None


def hash_password(password: str, salt: Optional[str] = None) -> str:
    salt_hex = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), 120_000)
    return f"{salt_hex}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    if "$" not in (stored_hash or ""):
        return False
    salt_hex, expected_hex = stored_hash.split("$", 1)
    actual_hex = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), 120_000
    ).hex()
    return hmac.compare_digest(actual_hex, expected_hex)


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def _log_auth_event(event_type: str, email: str, provider: str, details: Dict[str, Any]) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
    path = write_module_output(
        "module2_database_auth",
        f"events/{event_type}_{stamp}.json",
        {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": event_type,
            "email": email,
            "provider": provider,
            "details": details,
        },
    )
    return str(path)


class AuthService:
    """Handles local email/password signup & login, demo access, and Google OAuth 2.0."""

    def signup(
        self,
        full_name: str,
        email: str,
        password: str,
        preferred_language: str = "en-IN",
        phone_number: Optional[str] = None,
    ) -> Dict[str, Any]:
        clean_email = email.strip().lower()
        if len(password) < 6:
            raise ValueError("Password must be at least 6 characters long.")
        if repo.get_user_by_email(clean_email):
            raise ValueError("An account with this email already exists. Please log in.")

        pw_hash = hash_password(password)
        user = repo.create_user(
            {
                "full_name": full_name.strip(),
                "email": clean_email,
                "password_hash": pw_hash,
                "auth_provider": "local",
                "google_sub": None,
                "avatar_url": None,
                "preferred_language": preferred_language,
                "phone_number": (phone_number or "").strip() or None,
                "role": "user",
            }
        )
        token = self._issue_session(user)
        _log_auth_event("signup", clean_email, "local", {"user_id": user["user_id"]})
        return {"token": token, "user": self._public_user(user)}

    def login(self, email: str, password: str, display_name: Optional[str] = None) -> Dict[str, Any]:
        clean_email = email.strip().lower()
        user = repo.get_user_by_email(clean_email)
        if not user or not user.get("password_hash"):
            raise ValueError("Invalid email or password.")
        if not verify_password(password, user["password_hash"]):
            _log_auth_event("login_failed", clean_email, "local", {"reason": "bad_password"})
            raise ValueError("Invalid email or password.")
        if display_name and display_name.strip():
            user["full_name"] = display_name.strip()
        token = self._issue_session(user)
        _log_auth_event("login", clean_email, "local", {"user_id": user["user_id"]})
        return {"token": token, "user": self._public_user(user)}

    def login_demo_guest(self, full_name: Optional[str] = None, preferred_language: Optional[str] = None) -> Dict[str, Any]:
        clean_name = (full_name or "").strip() or "VoxTel Demo Guest"
        clean_lang = (preferred_language or "").strip() or "en-IN"
        guest_email = f"{clean_name.lower().replace(' ', '.')[:24]}@voxtel.demo"
        user = repo.get_user_by_email(guest_email)
        if not user:
            user = repo.create_user(
                {
                    "full_name": clean_name,
                    "email": guest_email,
                    "password_hash": None,
                    "auth_provider": "demo",
                    "google_sub": None,
                    "avatar_url": None,
                    "preferred_language": clean_lang,
                    "phone_number": None,
                    "role": "user",
                }
            )
        token = self._issue_session(user)
        _log_auth_event("login_demo", guest_email, "demo", {"user_id": user["user_id"], "name": clean_name})
        return {"token": token, "user": self._public_user(user)}

    def get_google_auth_url(self) -> Dict[str, Any]:
        if not settings.google_oauth_configured:
            return {
                "configured": False,
                "url": None,
                "message": "Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env to enable Google Sign-In.",
            }
        # Stateless HMAC-signed CSRF state works across multiple Vercel serverless instances
        state = _sign_payload(
            {
                "kind": "oauth_state",
                "nonce": secrets.token_urlsafe(12),
                "exp": int(time.time()) + 600,
            }
        )
        params = {
            "client_id": settings.google_client_id,
            "redirect_uri": settings.google_redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "access_type": "online",
            "prompt": "select_account",
        }
        return {
            "configured": True,
            "url": f"{GOOGLE_AUTH_URL}?{urlencode(params)}",
            "redirect_uri": settings.google_redirect_uri,
        }

    async def handle_google_callback(self, code: str, state: str) -> Dict[str, Any]:
        verified_state = _verify_payload(state)
        if not verified_state or verified_state.get("kind") != "oauth_state":
            raise ValueError("Invalid or expired OAuth state. Please try signing in again.")

        async with httpx.AsyncClient(timeout=15.0) as client:
            token_resp = await client.post(
                GOOGLE_TOKEN_URL,
                data={
                    "code": code,
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "redirect_uri": settings.google_redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            if token_resp.status_code != 200:
                raise ValueError(f"Google token exchange failed: {token_resp.text[:240]}")
            access_token = token_resp.json().get("access_token")
            if not access_token:
                raise ValueError("Google OAuth did not return an access token.")

            info_resp = await client.get(
                GOOGLE_USERINFO_URL,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if info_resp.status_code != 200:
                raise ValueError("Failed to fetch Google user profile.")
            profile = info_resp.json()

        email = (profile.get("email") or "").strip().lower()
        if not email:
            raise ValueError("Google account did not share an email address.")

        user = repo.get_user_by_email(email)
        if not user:
            user = repo.create_user(
                {
                    "full_name": profile.get("name") or email.split("@")[0],
                    "email": email,
                    "password_hash": None,
                    "auth_provider": "google",
                    "google_sub": profile.get("sub"),
                    "avatar_url": profile.get("picture"),
                    "preferred_language": "en-IN",
                    "phone_number": None,
                    "role": "user",
                }
            )
        token = self._issue_session(user)
        _log_auth_event("google_login", email, "google", {"user_id": user["user_id"]})
        return {"token": token, "user": self._public_user(user)}

    def get_user_from_token(self, token: Optional[str]) -> Optional[Dict[str, Any]]:
        if not token:
            return None
        # Stateless HMAC-signed token (works reliably across serverless containers without MySQL)
        signed = _verify_payload(token)
        if signed and signed.get("kind") == "session" and isinstance(signed.get("user"), dict):
            return self._public_user(signed["user"])
        sess = repo.get_auth_session(token)
        if not sess:
            return None
        user = repo.get_user_by_id(sess["user_id"])
        return self._public_user(user) if user else None

    def logout(self, token: Optional[str]) -> None:
        if token and not token.startswith(_SIGNED_TOKEN_PREFIX):
            repo.delete_auth_session(token)

    def _issue_session(self, user: Dict[str, Any]) -> str:
        if repo.active_storage_mode() == "mysql_live":
            token = generate_session_token()
            expires = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat()
            repo.create_auth_session(token=token, user_id=user["user_id"], expires_at=expires)
            return token
        return _sign_payload(
            {
                "kind": "session",
                "user": self._public_user(user),
                "exp": int(time.time()) + 7 * 86400,
            }
        )

    @staticmethod
    def _public_user(user: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "user_id": user["user_id"],
            "full_name": user["full_name"],
            "email": user["email"],
            "auth_provider": user.get("auth_provider", "local"),
            "avatar_url": user.get("avatar_url"),
            "preferred_language": user.get("preferred_language", "en-IN"),
            "phone_number": user.get("phone_number"),
            "role": user.get("role", "user"),
        }


auth_service = AuthService()
