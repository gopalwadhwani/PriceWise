import logging
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional

from .services.flipkart import flipkart_service
from .services.amazon import amazon_service
from .services.rapid_amazon import rapid_amazon_service
from .services.multi_market import multi_market_service
from .services.product_matcher import match_products, extract_specs
from .services.price_comparison import compare_offers
from .services.storage import storage_service

logger = logging.getLogger("pricewise.search")


def _generate_product_id(brand: str, model: str, variant: str) -> str:
    slug = f"{brand}_{model}_{variant}".lower().replace(" ", "_").replace("/", "_")
    return f"prod_{slug}"


def _merge_product_offers(base_product: Dict[str, Any], new_offers: List[Dict[str, Any]]) -> Dict[str, Any]:
    existing_offers = base_product.get("offers", [])
    seen_keys = {(o.get("marketplace"), o.get("url")) for o in existing_offers}
    merged_offers = list(existing_offers)

    for offer in new_offers:
        key = (offer.get("marketplace"), offer.get("url"))
        if key not in seen_keys:
            merged_offers.append(offer)
            seen_keys.add(key)

    base_product["offers"] = merged_offers
    return base_product


def search_products(q: str) -> Dict[str, Any]:
    """
    Search products across Flipkart, Amazon (if configured/enabled), and PriceWise Catalog.
    Includes strict variant conflict checking and price comparison rules.
    """
    clean_q = q.strip()
    query_specs = extract_specs(clean_q)
    query_dict = {
        "title": clean_q,
        "brand": query_specs.get("brand") or "",
        "model": query_specs.get("model") or clean_q,
        "variant": query_specs.get("storage") or query_specs.get("ram") or "",
    }

    marketplaces_queried = ["PriceWise Catalog"]
    live_items: List[Dict[str, Any]] = []

    # 1. Query live marketplaces if enabled
    if flipkart_service.enabled:
        marketplaces_queried.append("Flipkart")
        fk_results = flipkart_service.search(clean_q, max_results=5)
        live_items.extend(fk_results)

    if amazon_service.enabled:
        marketplaces_queried.append("Amazon")
        amz_results = amazon_service.search(clean_q, max_results=5)
        live_items.extend(amz_results)
    elif rapid_amazon_service.enabled:
        marketplaces_queried.append("Amazon India (Live)")
        rapid_results = rapid_amazon_service.search(clean_q, max_results=5)
        live_items.extend(rapid_results)

    # Multi-Marketplace Live Search (Flipkart, Croma, Indian Retailers)
    if multi_market_service.enabled:
        marketplaces_queried.append("Indian Retailers (Live)")
        multi_results = multi_market_service.search(clean_q, max_results=6)
        live_items.extend(multi_results)

    # 2. Retrieve catalog products
    catalog_products = storage_service.get_all_products()

    # 3. Match and aggregate
    candidate_products = [dict(p) for p in catalog_products]
    has_live_offers = False

    for live_item in live_items:
        has_live_offers = True
        matched_candidate = None

        for cand in candidate_products:
            classification, score, _ = match_products(cand, live_item)
            if classification == "exact" or (classification == "possible" and score >= 0.70):
                matched_candidate = cand
                break

        if matched_candidate:
            _merge_product_offers(matched_candidate, live_item.get("offers", []))
            if live_item.get("image") and not matched_candidate.get("image"):
                matched_candidate["image"] = live_item["image"]
        else:
            specs = extract_specs(live_item["title"])
            new_prod = {
                "id": live_item["id"],
                "title": live_item["title"],
                "brand": specs.get("brand") or live_item.get("brand") or "Marketplace",
                "model": specs.get("model") or live_item["title"],
                "variant": live_item.get("variant", "Standard"),
                "image": live_item.get("image"),
                "offers": live_item.get("offers", []),
                "is_live": True,
            }
            candidate_products.append(new_prod)

    # 4. Filter and score against the user's query
    results = []
    for prod in candidate_products:
        classification, score, reason = match_products(query_dict, prod)

        if classification == "not_a_match" or score < 0.40:
            continue

        comp_result = compare_offers(prod.get("offers", []), is_live=prod.get("is_live", False))
        prod_specs = extract_specs(f"{prod.get('title', '')} {prod.get('variant', '')}")

        # Persist newly discovered live products into storage so /api/compare/{id} can retrieve them!
        if prod.get("is_live") and not storage_service.get_product(prod["id"]):
            storage_service.save_product(prod)

        results.append({
            "id": prod["id"],
            "title": prod["title"],
            "brand": prod.get("brand", "General"),
            "model": prod.get("model", prod["title"]),
            "variant": prod.get("variant", "Standard"),
            "image": prod.get("image"),
            "match": classification,
            "confidence": score,
            "best_price": comp_result["best_price"],
            "best_marketplace": comp_result["best_marketplace"],
            "savings": comp_result["savings"],
            "offers": comp_result["offers"],
            "is_sample_data": not any(o.get("is_live", False) for o in comp_result["offers"]),
            "specs": prod_specs,
            "last_checked": datetime.now(timezone.utc).isoformat(),
        })

    # Sort results by confidence, then best price availability, then savings
    results.sort(
        key=lambda r: (
            1 if r["match"] == "exact" else 0,
            r["confidence"],
            r["best_price"] is not None,
            -(r["savings"] or 0),
        ),
        reverse=True
    )

    is_overall_sample = not has_live_offers

    return {
        "query": clean_q,
        "count": len(results),
        "results": results,
        "is_sample_data": is_overall_sample,
        "marketplaces_queried": marketplaces_queried,
    }


def compare_product(product_id: str) -> Optional[Dict[str, Any]]:
    """
    Get detailed price comparison and record history point.
    """
    product = storage_service.get_product(product_id)
    if not product:
        return None

    comp_result = compare_offers(product.get("offers", []), is_live=product.get("is_live", False))

    if comp_result["best_price"] and comp_result["best_marketplace"]:
        best_off = comp_result["best_offer"]
        storage_service.record_price_history(
            product_id=product["id"],
            marketplace=best_off["marketplace"],
            price=best_off["price"],
            shipping=best_off["shipping"],
        )

    prod_specs = extract_specs(f"{product.get('title', '')} {product.get('variant', '')}")

    return {
        "id": product["id"],
        "title": product["title"],
        "brand": product.get("brand", "General"),
        "model": product.get("model", product["title"]),
        "variant": product.get("variant", "Standard"),
        "image": product.get("image"),
        "match": "exact",
        "confidence": 1.0,
        "best_price": comp_result["best_price"],
        "best_marketplace": comp_result["best_marketplace"],
        "savings": comp_result["savings"],
        "offers": comp_result["offers"],
        "is_sample_data": not any(o.get("is_live", False) for o in comp_result["offers"]),
        "specs": prod_specs,
        "last_checked": datetime.now(timezone.utc).isoformat(),
    }


def get_product_price_history(product_id: str) -> Dict[str, Any]:
    """Retrieve historical price records for a product."""
    product = storage_service.get_product(product_id)
    history = storage_service.get_price_history(product_id)

    prices = [h["total"] for h in history if h.get("total") is not None]
    if not prices:
        prices = [h["price"] for h in history if h.get("price") is not None]

    return {
        "product_id": product_id,
        "title": product.get("title", "Product") if product else "Unknown Product",
        "history": history,
        "lowest_recorded": min(prices) if prices else None,
        "highest_recorded": max(prices) if prices else None,
        "current_lowest": min(prices) if prices else None,
    }
