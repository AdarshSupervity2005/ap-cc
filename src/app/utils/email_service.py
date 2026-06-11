# src/app/utils/email_service.py
from fastapi_mail import FastMail, MessageSchema, ConnectionConfig
from pydantic import EmailStr
from typing import List
from app.config import settings

conf = ConnectionConfig(
    MAIL_USERNAME=settings.mail_username,
    MAIL_PASSWORD=settings.mail_password,
    MAIL_FROM=settings.mail_from,
    MAIL_PORT=settings.mail_port,
    MAIL_SERVER=settings.mail_server,
    MAIL_STARTTLS=settings.mail_starttls,
    MAIL_SSL_TLS=settings.mail_ssl_tls,
    USE_CREDENTIALS=True,
    VALIDATE_CERTS=True,
    # In a real app, you might use a template directory
    # TEMPLATE_FOLDER=Path(__file__).parent / 'templates',
)


async def send_email_notification(subject: str, recipients: List[EmailStr], body: str):
    """
    Sends an email notification.
    """
    message = MessageSchema(
        subject=subject, recipients=recipients, body=body, subtype="html"  # or "plain"
    )

    fm = FastMail(conf)
    try:
        # In a real app, we would await this. For now, we'll just print.
        # await fm.send_message(message)
        print("--- EMAIL SIMULATION ---")
        print(f"To: {recipients}")
        print(f"Subject: {subject}")
        print(f"Body: {body}")
        print("------------------------")
        return {"message": "Email sent successfully (simulated)"}
    except Exception as e:
        print(f"Error sending email (simulated): {e}")
        return {"error": str(e)}
