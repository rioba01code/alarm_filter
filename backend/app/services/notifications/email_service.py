
import os
import smtplib
import ssl
from email.message import EmailMessage


class EmailService:
    """Send email notifications using an SMTP server."""

    @staticmethod
    def is_configured() -> bool:
        required = (
            "SMTP_HOST",
            "SMTP_PORT",
            "SMTP_USERNAME",
            "SMTP_PASSWORD",
            "SMTP_FROM_EMAIL",
        )
        return all(os.getenv(key) for key in required)

    @staticmethod
    def send_email(
        recipient: str,
        subject: str,
        body: str,
    ) -> dict:
        if not EmailService.is_configured():
            return {
                "success": False,
                "status": "not_configured",
                "message": "SMTP settings are missing.",
            }

        if (
            not isinstance(recipient, str)
            or not recipient.strip()
            or "@" not in recipient
            or any(char.isspace() for char in recipient)
        ):
            return {
                "success": False,
                "status": "invalid_recipient",
                "message": "A valid recipient email is required.",
            }

        try:
            port = int(os.environ["SMTP_PORT"])
            if not 1 <= port <= 65535:
                raise ValueError("SMTP port is outside the valid range.")

            message = EmailMessage()
            message["Subject"] = subject
            message["From"] = os.environ["SMTP_FROM_EMAIL"]
            message["To"] = recipient.strip()
            message.set_content(body)

            host = os.environ["SMTP_HOST"]
            username = os.environ["SMTP_USERNAME"]
            password = os.environ["SMTP_PASSWORD"]
            context = ssl.create_default_context()

            if port == 465:
                with smtplib.SMTP_SSL(
                    host, port, context=context, timeout=20
                ) as server:
                    server.login(username, password)
                    server.send_message(message)
            else:
                with smtplib.SMTP(host, port, timeout=20) as server:
                    server.ehlo()
                    server.starttls(context=context)
                    server.ehlo()
                    server.login(username, password)
                    server.send_message(message)

            return {
                "success": True,
                "status": "sent",
                "message": "Email accepted by the SMTP server.",
            }

        except (smtplib.SMTPException, OSError, ValueError) as exc:
            print(f"Email delivery failed: {type(exc).__name__}")
            return {
                "success": False,
                "status": "failed",
                "message": "Email delivery failed. Check server logs.",
            }
