import logging
import os
import re
from typing import Dict, Any, Optional
from pathlib import Path
from ..config import settings

logger = logging.getLogger("pricewise.image_search")


class ImageSearchService:
    def __init__(self):
        self.cloudinary_configured = bool(
            settings.CLOUDINARY_CLOUD_NAME
            and settings.CLOUDINARY_API_KEY
            and settings.CLOUDINARY_API_SECRET
        )
        self._init_cloudinary()

    def _init_cloudinary(self):
        if self.cloudinary_configured:
            try:
                import cloudinary
                import cloudinary.uploader

                cloudinary.config(
                    cloud_name=settings.CLOUDINARY_CLOUD_NAME,
                    api_key=settings.CLOUDINARY_API_KEY,
                    api_secret=settings.CLOUDINARY_API_SECRET,
                    secure=True,
                )
                logger.info("Cloudinary image storage configured successfully.")
            except ImportError:
                logger.warning("cloudinary python package not installed.")
            except Exception as e:
                logger.error(f"Cloudinary initialization error: {e}")

    def get_status(self) -> Dict[str, Any]:
        return {
            "name": "Cloudinary Image Service",
            "configured": self.cloudinary_configured,
            "status": "active" if self.cloudinary_configured else "disabled_no_credentials",
            "message": (
                "Cloudinary is configured and ready for image upload"
                if self.cloudinary_configured
                else "Cloudinary credentials not set in .env. Local image extraction fallback active."
            ),
        }

    async def process_image(self, file_bytes: bytes, filename: str) -> Dict[str, Any]:
        """
        Processes uploaded image:
        1. Optionally uploads to Cloudinary if credentials configured.
        2. Derives search keywords from image metadata and filename.
        """
        uploaded_url: Optional[str] = None

        if self.cloudinary_configured:
            try:
                import cloudinary.uploader
                upload_res = cloudinary.uploader.upload(
                    file_bytes,
                    folder="pricewise_products",
                    resource_type="image",
                )
                uploaded_url = upload_res.get("secure_url")
            except Exception as e:
                logger.error(f"Cloudinary upload failed: {e}")

        # Extract keywords from filename (e.g. "iphone_16_pro_max.jpg" -> "iphone 16 pro max")
        clean_name = Path(filename).stem
        clean_text = re.sub(r"[_\-\.]+", " ", clean_name)
        # Filter out random camera/screenshot prefixes like IMG 2026, Screenshot, Photo
        clean_text = re.sub(r"\b(img|screenshot|photo|dsc|pic|image|\d{4,})\b", "", clean_text, flags=re.IGNORECASE).strip()

        inferred_query = clean_text if len(clean_text) >= 3 else "smartphone"

        return {
            "filename": filename,
            "image_url": uploaded_url,
            "detected_keywords": inferred_query,
            "storage_provider": "Cloudinary" if uploaded_url else "local_memory",
        }


image_search_service = ImageSearchService()
