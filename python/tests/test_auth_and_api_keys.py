from __future__ import annotations

import json
import unittest

from tests.fakes import RecordingTransport, envelope, paginated_envelope
from tme_orders_sdk import TmeClient


class AuthAndApiKeysTests(unittest.TestCase):
    def test_all_auth_endpoints(self) -> None:
        transport = RecordingTransport(
            [
                envelope({"token_type": "Bearer", "token": "tok-1", "user": {"id": 7, "email": "a@b.com"}}),
                envelope({"token_type": "Bearer", "token": "tok-2", "user": {"id": 8, "email": "new@b.com"}}),
                envelope({"user": {"id": 7, "email": "a@b.com"}}),
                envelope({"message": "Sesión cerrada correctamente."}),
                envelope({"message": "Todas las sesiones fueron cerradas correctamente.", "revoked_tokens": 2}),
                envelope({"message": "Perfil actualizado correctamente.", "user": {"id": 7, "name": "Ana"}}),
                envelope({"message": "Contraseña actualizada correctamente."}),
                envelope({"confirmed": True, "confirmed_at": "2026-12-29T00:00:00Z"}),
                envelope({"message": "Password reset link sent."}),
                envelope({"message": "Password has been reset."}),
                envelope({"verified": False, "message": "Verification link sent."}),
                envelope({"verified": True, "message": "Email verified."}),
            ]
        )

        client = TmeClient(base_url="https://api.example.test", token="tok-1", transport=transport)

        login_res = client.auth.login("a@b.com", "secret", device_name="cli")
        self.assertEqual(login_res["token"], "tok-1")
        self.assertEqual(transport.requests[0].url, "https://api.example.test/api/v1/auth/login")
        self.assertEqual(
            json.loads(transport.requests[0].body.decode("utf-8")),  # type: ignore[union-attr]
            {"email": "a@b.com", "password": "secret", "device_name": "cli"},
        )

        reg_res = client.auth.register(
            name="New User",
            email="new@b.com",
            password="Password123!",
            password_confirmation="Password123!",
            device_name="cli",
        )
        self.assertEqual(reg_res["token"], "tok-2")
        self.assertEqual(transport.requests[1].url, "https://api.example.test/api/v1/auth/register")

        me_res = client.auth.me()
        self.assertEqual(me_res["user"]["id"], 7)
        self.assertEqual(transport.requests[2].url, "https://api.example.test/api/v1/auth/me")

        client.auth.logout()
        self.assertEqual(transport.requests[3].method, "POST")
        self.assertEqual(transport.requests[3].url, "https://api.example.test/api/v1/auth/logout")

        logout_all_res = client.auth.logout_all()
        self.assertEqual(logout_all_res["revoked_tokens"], 2)
        self.assertEqual(transport.requests[4].url, "https://api.example.test/api/v1/auth/logout-all")

        prof_res = client.auth.update_profile(name="Ana", email="a@b.com")
        self.assertEqual(prof_res["user"]["name"], "Ana")
        self.assertEqual(transport.requests[5].method, "PUT")
        self.assertEqual(transport.requests[5].url, "https://api.example.test/api/v1/auth/profile")

        client.auth.update_password(
            current_password="old",
            password="new-password",
            password_confirmation="new-password",
        )
        self.assertEqual(transport.requests[6].method, "PUT")
        self.assertEqual(transport.requests[6].url, "https://api.example.test/api/v1/auth/password")

        conf_res = client.auth.confirm_password("new-password")
        self.assertTrue(conf_res["confirmed"])
        self.assertEqual(transport.requests[7].url, "https://api.example.test/api/v1/auth/confirm-password")

        client.auth.forgot_password("a@b.com")
        self.assertEqual(transport.requests[8].url, "https://api.example.test/api/v1/auth/forgot-password")

        client.auth.reset_password(
            token="reset-tok",
            email="a@b.com",
            password="Password123!",
            password_confirmation="Password123!",
        )
        self.assertEqual(transport.requests[9].url, "https://api.example.test/api/v1/auth/reset-password")

        client.auth.send_verification_notification()
        self.assertEqual(
            transport.requests[10].url,
            "https://api.example.test/api/v1/auth/email/verification-notification",
        )

        verified = client.auth.verify_email(
            user_id=7,
            hash_value="sha1hash",
            expires=1799999999,
            signature="hmacsig",
        )
        self.assertTrue(verified["verified"])
        self.assertEqual(
            transport.requests[11].url,
            "https://api.example.test/api/v1/auth/email/verify/7/sha1hash?expires=1799999999&signature=hmacsig",
        )

    def test_api_keys_lifecycle(self) -> None:
        transport = RecordingTransport(
            [
                paginated_envelope([{"id": 1, "name": "ERP Key", "key_prefix": "tme_12345678"}], total=1, last_page=1),
                envelope({"id": 1, "name": "ERP Key", "scopes": ["products:read"]}),
                envelope(
                    {
                        "id": 2,
                        "name": "Warehouse Sync",
                        "key_prefix": "tme_abcdef12",
                        "scopes": ["sync:execute", "inventory-stocks:write"],
                        "rate_limit_per_minute": 120,
                        "plain_text_key": "tme_abcdef1234567890",
                    },
                    status_code=201,
                ),
                envelope({"id": 2, "name": "Warehouse Sync Updated", "rate_limit_per_minute": 240}),
                envelope({"id": 2, "is_active": False, "revoked_at": "2026-12-29T00:05:00Z"}),
                envelope(None, status_code=204),
            ]
        )

        client = TmeClient(base_url="https://api.example.test", token="admin-tok", transport=transport)

        page = client.api_keys.list(filters={"is_active": True}, per_page=10)
        self.assertEqual(len(page), 1)
        self.assertIn("filter%5Bis_active%5D=true", transport.requests[0].url)

        fetched = client.api_keys.get(1)
        self.assertEqual(fetched["id"], 1)

        created = client.api_keys.create(
            name="Warehouse Sync",
            scopes=["sync:execute", "inventory-stocks:write"],
            description="Syncs stock levels",
            rate_limit_per_minute=120,
            organization_id=5,
            idempotency_key="key-create-1",
        )
        self.assertEqual(created["plain_text_key"], "tme_abcdef1234567890")
        self.assertEqual(transport.requests[2].url, "https://api.example.test/api/v1/api-keys")

        updated = client.api_keys.update(2, {"name": "Warehouse Sync Updated", "rate_limit_per_minute": 240})
        self.assertEqual(updated["rate_limit_per_minute"], 240)
        self.assertEqual(transport.requests[3].method, "PUT")

        revoked = client.api_keys.revoke(2)
        self.assertFalse(revoked["is_active"])
        self.assertEqual(transport.requests[4].method, "POST")
        self.assertEqual(transport.requests[4].url, "https://api.example.test/api/v1/api-keys/2/revoke")

        client.api_keys.delete(2)
        self.assertEqual(transport.requests[5].method, "DELETE")
        self.assertEqual(transport.requests[5].url, "https://api.example.test/api/v1/api-keys/2")


if __name__ == "__main__":
    unittest.main()
