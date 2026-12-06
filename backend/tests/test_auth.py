import asyncio
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import UUID, uuid4

import jwt
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from httpx import ASGITransport, AsyncClient
from jwt.exceptions import PyJWKClientConnectionError

import auth


ISSUER = "https://geo-auditor-test.supabase.co/auth/v1"
USER_ID = uuid4()


class SupabaseJWTTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.private_key = ec.generate_private_key(ec.SECP256R1())
        cls.public_key = cls.private_key.public_key()
        cls.other_private_key = ec.generate_private_key(ec.SECP256R1())
        cls.rsa_private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def setUp(self):
        self.settings_patch = patch.multiple(
            auth.settings,
            SUPABASE_URL="https://geo-auditor-test.supabase.co",
            SUPABASE_JWT_ALGORITHM="ES256",
            SUPABASE_JWT_AUDIENCE="authenticated",
        )
        self.settings_patch.start()
        self.addCleanup(self.settings_patch.stop)

    def _claims(self, **overrides):
        claims = {
            "iss": ISSUER,
            "aud": "authenticated",
            "sub": str(USER_ID),
            "role": "authenticated",
            "exp": int(time.time()) + 300,
        }
        claims.update(overrides)
        return claims

    def _verify(self, claims=None, signing_key=None, algorithm="ES256", verification_key=None):
        token = jwt.encode(
            claims or self._claims(),
            signing_key or self.private_key,
            algorithm=algorithm,
            headers={"kid": "test-key"},
        )
        client = Mock()
        client.get_signing_key_from_jwt.return_value = SimpleNamespace(
            key=verification_key or self.public_key
        )
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
        with patch.object(auth, "get_jwks_client", return_value=client):
            return auth.get_current_user(credentials)

    def test_valid_token_returns_verified_user_id(self):
        user = self._verify()

        self.assertEqual(user.id, USER_ID)
        self.assertEqual(user.claims["role"], "authenticated")

    def test_valid_rs256_token_returns_verified_user_id(self):
        auth.settings.SUPABASE_JWT_ALGORITHM = "RS256"

        user = self._verify(
            signing_key=self.rsa_private_key,
            algorithm="RS256",
            verification_key=self.rsa_private_key.public_key(),
        )

        self.assertEqual(user.id, USER_ID)

    def test_rejects_invalid_claims(self):
        invalid_claims = (
            {"iss": "https://another-project.supabase.co/auth/v1"},
            {"aud": "other-project"},
            {"sub": "not-a-user-uuid"},
            {"role": "service_role"},
        )
        for overrides in invalid_claims:
            with self.subTest(overrides=overrides), self.assertRaises(HTTPException) as raised:
                self._verify(self._claims(**overrides))
            self.assertEqual(raised.exception.status_code, 401)

    def test_rejects_expired_token(self):
        expired_claims = self._claims(exp=int(time.time()) - 2)

        with self.assertRaises(HTTPException) as raised:
            self._verify(expired_claims)

        self.assertEqual(raised.exception.status_code, 401)

    def test_rejects_token_signed_by_another_key(self):
        with self.assertRaises(HTTPException) as raised:
            self._verify(signing_key=self.other_private_key)

        self.assertEqual(raised.exception.status_code, 401)

    def test_rejects_token_using_an_unconfigured_algorithm(self):
        token = jwt.encode(
            self._claims(),
            "test-secret-for-algorithm-pinning-123456789",
            algorithm="HS256",
            headers={"kid": "test-key"},
        )
        client = Mock()
        client.get_signing_key_from_jwt.return_value = SimpleNamespace(key=self.public_key)
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
        with patch.object(auth, "get_jwks_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                auth.get_current_user(credentials)

        self.assertEqual(raised.exception.status_code, 401)

    def test_rejects_missing_credentials(self):
        with self.assertRaises(HTTPException) as raised:
            auth.get_current_user(None)

        self.assertEqual(raised.exception.status_code, 401)
        self.assertEqual(raised.exception.headers["WWW-Authenticate"], "Bearer")

    def test_rejects_malformed_token(self):
        client = Mock()
        client.get_signing_key_from_jwt.side_effect = jwt.DecodeError("malformed")
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials="not-a-jwt")
        with patch.object(auth, "get_jwks_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                auth.get_current_user(credentials)

        self.assertEqual(raised.exception.status_code, 401)

    def test_missing_supabase_url_returns_service_unavailable(self):
        auth.settings.SUPABASE_URL = ""
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials="token")

        with self.assertRaises(HTTPException) as raised:
            auth.get_current_user(credentials)

        self.assertEqual(raised.exception.status_code, 503)

    def test_rejects_non_asymmetric_algorithm_configuration(self):
        auth.settings.SUPABASE_JWT_ALGORITHM = "HS256"
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials="token")

        with self.assertRaises(HTTPException) as raised:
            auth.get_current_user(credentials)

        self.assertEqual(raised.exception.status_code, 503)

    def test_jwks_connection_failure_returns_service_unavailable(self):
        client = Mock()
        client.get_signing_key_from_jwt.side_effect = PyJWKClientConnectionError("offline")
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials="token")
        with patch.object(auth, "get_jwks_client", return_value=client):
            with self.assertRaises(HTTPException) as raised:
                auth.get_current_user(credentials)

        self.assertEqual(raised.exception.status_code, 503)


class ProtectedAuditRouteTests(unittest.TestCase):
    def test_health_remains_public_and_audit_routes_require_authentication(self):
        asyncio.run(self._assert_routes())

    async def _assert_routes(self):
        from main import app

        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client:
            self.assertEqual((await client.get("/health")).status_code, 200)
            self.assertEqual(
                (
                    await client.post(
                        "/api/audit",
                        json={"url": "https://example.com"},
                    )
                ).status_code,
                401,
            )
            self.assertEqual(
                (
                    await client.post(
                        "/api/audit/ai-visibility",
                        json={"url": "https://example.com", "business_name": "Example"},
                    )
                ).status_code,
                401,
            )
            self.assertEqual((await client.get("/api/audits")).status_code, 401)
            self.assertEqual(
                (
                    await client.get(
                        f"/api/audits/{uuid4()}",
                    )
                ).status_code,
                401,
            )
            audit_id = uuid4()
            self.assertEqual(
                (
                    await client.post(
                        f"/api/audits/{audit_id}/retry-save",
                        json={
                            "report": {
                                "url": "https://example.com",
                                "audited_at": "2026-12-05T00:00:00Z",
                                "geo_score": 82,
                                "grade": "Strong",
                                "executive_summary": "Summary",
                                "aha_line": "Insight",
                                "score_breakdown": [],
                                "check_results": [],
                                "audit_id": str(audit_id),
                                "save_status": "save_failed",
                            },
                            "retry_receipt": "invalid",
                        },
                    )
                ).status_code,
                401,
            )


if __name__ == "__main__":
    unittest.main()
