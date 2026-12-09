import logging
import smtplib
import threading
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from ..config import settings

logger = logging.getLogger("pricewise.email_notifier")


class EmailNotifierService:
    """
    Email notification dispatcher for price drop alerts.
    Dispatches via standard SMTP if configured, or logs clearly to backend console in dev mode.
    """

    def is_smtp_configured(self) -> bool:
        return bool(settings.SMTP_HOST and settings.SMTP_USER and settings.SMTP_PASSWORD)

    def send_confirmation(self, email: str, product_title: str, current_price: float):
        subject = f"Price Alert Activated: {product_title}"
        body = (
            f"Hello!\n\n"
            f"You have successfully subscribed to price drop alerts for:\n"
            f"📦 {product_title}\n"
            f"💰 Current Lowest Price: ₹{current_price:,.2f}\n\n"
            f"We will monitor Indian online marketplaces and send you an instant email "
            f"the moment this product drops in price!\n\n"
            f"— The PriceWise Team"
        )
        self._dispatch(email, subject, body)

    def send_price_drop_alert(
        self,
        email: str,
        product_title: str,
        old_price: float,
        new_price: float,
        store_name: str,
        product_url: str
    ):
        savings = old_price - new_price
        subject = f"🔥 Price Drop Alert: {product_title} is now ₹{new_price:,.2f}!"
        body = (
            f"Great news!\n\n"
            f"The price for {product_title} just dropped!\n\n"
            f"• Previous Price: ₹{old_price:,.2f}\n"
            f"• New Price: ₹{new_price:,.2f}\n"
            f"• You Save: ₹{savings:,.2f}!\n"
            f"• Store: {store_name}\n\n"
            f"👉 Buy now or view deal: {product_url}\n\n"
            f"— PriceWise Smart Shopper"
        )
        self._dispatch(email, subject, body)

    def _dispatch(self, to_email: str, subject: str, body: str):
        if self.is_smtp_configured():
            from_addr = settings.SMTP_FROM_EMAIL or settings.SMTP_USER
            msg = MIMEMultipart()
            msg["From"] = from_addr
            msg["To"] = to_email
            msg["Subject"] = subject
            msg.attach(MIMEText(body, "plain", "utf-8"))

            def _send_smtp():
                try:
                    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=8.0) as server:
                        if settings.SMTP_USE_TLS:
                            server.starttls()
                        server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                        server.send_message(msg)
                    logger.info(f"SMTP price alert email sent to {to_email}")
                except Exception as exc:
                    logger.warning(f"SMTP dispatch failed for {to_email}: {exc}")

            threading.Thread(target=_send_smtp, daemon=True).start()
            return

        # Console output fallback when SMTP credentials are not configured
        print(f"\n================ [EMAIL DISPATCH] ================")
        print(f"TO: {to_email}")
        print(f"SUBJECT: {subject}")
        print(f"BODY:\n{body}")
        print(f"==================================================\n")
        logger.info(f"Price alert notification dispatched to {to_email}")


email_notifier = EmailNotifierService()
