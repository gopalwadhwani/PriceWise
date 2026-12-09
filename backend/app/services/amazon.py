import hashlib
import hmac
import json
import logging
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
import httpx

from ..config import settings
from .product_matcher import extract_specs
from .search_cache import marketplace_circuit_breaker

logger = logging.getLogger("pricewise.amazon")

_HTTP_TIMEOUT = httpx.Timeout(6.5, connect=2.5)
_HTTP_LIMITS = httpx.Limits(max_keepalive_connections=10, max_connections=20)
_shared_client: Optional[httpx.Client] = None


def _get_client() -> httpx.Client:
    global _shared_client
    if _shared_client is None or _shared_client.is_closed:
        _shared_client = httpx.Client(timeout=_HTTP_TIMEOUT, limits=_HTTP_LIMITS)
    return _shared_client


class AmazonService:
    """
    Amazon Product Advertising API 5.0 (PA-API 5.0 / Amazon Creators API).
    Complies with AWS SigV4 authentication standard for webservices.amazon.in.
    """
    SERVICE = "ProductAdvertisingAPI"

    def __init__(self):
        self.access_key = settings.AMAZON_ACCESS_KEY
        self.secret_key = settings.AMAZON_SECRET_KEY
        self.partner_tag = settings.AMAZON_PARTNER_TAG
        self.region = settings.AMAZON_REGION or "eu-west-1"
        self.host = settings.AMAZON_HOST or "webservices.amazon.in"
        self.enabled = (
            settings.AMAZON_API_ENABLED
            and bool(self.access_key and self.secret_key and self.partner_tag)
        )

    def is_configured(self) -> bool:
        return bool(self.access_key and self.secret_key and self.partner_tag)

    def get_status(self) -> Dict[str, Any]:
        if not self.is_configured():
            return {
                "name": "Amazon Creators / PA-API 5.0",
                "configured": False,
                "enabled": False,
                "status": "disabled_no_credentials",
                "message": "Amazon Access Key, Secret Key, or Partner Tag not set in .env",
            }
        if not settings.AMAZON_API_ENABLED:
            return {
                "name": "Amazon Creators / PA-API 5.0",
                "configured": True,
                "enabled": False,
                "status": "disabled_by_config",
                "message": "Amazon credentials configured but AMAZON_API_ENABLED is set to false",
            }
        return {
            "name": "Amazon Creators / PA-API 5.0",
            "configured": True,
            "enabled": True,
            "status": "active",
            "message": "Amazon Creators / PA-API 5.0 is configured and active",
        }

    def _sign(self, key: bytes, msg: str) -> bytes:
        return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()

    def _get_signature_key(self, key: str, date_stamp: str, region_name: str, service_name: str) -> bytes:
        k_date = self._sign(("AWS4" + key).encode("utf-8"), date_stamp)
        k_region = self._sign(k_date, region_name)
        k_service = self._sign(k_region, service_name)
        k_signing = self._sign(k_service, "aws4_request")
        return k_signing

    def search(self, query: str, max_results: int = 10) -> List[Dict[str, Any]]:
        """
        Search Amazon marketplace using official PA-API 5.0 SearchItems operation.
        """
        if not self.enabled:
            logger.info("Amazon API is disabled or credentials missing. Skipping live query.")
            return []

        endpoint = f"https://{self.host}/paapi5/searchitems"
        amz_target = "com.amazon.paapi5.v1.ProductAdvertisingAPIv1.SearchItems"

        payload = {
            "Keywords": query,
            "Resources": [
                "Images.Primary.Large",
                "ItemInfo.Title",
                "ItemInfo.ByLineInfo",
                "ItemInfo.ProductInfo",
                "Offers.Listings.Price",
                "Offers.Listings.DeliveryInfo.IsFreeShippingEligible",
                "Offers.Listings.Availability.Type",
            ],
            "PartnerTag": self.partner_tag,
            "PartnerType": "Associates",
            "Marketplace": "www.amazon.in",
            "ItemCount": min(max_results, 10),
        }

        request_body = json.dumps(payload, separators=(",", ":"))

        now = datetime.now(timezone.utc)
        amz_date = now.strftime("%Y%m%dT%H%M%SZ")
        date_stamp = now.strftime("%Y%m%d")

        # Canonical Request
        canonical_uri = "/paapi5/searchitems"
        canonical_querystring = ""
        canonical_headers = (
            f"content-encoding:amz-1.0\n"
            f"content-type:application/json; charset=utf-8\n"
            f"host:{self.host}\n"
            f"x-amz-date:{amz_date}\n"
            f"x-amz-target:{amz_target}\n"
        )
        signed_headers = "content-encoding;content-type;host;x-amz-date;x-amz-target"
        payload_hash = hashlib.sha256(request_body.encode("utf-8")).hexdigest()

        canonical_request = (
            f"POST\n"
            f"{canonical_uri}\n"
            f"{canonical_querystring}\n"
            f"{canonical_headers}\n"
            f"{signed_headers}\n"
            f"{payload_hash}"
        )

        # String to sign
        algorithm = "AWS4-HMAC-SHA256"
        credential_scope = f"{date_stamp}/{self.region}/{self.SERVICE}/aws4_request"
        string_to_sign = (
            f"{algorithm}\n"
            f"{amz_date}\n"
            f"{credential_scope}\n"
            f"{hashlib.sha256(canonical_request.encode('utf-8')).hexdigest()}"
        )

        signing_key = self._get_signature_key(self.secret_key, date_stamp, self.region, self.SERVICE)
        signature = hmac.new(signing_key, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()

        authorization_header = (
            f"{algorithm} Credential={self.access_key}/{credential_scope}, "
            f"SignedHeaders={signed_headers}, Signature={signature}"
        )

        headers = {
            "Content-Type": "application/json; charset=utf-8",
            "Content-Encoding": "amz-1.0",
            "Host": self.host,
            "X-Amz-Date": amz_date,
            "X-Amz-Target": amz_target,
            "Authorization": authorization_header,
        }

        try:
            client = _get_client()
            response = client.post(endpoint, headers=headers, content=request_body)

            if response.status_code == 401 or response.status_code == 403:
                logger.error("Amazon PA-API authentication failed. Verify Access Key, Secret Key and Associate Tag.")
                marketplace_circuit_breaker.record_auth_error("amazon_pa")
                return []
            elif response.status_code == 429:
                logger.warning("Amazon PA-API rate limit exceeded.")
                marketplace_circuit_breaker.record_rate_limit("amazon_pa")
                return []
            elif response.status_code != 200:
                logger.error(f"Amazon PA-API error {response.status_code}: {response.text[:200]}")
                marketplace_circuit_breaker.record_failure("amazon_pa")
                return []

            marketplace_circuit_breaker.record_success("amazon_pa")
            data = response.json()
            return self._parse_response(data)

        except httpx.RequestError as e:
            logger.error(f"Amazon PA-API network error: {e}")
            marketplace_circuit_breaker.record_failure("amazon_pa")
            return []
        except Exception as e:
            logger.error(f"Amazon PA-API processing error: {e}", exc_info=True)
            marketplace_circuit_breaker.record_failure("amazon_pa")
            return []

    def _parse_response(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        products = []
        search_result = data.get("SearchResult", {})
        items = search_result.get("Items", [])
        now_iso = datetime.now(timezone.utc).isoformat()

        for item in items:
            asin = item.get("ASIN", "")
            detail_url = item.get("DetailPageURL", f"https://www.amazon.in/dp/{asin}")
            item_info = item.get("ItemInfo", {})
            title = item_info.get("Title", {}).get("DisplayValue", "")
            if not title:
                continue

            byline = item_info.get("ByLineInfo", {})
            brand = byline.get("Brand", {}).get("DisplayValue", "Amazon")

            # Image
            images = item.get("Images", {})
            image_url = images.get("Primary", {}).get("Large", {}).get("URL")

            # Offers
            offers_data = item.get("Offers", {}).get("Listings", [])
            price = 0.0
            shipping: Optional[float] = None
            in_stock = True

            if offers_data:
                primary_listing = offers_data[0]
                price_info = primary_listing.get("Price", {})
                price = float(price_info.get("Amount", 0.0))
                
                delivery_info = primary_listing.get("DeliveryInfo", {})
                if delivery_info.get("IsFreeShippingEligible", False):
                    shipping = 0.0
                else:
                    shipping = None  # Unknown shipping charge

                availability = primary_listing.get("Availability", {}).get("Type")
                if availability and availability.lower() not in ("now", "available"):
                    in_stock = False

            offer = {
                "marketplace": "Amazon",
                "price": price,
                "original_price": None,
                "shipping": shipping,
                "in_stock": in_stock,
                "url": detail_url,
                "checked_at": now_iso,
                "is_live": True,
            }

            # Extract variant info from the title (RAM, storage, color)
            specs = extract_specs(title)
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

            products.append({
                "id": f"amz_{asin}",
                "title": title,
                "brand": brand,
                "model": title,
                "variant": variant_str,
                "image": image_url,
                "offers": [offer],
                "is_live": True,
            })

        return products


amazon_service = AmazonService()
