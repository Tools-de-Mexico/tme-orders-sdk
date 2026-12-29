from __future__ import annotations

from typing import Any

from tme_orders_sdk.models import AuthTokenPayload
from tme_orders_sdk.resources.base import BaseResource


class AuthResource(BaseResource):
    """Sanctum user authentication, profile, password, and email verification endpoints.

    Note:
        Authenticated endpoints in this group require a Sanctum user Bearer
        token (via ``client.with_token(...)``). Scoped ``tme_`` API keys are
        rejected by ``/api/v1/auth/*`` with HTTP 401.
    """

    def login(
        self,
        email: str,
        password: str,
        *,
        device_name: str | None = None,
    ) -> AuthTokenPayload:
        """Authenticate with email and password to obtain a Sanctum personal access token.

        Endpoint: ``POST /api/v1/auth/login``.
        """
        payload: dict[str, Any] = {"email": email, "password": password}
        if device_name is not None:
            payload["device_name"] = device_name
        response = self._client.request_json("POST", "/auth/login", json_body=payload)
        return response.data  # type: ignore[return-value]

    def register(
        self,
        *,
        name: str,
        email: str,
        password: str,
        password_confirmation: str,
        device_name: str | None = None,
        **extra: Any,
    ) -> AuthTokenPayload:
        """Register a new customer account and issue a Sanctum personal access token.

        Endpoint: ``POST /api/v1/auth/register``.
        """
        payload: dict[str, Any] = {
            "name": name,
            "email": email,
            "password": password,
            "password_confirmation": password_confirmation,
            **extra,
        }
        if device_name is not None:
            payload["device_name"] = device_name
        response = self._client.request_json("POST", "/auth/register", json_body=payload)
        return response.data  # type: ignore[return-value]

    def me(self) -> dict[str, Any]:
        """Return the currently authenticated user's profile.

        Endpoint: ``GET /api/v1/auth/me``.
        """
        response = self._client.request_json("GET", "/auth/me")
        return dict(response.data)

    def logout(self) -> dict[str, Any]:
        """Revoke the current Sanctum personal access token.

        Endpoint: ``POST /api/v1/auth/logout``.
        """
        response = self._client.request_json("POST", "/auth/logout")
        return dict(response.data)

    def logout_all(self) -> dict[str, Any]:
        """Revoke all Sanctum personal access tokens for the authenticated user.

        Endpoint: ``POST /api/v1/auth/logout-all``.
        """
        response = self._client.request_json("POST", "/auth/logout-all")
        return dict(response.data)

    def update_profile(self, **fields: Any) -> dict[str, Any]:
        """Update the authenticated user's profile information.

        Endpoint: ``PUT /api/v1/auth/profile``.
        """
        response = self._client.request_json("PUT", "/auth/profile", json_body=fields)
        return dict(response.data)

    def update_password(
        self,
        *,
        current_password: str,
        password: str,
        password_confirmation: str,
    ) -> dict[str, Any]:
        """Update the authenticated user's password.

        Endpoint: ``PUT /api/v1/auth/password``.
        """
        response = self._client.request_json(
            "PUT",
            "/auth/password",
            json_body={
                "current_password": current_password,
                "password": password,
                "password_confirmation": password_confirmation,
            },
        )
        return dict(response.data)

    def confirm_password(self, password: str) -> dict[str, Any]:
        """Confirm the current user's password for sensitive actions.

        Endpoint: ``POST /api/v1/auth/confirm-password``.
        """
        response = self._client.request_json(
            "POST",
            "/auth/confirm-password",
            json_body={"password": password},
        )
        return dict(response.data)

    def forgot_password(self, email: str) -> dict[str, Any]:
        """Request a password reset link for ``email``.

        Endpoint: ``POST /api/v1/auth/forgot-password``.
        """
        response = self._client.request_json(
            "POST",
            "/auth/forgot-password",
            json_body={"email": email},
        )
        return dict(response.data)

    def reset_password(
        self,
        *,
        token: str,
        email: str,
        password: str,
        password_confirmation: str,
    ) -> dict[str, Any]:
        """Reset a user's password using a valid reset ``token``.

        Endpoint: ``POST /api/v1/auth/reset-password``.
        """
        response = self._client.request_json(
            "POST",
            "/auth/reset-password",
            json_body={
                "token": token,
                "email": email,
                "password": password,
                "password_confirmation": password_confirmation,
            },
        )
        return dict(response.data)

    def send_verification_notification(self) -> dict[str, Any]:
        """Resend the email verification link to the authenticated user.

        Endpoint: ``POST /api/v1/auth/email/verification-notification``.
        """
        response = self._client.request_json("POST", "/auth/email/verification-notification")
        return dict(response.data)

    def verify_email(
        self,
        user_id: int | str,
        hash_value: str,
        expires: int | str,
        signature: str,
    ) -> dict[str, Any]:
        """Verify the authenticated user's email using Laravel signed URL parameters.

        Endpoint: ``GET /api/v1/auth/email/verify/{id}/{hash}?expires=...&signature=...``.

        Args:
            user_id: Authenticated user's ID from the verification URL path.
            hash_value: SHA-1 email hash from the verification URL path.
            expires: Signed URL expiration Unix timestamp query parameter.
            signature: HMAC signature query parameter from the verification URL.
        """
        response = self._client.request_json(
            "GET",
            f"/auth/email/verify/{user_id}/{hash_value}",
            params={"expires": expires, "signature": signature},
        )
        return dict(response.data)
