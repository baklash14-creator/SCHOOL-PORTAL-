"""EmailJS service for the School Portal application."""
from __future__ import annotations

import os
from typing import Any

import requests


class WelcomeEmailService:
    """Sends welcome emails via EmailJS REST API or runs in sandbox mode."""

    EMAILJS_ENDPOINT = "https://api.emailjs.com/api/v1.0/email/send"

    def __init__(
        self,
        service_id: str | None = None,
        template_id: str | None = None,
        public_key: str | None = None,
        private_key: str | None = None,
    ) -> None:
        self.service_id = service_id or os.getenv("EMAILJS_SERVICE_ID", "service_mo1aayx")
        self.template_id = template_id or os.getenv("EMAILJS_TEMPLATE_ID", "template_9ocm48j")
        self.public_key = public_key or os.getenv("EMAILJS_PUBLIC_KEY", "dpj0y70ppeVlqkq8J")
        self.private_key = private_key or os.getenv("EMAILJS_PRIVATE_KEY", "tFf0BgGjosq62C4OBntWb")

    @property
    def is_configured(self) -> bool:
        return bool(self.service_id and self.template_id and self.public_key)

    @staticmethod
    def _parse_recipient(target: Any) -> tuple[str, str]:
        if isinstance(target, str):
            return target.strip(), target.strip()
        email = (
            getattr(target, "email", None)
            or getattr(target, "_email", None)
            or getattr(target, "student_email", None)
            or getattr(target, "teacher_email", None)
            or ""
        )
        name = (
            getattr(target, "full_name", None)
            or getattr(target, "display_name", None)
            or getattr(target, "name", None)
            or str(target)
        )
        return str(email).strip(), str(name).strip()

    def send_welcome_email(self, to_email: Any, user_name: Any = "", dept_name: str = "") -> bool:
        if not self.is_configured:
            print(f"[EmailJS Sandbox] Welcome email skipped for {to_email}")
            return False

        recipient_email, extracted_name = self._parse_recipient(to_email)
        final_name = extracted_name or str(user_name).strip()
        department = str(dept_name or (user_name if isinstance(to_email, object) and not isinstance(to_email, str) else "")).strip()

        if not recipient_email:
            raise ValueError(
                f"No email address found on recipient {to_email!r} (email={getattr(to_email, 'email', None)!r}). "
                "Enter an email address when creating the student or teacher."
            )

        payload: dict[str, Any] = {
            "service_id": self.service_id,
            "template_id": self.template_id,
            "user_id": self.public_key,
            "template_params": {
                "to_email": recipient_email,
                "email": recipient_email,
                "recipient": recipient_email,
                "user_name": final_name,
                "full_name": final_name,
                "to_name": final_name,
                "department": department,
            },
        }
        if self.private_key:
            payload["accessToken"] = self.private_key

        response = requests.post(self.EMAILJS_ENDPOINT, json=payload, timeout=10)
        if not response.ok:
            raise requests.HTTPError(
                f"EmailJS error {response.status_code}: {response.text}",
                response=response,
            )
        return True
