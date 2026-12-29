import logging
import os
import smtplib
import ssl
from email.message import EmailMessage

logger = logging.getLogger(__name__)


def mail_enabled() -> bool:
    return bool(os.getenv("SMTP_HOST") and os.getenv("SMTP_FROM") and os.getenv("PUBLIC_ORIGIN"))


def send_account_mail(email: str, purpose: str, token: str) -> bool:
    if not mail_enabled():
        return False
    origin = os.environ["PUBLIC_ORIGIN"].rstrip("/")
    path = "/verify-email" if purpose == "verify" else "/reset-password"
    msg = EmailMessage()
    msg["From"] = os.environ["SMTP_FROM"]
    msg["To"] = email
    msg["Subject"] = "PetMatch hesap doğrulama" if purpose == "verify" else "PetMatch şifre sıfırlama"
    msg.set_content(f"İşlemi tamamlamak için bağlantıyı açın.\n{origin}{path}#token={token}\n"
                    "Bu bağlantı 30 dakika geçerlidir.")
    try:
        with smtplib.SMTP(os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "587")), timeout=10) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            if os.getenv("SMTP_USER"):
                smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
            smtp.send_message(msg)
        return True
    except (OSError, smtplib.SMTPException, KeyError, ValueError):
        logger.warning("Account email delivery failed")
        return False
