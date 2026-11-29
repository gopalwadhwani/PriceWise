import re
from typing import Dict, Any, Optional
from urllib.parse import urlparse, parse_qs, unquote


def extract_product_from_url(url: str) -> Dict[str, Any]:
    """
    Extracts marketplace, product identifiers (ASIN/FSN), and product query string
    from supported e-commerce URLs (Flipkart, Amazon, etc.).
    """
    cleaned_url = url.strip()
    parsed = urlparse(cleaned_url)
    domain = parsed.netloc.lower()
    path = parsed.path
    query_params = parse_qs(parsed.query)

    result: Dict[str, Any] = {
        "url": cleaned_url,
        "marketplace": "Unknown",
        "product_id": None,
        "extracted_query": None,
        "supported": False,
    }

    # 1. Flipkart Extraction
    if "flipkart.com" in domain:
        result["marketplace"] = "Flipkart"
        result["supported"] = True

        # Extract PID from query param ?pid=...
        if "pid" in query_params and query_params["pid"]:
            result["product_id"] = query_params["pid"][0]

        # Extract title slug from path e.g. /apple-iphone-15-blue-128-gb/p/itm...
        slug_match = re.search(r"flipkart\.com/([^/]+)/p/([^/?]+)", cleaned_url)
        if slug_match:
            slug = slug_match.group(1)
            result["extracted_query"] = unquote(slug).replace("-", " ")
            if not result["product_id"]:
                result["product_id"] = slug_match.group(2)
        elif not result["extracted_query"] and path:
            # Fallback path segment
            segments = [s for s in path.split("/") if s and s != "p"]
            if segments:
                result["extracted_query"] = unquote(segments[0]).replace("-", " ")

    # 2. Amazon Extraction
    elif "amazon." in domain:
        result["marketplace"] = "Amazon"
        result["supported"] = True

        # Extract ASIN: /dp/B0..., /gp/product/B0..., /product/B0...
        asin_match = re.search(r"/(?:dp|gp/product|product)/([A-Z0-9]{10})", cleaned_url)
        if asin_match:
            result["product_id"] = asin_match.group(1)

        # Extract title slug from path e.g. /Apple-iPhone-15-128-GB/dp/B0...
        title_match = re.search(r"amazon\.[^/]+/([^/]+)/(?:dp|gp/product)/", cleaned_url)
        if title_match:
            slug = title_match.group(1)
            result["extracted_query"] = unquote(slug).replace("-", " ")
        elif not result["extracted_query"]:
            segments = [s for s in path.split("/") if s and s not in ("dp", "gp", "product")]
            if segments:
                result["extracted_query"] = unquote(segments[0]).replace("-", " ")

    # 3. Generic fallback
    else:
        # Extract meaningful words from URL path
        path_segments = [s for s in path.split("/") if s and len(s) > 2]
        if path_segments:
            result["extracted_query"] = unquote(path_segments[-1]).replace("-", " ").replace("_", " ")

    # Clean up extracted query
    if result["extracted_query"]:
        # Remove numbers-only fragments or hash IDs
        clean_words = [
            w for w in result["extracted_query"].split()
            if not re.match(r"^[a-f0-9]{16,}$", w, re.IGNORECASE)
        ]
        result["extracted_query"] = " ".join(clean_words).strip()

    return result
