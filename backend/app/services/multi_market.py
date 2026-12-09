import logging
import re
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
import httpx

from ..config import settings
from .product_matcher import extract_specs
from .product_classifier import classify_product, infer_brand, build_verified_description
from .search_cache import marketplace_circuit_breaker

logger = logging.getLogger("pricewise.multi_market")

_HTTP_TIMEOUT = httpx.Timeout(12.0, connect=3.5)
_HTTP_LIMITS = httpx.Limits(max_keepalive_connections=10, max_connections=20)
_shared_client: Optional[httpx.Client] = None


def _get_client() -> httpx.Client:
    global _shared_client
    if _shared_client is None or _shared_client.is_closed:
        _shared_client = httpx.Client(timeout=_HTTP_TIMEOUT, limits=_HTTP_LIMITS)
    return _shared_client


class MultiMarketService:
    """
    Live Multi-Marketplace Product Search service (Google Shopping India) via RapidAPI.
    Retrieves offers from Flipkart, Croma, Reliance Digital, Vijay Sales, Zepto, and other stores.
    """
    HOST = "real-time-product-search.p.rapidapi.com"
    BASE_URL = f"https://{HOST}/search"

    def __init__(self):
        self.api_key = settings.RAPIDAPI_KEY
        self.enabled = bool(self.api_key)

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def get_status(self) -> Dict[str, Any]:
        return {
            "name": "Indian Retailers & Multi-Marketplace (Live)",
            "configured": self.is_configured(),
            "enabled": self.enabled,
            "status": "active" if self.enabled else "disabled",
            "message": "Live Indian stores search active (Flipkart, Croma, etc.)" if self.enabled else "Key not configured",
        }

    def _clean_price(self, price_val: Any) -> Optional[float]:
        if price_val is None:
            return None
        if isinstance(price_val, (int, float)):
            return float(price_val)
        clean = re.sub(r"[^\d.]", "", str(price_val))
        try:
            return float(clean) if clean else None
        except ValueError:
            return None

    def search(self, query: str, max_results: int = 16, page: int = 1) -> List[Dict[str, Any]]:
        """
        Search live Indian e-commerce stores.
        """
        if not self.enabled:
            return []

        headers = {
            "x-rapidapi-key": self.api_key,
            "x-rapidapi-host": self.HOST,
            "Accept": "application/json",
        }

        params = {
            "q": query,
            "country": "in",
            "language": "en",
            "page": str(max(1, page)),
            "limit": str(max_results),
        }

        try:
            client = _get_client()
            response = client.get(self.BASE_URL, headers=headers, params=params)

            if response.status_code in (401, 403):
                logger.warning(f"Multi-Market auth error {response.status_code}")
                marketplace_circuit_breaker.record_auth_error("multi_market")
                return []
            if response.status_code == 429:
                logger.warning(f"Multi-Market search status 429: {response.text[:150]}")
                is_monthly = "monthly" in response.text.lower() or "quota" in response.text.lower()
                marketplace_circuit_breaker.record_rate_limit(
                    "multi_market",
                    cooldown_seconds=300.0 if is_monthly else 60.0,
                )
                return []
            if response.status_code != 200:
                logger.warning(f"Multi-Market search status {response.status_code}: {response.text[:150]}")
                marketplace_circuit_breaker.record_failure("multi_market")
                return []

            marketplace_circuit_breaker.record_success("multi_market")
            data = response.json()
            return self._parse_response(data, max_results)

        except Exception as e:
            logger.error(f"Multi-Market search error: {e}")
            marketplace_circuit_breaker.record_failure("multi_market")
            return []

    def _parse_response(self, data: Dict[str, Any], max_results: int) -> List[Dict[str, Any]]:
        products = []
        raw_items = data.get("data", {}).get("products", [])
        now_iso = datetime.now(timezone.utc).isoformat()

        for item in raw_items[:max_results]:
            title = item.get("product_title") or ""
            if not title:
                continue

            price_str = item.get("price")
            price = self._clean_price(price_str)
            if price is None or price <= 0:
                continue

            # Store / Marketplace name
            store_name = (item.get("store_name") or "Retailer").strip()
            # Clean up domains like "flipkart.com" -> "Flipkart"
            if "flipkart" in store_name.lower():
                store_name = "Flipkart"
            elif "croma" in store_name.lower():
                store_name = "Croma"
            elif "reliance" in store_name.lower():
                store_name = "Reliance Digital"
            elif store_name.endswith(".com") or store_name.endswith(".in") or store_name.endswith(".co.in"):
                store_name = store_name.split(".")[0].capitalize()

            # Image
            photos = item.get("product_photos") or []
            image_url = photos[0] if photos else None

            # URL
            product_url = item.get("product_page_url") or "#"

            # Shipping
            shipping_info = str(item.get("shipping", "")).lower()
            if "free" in shipping_info or price >= 499.0:
                shipping: Optional[float] = 0.0
            else:
                shipping = 50.0

            # Specs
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
                "marketplace": store_name,
                "price": price,
                "original_price": None,
                "shipping": shipping,
                "in_stock": True,
                "url": product_url,
                "checked_at": now_iso,
                "is_live": True,
            }

            prod_id = item.get("product_id") or f"multi_{len(products)+1}"
            raw_desc = item.get("product_description") or item.get("description")
            if not raw_desc and isinstance(item.get("product_attributes"), dict):
                attrs = [f"{k}: {v}" for k, v in list(item["product_attributes"].items())[:5] if k and v]
                if attrs:
                    raw_desc = " • ".join(attrs)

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
                "id": f"mkt_{prod_id}",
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


multi_market_service = MultiMarketService()
