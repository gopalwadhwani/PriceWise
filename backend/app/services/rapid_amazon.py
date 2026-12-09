import logging
import re
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
import httpx

from ..config import settings
from .product_matcher import extract_specs
from .product_classifier import classify_product, infer_brand, build_verified_description
from .search_cache import marketplace_circuit_breaker

logger = logging.getLogger("pricewise.rapid_amazon")

_HTTP_TIMEOUT = httpx.Timeout(12.0, connect=3.5)
_HTTP_LIMITS = httpx.Limits(max_keepalive_connections=10, max_connections=20)
_shared_client: Optional[httpx.Client] = None


def _get_client() -> httpx.Client:
    global _shared_client
    if _shared_client is None or _shared_client.is_closed:
        _shared_client = httpx.Client(timeout=_HTTP_TIMEOUT, limits=_HTTP_LIMITS)
    return _shared_client


class RapidAmazonService:
    """
    Live Amazon India Real-Time Product Search service via RapidAPI.
    Queries Amazon India (country=IN), extracts prices in INR (₹), shipping, and product URLs.
    """
    HOST = "real-time-amazon-data.p.rapidapi.com"
    BASE_URL = f"https://{HOST}/search"

    def __init__(self):
        self.api_key = settings.RAPIDAPI_KEY
        self.enabled = bool(settings.RAPIDAPI_AMAZON_ENABLED and self.api_key)

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def get_status(self) -> Dict[str, Any]:
        if not self.is_configured():
            return {
                "name": "Amazon India (RapidAPI Live)",
                "configured": False,
                "enabled": False,
                "status": "disabled_no_key",
                "message": "RAPIDAPI_KEY not configured in .env",
            }
        return {
            "name": "Amazon India (RapidAPI Live)",
            "configured": True,
            "enabled": self.enabled,
            "status": "active" if self.enabled else "disabled_by_config",
            "message": "Live Amazon India search active" if self.enabled else "Disabled by config",
        }

    def _clean_price(self, price_val: Any) -> Optional[float]:
        if price_val is None:
            return None
        if isinstance(price_val, (int, float)):
            return float(price_val)
        # Parse currency strings like "₹18,999", "INR 18,999.00", "18999"
        clean = re.sub(r"[^\d.]", "", str(price_val))
        try:
            return float(clean) if clean else None
        except ValueError:
            return None

    def search(self, query: str, max_results: int = 16, page: int = 1) -> List[Dict[str, Any]]:
        """
        Search live Amazon India for products matching the query.
        """
        if not self.enabled:
            logger.info("RapidAPI Amazon service is disabled or API key missing.")
            return []

        headers = {
            "x-rapidapi-key": self.api_key,
            "x-rapidapi-host": self.HOST,
            "Accept": "application/json",
        }

        # Query specifically on Amazon.in (India marketplace)
        params = {
            "query": query,
            "page": str(max(1, page)),
            "country": "IN",
        }

        try:
            client = _get_client()
            response = client.get(self.BASE_URL, headers=headers, params=params)

            if response.status_code == 401 or response.status_code == 403:
                logger.error("RapidAPI authentication failed. Check your RAPIDAPI_KEY.")
                marketplace_circuit_breaker.record_auth_error("rapid_amazon")
                return []
            elif response.status_code == 429:
                logger.warning("RapidAPI rate limit reached.")
                is_monthly = "monthly" in response.text.lower() or "quota" in response.text.lower()
                marketplace_circuit_breaker.record_rate_limit(
                    "rapid_amazon",
                    cooldown_seconds=300.0 if is_monthly else 60.0,
                )
                return []
            elif response.status_code != 200:
                logger.error(f"RapidAPI returned status {response.status_code}: {response.text[:200]}")
                marketplace_circuit_breaker.record_failure("rapid_amazon")
                return []

            marketplace_circuit_breaker.record_success("rapid_amazon")
            data = response.json()
            return self._parse_response(data, max_results)

        except httpx.RequestError as e:
            logger.error(f"RapidAPI network request error: {e}")
            marketplace_circuit_breaker.record_failure("rapid_amazon")
            return []
        except Exception as e:
            logger.error(f"RapidAPI unexpected error: {e}", exc_info=True)
            marketplace_circuit_breaker.record_failure("rapid_amazon")
            return []

    def _parse_response(self, data: Dict[str, Any], max_results: int) -> List[Dict[str, Any]]:
        products = []
        raw_items = data.get("data", {}).get("products", [])
        now_iso = datetime.now(timezone.utc).isoformat()

        for item in raw_items[:max_results]:
            asin = item.get("asin") or item.get("product_id") or ""
            title = item.get("product_title") or item.get("title") or ""
            if not title:
                continue

            # Pricing
            price_str = item.get("product_price") or item.get("price")
            orig_price_str = item.get("product_original_price") or item.get("original_price")
            price = self._clean_price(price_str)
            original_price = self._clean_price(orig_price_str)

            if price is None or price <= 0:
                continue

            # Image
            image_url = item.get("product_photo") or item.get("product_image") or item.get("image")

            # URL
            product_url = item.get("product_url") or f"https://www.amazon.in/dp/{asin}"

            # Shipping / Delivery: Amazon India offers free delivery on orders >= ₹499
            # or for Prime items. Set free delivery (0.0) if price >= 499 or is_prime.
            is_prime = item.get("is_prime", False)
            if is_prime or price >= 499.0:
                shipping: Optional[float] = 0.0
            else:
                shipping: Optional[float] = 40.0

            # Specs & variant detection
            specs = extract_specs(title)
            brand = specs.get("brand") or infer_brand(title) or "Marketplace"
            classification_info = classify_product(title, price=price)
            variant_parts = []
            if specs.get("ram") and specs.get("storage"):
                variant_parts.append(f"{specs['ram'].upper()}/{specs['storage'].upper()}")
            elif specs.get("storage"):
                variant_parts.append(specs["storage"].upper())
            elif specs.get("ram"):
                variant_parts.append(specs["ram"].upper())
            if specs.get("color"):
                variant_parts.append(specs["color"].capitalize())
            variant_str = " / ".join(variant_parts) if variant_parts else "Standard"

            offer = {
                "marketplace": "Amazon",
                "price": price,
                "original_price": original_price,
                "shipping": shipping,
                "in_stock": True,
                "url": product_url,
                "checked_at": now_iso,
                "is_live": True,
            }

            raw_desc = (
                item.get("product_description")
                or item.get("about_product")
                or item.get("description")
            )
            verified_desc = build_verified_description(
                title=title,
                raw_description=raw_desc,
                variant=variant_str,
                brand=brand,
                specs=specs,
                price=price,
                category_hint=classification_info["category"],
            )

            products.append({
                "id": f"amz_{asin}" if asin else f"amz_live_{len(products)+1}",
                "title": title,
                "brand": brand.capitalize(),
                "model": title,
                "variant": variant_str,
                "category": classification_info["category"],
                "is_accessory": classification_info["is_accessory"],
                "accessory_type": classification_info["accessory_type"],
                "description": verified_desc,
                "image": image_url,
                "offers": [offer],
                "is_live": True,
            })

        return products


rapid_amazon_service = RapidAmazonService()
