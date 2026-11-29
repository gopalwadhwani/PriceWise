import logging
import re
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
import httpx

from ..config import settings
from .product_matcher import extract_specs

logger = logging.getLogger("pricewise.multi_market")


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

    def search(self, query: str, max_results: int = 8) -> List[Dict[str, Any]]:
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
            "limit": str(max_results),
        }

        try:
            with httpx.Client(timeout=15.0) as client:
                response = client.get(self.BASE_URL, headers=headers, params=params)

                if response.status_code != 200:
                    logger.warning(f"Multi-Market search status {response.status_code}: {response.text[:150]}")
                    return []

                data = response.json()
                return self._parse_response(data, max_results)

        except Exception as e:
            logger.error(f"Multi-Market search error: {e}")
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
            brand = specs.get("brand") or "Product"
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

            products.append({
                "id": f"mkt_{prod_id}",
                "title": title,
                "brand": brand.capitalize(),
                "model": title,
                "variant": variant_str,
                "image": image_url,
                "offers": [offer],
                "is_live": True,
            })

        return products


multi_market_service = MultiMarketService()
