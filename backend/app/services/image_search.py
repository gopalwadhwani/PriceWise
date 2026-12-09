import base64
import logging
import re
from typing import Dict, Any, Optional
from pathlib import Path
import httpx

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

    async def _detect_via_gemini(self, file_bytes: bytes, filename: str) -> Optional[str]:
        if not settings.GEMINI_API_KEY:
            return None
        ext = Path(filename).suffix.lower()
        mime = "image/png" if ext == ".png" else "image/webp" if ext == ".webp" else "image/jpeg"
        b64 = base64.b64encode(file_bytes).decode("ascii")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={settings.GEMINI_API_KEY}"
        payload = {
            "contents": [{
                "parts": [
                    {"text": "Identify the exact consumer product brand and model in this image as a concise e-commerce search query (3-6 words, e.g. 'Apple iPhone 16 Pro' or 'Sony WH-1000XM4'). Return only the search query."},
                    {"inline_data": {"mime_type": mime, "data": b64}},
                ]
            }]
        }
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.post(url, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    text = (
                        data.get("candidates", [{}])[0]
                        .get("content", {})
                        .get("parts", [{}])[0]
                        .get("text", "")
                        .strip()
                    )
                    if 2 <= len(text) <= 80:
                        return re.sub(r"\s+", " ", text)
        except Exception as exc:
            logger.warning(f"Gemini vision detection skipped: {exc}")
        return None

    def _infer_keywords_from_filename(self, filename: str) -> str:
        clean_name = Path(filename).stem
        clean_text = re.sub(r"[_\-\.]+", " ", clean_name)
        # Strip resolution dimensions (1080x1920), camera prefixes, timestamps, and copy markers
        clean_text = re.sub(
            r"\b(img|screenshot|photo|dsc|pic|image|wa\d+|whatsapp|pxl|mvimg|copy|final|edited|\d+x\d+|\d{4,})\b",
            "",
            clean_text,
            flags=re.IGNORECASE,
        )
        clean_text = re.sub(r"\s+", " ", clean_text).strip()
        return clean_text if len(clean_text) >= 3 else "smartphone"

    async def process_image(self, file_bytes: bytes, filename: str) -> Dict[str, Any]:
        """
        Processes uploaded image:
        1. Optionally uploads to Cloudinary if credentials configured.
        2. Identifies product via Gemini Vision (if GEMINI_API_KEY is set) or cleaned filename.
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

        vision_query = await self._detect_via_gemini(file_bytes, filename)
        inferred_query = vision_query or self._infer_keywords_from_filename(filename)

        return {
            "filename": filename,
            "image_url": uploaded_url,
            "detected_keywords": inferred_query,
            "detection_method": "vision_ai" if vision_query else "filename",
            "storage_provider": "Cloudinary" if uploaded_url else "local_memory",
        }


image_search_service = ImageSearchService()
