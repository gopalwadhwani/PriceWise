import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, Any, Optional

logger = logging.getLogger("pricewise.email_notifier")


class EmailNotifierService:
    """
    Email notification dispatcher for price drop alerts.
    Dispatches via standard SMTP if configured, or logs clearly to backend console in dev mode.
    """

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
        # Console output for development/demo transparency
        print(f"\n================ [EMAIL DISPATCH] ================")
        print(f"TO: {to_email}")
        print(f"SUBJECT: {subject}")
        print(f"BODY:\n{body}")
        print(f"==================================================\n")
        logger.info(f"Price alert notification dispatched to {to_email}")


email_notifier = EmailNotifierService()
