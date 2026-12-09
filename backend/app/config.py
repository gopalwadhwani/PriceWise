import os
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv

# Find .env in backend/ or root
backend_dir = Path(__file__).resolve().parent.parent
root_dir = backend_dir.parent

load_dotenv(backend_dir / ".env")
load_dotenv(root_dir / ".env")


class Settings:
    DEBUG: bool = os.getenv("DEBUG", "true").lower() in ("true", "1", "yes")

    # RapidAPI Live E-Commerce
    RAPIDAPI_KEY: str = os.getenv("RAPIDAPI_KEY", "").strip()
    RAPIDAPI_AMAZON_ENABLED: bool = os.getenv("RAPIDAPI_AMAZON_ENABLED", "true").lower() in ("true", "1", "yes")

    # Flipkart
    FLIPKART_AFFILIATE_ID: str = os.getenv("FLIPKART_AFFILIATE_ID", "").strip()
    FLIPKART_AFFILIATE_TOKEN: str = os.getenv("FLIPKART_AFFILIATE_TOKEN", "").strip()
    FLIPKART_API_ENABLED: bool = os.getenv("FLIPKART_API_ENABLED", "false").lower() in ("true", "1", "yes")

    # Amazon Creators / PA-API 5.0
    AMAZON_ACCESS_KEY: str = os.getenv("AMAZON_ACCESS_KEY", "").strip()
    AMAZON_SECRET_KEY: str = os.getenv("AMAZON_SECRET_KEY", "").strip()
    AMAZON_PARTNER_TAG: str = os.getenv("AMAZON_PARTNER_TAG", "").strip()
    AMAZON_REGION: str = os.getenv("AMAZON_REGION", "us-east-1").strip()  # Amazon India PA-API region
    AMAZON_HOST: str = os.getenv("AMAZON_HOST", "webservices.amazon.in").strip()
    AMAZON_API_ENABLED: bool = os.getenv("AMAZON_API_ENABLED", "false").lower() in ("true", "1", "yes")

    # Firebase / Firestore
    FIREBASE_CREDENTIALS_PATH: Optional[str] = os.getenv("FIREBASE_CREDENTIALS_PATH")
    FIREBASE_PROJECT_ID: Optional[str] = os.getenv("FIREBASE_PROJECT_ID")

    # Cloudinary & Optional Vision API
    CLOUDINARY_CLOUD_NAME: Optional[str] = os.getenv("CLOUDINARY_CLOUD_NAME")
    CLOUDINARY_API_KEY: Optional[str] = os.getenv("CLOUDINARY_API_KEY")
    CLOUDINARY_API_SECRET: Optional[str] = os.getenv("CLOUDINARY_API_SECRET")
    GEMINI_API_KEY: Optional[str] = os.getenv("GEMINI_API_KEY")

    # Optional SMTP Email Alerts
    SMTP_HOST: str = os.getenv("SMTP_HOST", "").strip()
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER: str = os.getenv("SMTP_USER", "").strip()
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "").strip()
    SMTP_FROM_EMAIL: str = os.getenv("SMTP_FROM_EMAIL", "").strip()
    SMTP_USE_TLS: bool = os.getenv("SMTP_USE_TLS", "true").lower() in ("true", "1", "yes")

    # Cache & Stale Settings
    STALE_AFTER_HOURS: int = int(os.getenv("STALE_AFTER_HOURS", "48"))


settings = Settings()
