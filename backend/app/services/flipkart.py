import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
import httpx

from ..config import settings
from .product_matcher import extract_specs
from .product_classifier import classify_product, infer_brand, build_verified_description
from .search_cache import marketplace_circuit_breaker

logger = logging.getLogger("pricewise.flipkart")

_HTTP_TIMEOUT = httpx.Timeout(6.5, connect=2.5)
_HTTP_LIMITS = httpx.Limits(max_keepalive_connections=10, max_connections=20)
_shared_client: Optional[httpx.Client] = None


def _get_client() -> httpx.Client:
    global _shared_client
    if _shared_client is None or _shared_client.is_closed:
        _shared_client = httpx.Client(timeout=_HTTP_TIMEOUT, limits=_HTTP_LIMITS)
    return _shared_client


class FlipkartService:
    BASE_URL = "https://affiliate-api.flipkart.net/affiliate/1.0/search.json"

    def __init__(self):
        self.affiliate_id = settings.FLIPKART_AFFILIATE_ID
        self.affiliate_token = settings.FLIPKART_AFFILIATE_TOKEN
        self.enabled = settings.FLIPKART_API_ENABLED and bool(self.affiliate_id and self.affiliate_token)

    def is_configured(self) -> bool:
        return bool(self.affiliate_id and self.affiliate_token)

    def get_status(self) -> Dict[str, Any]:
        if not self.is_configured():
            return {
                "name": "Flipkart Affiliate API",
                "configured": False,
                "enabled": False,
                "status": "disabled_no_credentials",
                "message": "Flipkart Affiliate ID or Token not configured in .env",
            }
        if not settings.FLIPKART_API_ENABLED:
            return {
                "name": "Flipkart Affiliate API",
                "configured": True,
                "enabled": False,
                "status": "disabled_by_config",
                "message": "Flipkart API is configured but FLIPKART_API_ENABLED is set to false",
            }
        return {
            "name": "Flipkart Affiliate API",
            "configured": True,
            "enabled": True,
            "status": "active",
            "message": "Flipkart Affiliate API is configured and active",
        }

    def search(self, query: str, max_results: int = 10) -> List[Dict[str, Any]]:
        """
        Search Flipkart products via official Affiliate API.
        Returns a list of normalized product objects with offers.
        """
        if not self.enabled:
            logger.info("Flipkart API is disabled or credentials missing. Skipping live query.")
            return []

        headers = {
            "Fk-Affiliate-Id": self.affiliate_id,
            "Fk-Affiliate-Token": self.affiliate_token,
            "Accept": "application/json",
            "User-Agent": "PriceWise-PriceComparator/1.0",
        }
        params = {
            "query": query,
            "resultCount": max_results,
        }

        try:
            client = _get_client()
            response = client.get(self.BASE_URL, headers=headers, params=params)

            if response.status_code == 401 or response.status_code == 403:
                logger.error("Flipkart API authentication failed. Verify affiliate credentials.")
                marketplace_circuit_breaker.record_auth_error("flipkart")
                return []
            elif response.status_code == 429:
                logger.warning("Flipkart API rate limit reached. Returning cached or fallback results.")
                marketplace_circuit_breaker.record_rate_limit("flipkart")
                return []
            elif response.status_code != 200:
                logger.error(f"Flipkart API returned unexpected status {response.status_code}: {response.text[:200]}")
                marketplace_circuit_breaker.record_failure("flipkart")
                return []

            marketplace_circuit_breaker.record_success("flipkart")
            data = response.json()
            return self._parse_response(data)

        except httpx.RequestError as e:
            logger.error(f"Flipkart network request failed: {e}")
            marketplace_circuit_breaker.record_failure("flipkart")
            return []
        except Exception as e:
            logger.error(f"Flipkart API processing error: {e}", exc_info=True)
            marketplace_circuit_breaker.record_failure("flipkart")
            return []

    def _parse_response(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Parse raw Flipkart API response into normalized PriceWise schema.
        """
        products = []
        product_list = data.get("productInfoList", [])
        now_iso = datetime.now(timezone.utc).isoformat()

        for item in product_list:
            base_info = item.get("productBaseInfoV1", {})
            if not base_info:
                continue

            product_id = base_info.get("productId") or f"fk_{len(products)+1}"
            title = base_info.get("title", "")
            if not title:
                continue

            # Image extraction (choose highest res available)
            images = base_info.get("imageUrls", {})
            image_url = (
                images.get("800x800")
                or images.get("400x400")
                or images.get("200x200")
                or (next(iter(images.values())) if images else None)
            )

            # Pricing
            special_price = base_info.get("flipkartSpecialPrice", {}).get("amount")
            selling_price = base_info.get("flipkartSellingPrice", {}).get("amount")
            mrp = base_info.get("maximumRetailPrice", {}).get("amount")

            price = special_price or selling_price or 0.0
            original_price = mrp or selling_price

            # Stock
            in_stock = bool(base_info.get("inStock", True))

            # Shipping charges
            # First check explicit freeShipping flag, then check shipping options
            shipping: Optional[float] = None
            shipping_info = base_info.get("productShippingBaseInfo", {})

            if base_info.get("freeShipping", False):
                # Explicitly marked free shipping
                shipping = 0.0
            else:
                shipping_options = shipping_info.get("shippingOptions", [])
                if shipping_options:
                    rate = float(shipping_options[0].get("shippingRate", {}).get("amount", 0.0))
                    shipping = rate  # 0.0 = free, positive = paid, None = unknown

            product_url = base_info.get("productUrl", "#")
            brand = base_info.get("productBrand", "") or infer_brand(title) or "Flipkart"
            attributes = base_info.get("attributes", {})
            color = attributes.get("color")
            storage = attributes.get("storage")
            specs = extract_specs(title)
            classification_info = classify_product(title, price=float(price) if price else None)

            variant_parts = [p for p in [color, storage] if p]
            variant_str = " / ".join(variant_parts) if variant_parts else "Standard"

            verified_desc = build_verified_description(
                title=title,
                raw_description=base_info.get("productDescription"),
                variant=variant_str,
                brand=brand,
                specs=specs,
                price=float(price) if price else None,
                category_hint=classification_info["category"],
            )

            offer = {
                "marketplace": "Flipkart",
                "price": float(price),
                "original_price": float(original_price) if original_price else None,
                "shipping": shipping,
                "in_stock": in_stock,
                "url": product_url,
                "checked_at": now_iso,
                "is_live": True,
            }

            products.append({
                "id": f"fk_{product_id}",
                "title": title,
                "brand": brand,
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


flipkart_service = FlipkartService()
