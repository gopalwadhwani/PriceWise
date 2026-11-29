from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any, Optional, Tuple
from ..config import settings


def parse_timestamp(ts: Any) -> datetime:
    """Parse ISO timestamp or return current UTC time."""
    if isinstance(ts, datetime):
        if ts.tzinfo is None:
            return ts.replace(tzinfo=timezone.utc)
        return ts
    try:
        dt = datetime.fromisoformat(str(ts))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return datetime.now(timezone.utc)


def calculate_freshness(checked_at_dt: datetime, is_live_fetch: bool = False) -> Tuple[bool, str]:
    """
    Returns (is_stale, freshness_label).
    freshness_label: "live" | "recent" | "stale"
    """
    now = datetime.now(timezone.utc)
    age = now - checked_at_dt

    if is_live_fetch or age < timedelta(minutes=15):
        return False, "live"
    elif age <= timedelta(hours=settings.STALE_AFTER_HOURS):
        return False, "recent"
    else:
        return True, "stale"


def process_marketplace_offer(offer: Dict[str, Any], is_live_fetch: bool = False) -> Dict[str, Any]:
    """
    Normalize and validate an offer according to comparison rules.
    - Total price = product price + shipping (if known).
    - Unknown shipping must NOT be treated as zero.
    - Out of stock offers cannot be comparable.
    - Stale offers cannot be comparable.
    """
    price = float(offer.get("price", 0.0))
    shipping_val = offer.get("shipping")
    shipping = float(shipping_val) if shipping_val is not None else None
    in_stock = bool(offer.get("in_stock", True))
    
    checked_dt = parse_timestamp(offer.get("checked_at", datetime.now(timezone.utc).isoformat()))
    stale, freshness_label = calculate_freshness(checked_dt, is_live_fetch=is_live_fetch or offer.get("is_live", False))

    shipping_known = shipping is not None
    total_estimate = (price + shipping) if shipping_known else None

    # An offer is comparable only if in stock, fresh (not stale), and shipping is known.
    comparable = in_stock and (not stale) and shipping_known and (total_estimate is not None)

    return {
        "marketplace": offer.get("marketplace", "Unknown"),
        "price": price,
        "original_price": offer.get("original_price"),
        "shipping": shipping,
        "in_stock": in_stock,
        "url": offer.get("url", "#"),
        "checked_at": checked_dt.isoformat(),
        "stale": stale,
        "freshness_label": freshness_label,
        "shipping_known": shipping_known,
        "total_estimate": total_estimate,
        "comparable": comparable,
        "is_live": freshness_label == "live" and offer.get("is_live", False),
        "seller": offer.get("seller"),
        "rating": offer.get("rating"),
    }


def compare_offers(offers_data: List[Dict[str, Any]], is_live: bool = False) -> Dict[str, Any]:
    """
    Evaluates all offers for a product:
    - Sorts offers with highest confidence / best comparable price first.
    - Determines lowest comparable offer.
    - Calculates savings across comparable offers.
    """
    processed_offers = [process_marketplace_offer(o, is_live_fetch=is_live) for o in offers_data]

    # Sort key:
    # 1. Comparable offers first, sorted by total_estimate ascending
    # 2. In-stock fresh offers with unknown shipping, sorted by price ascending
    # 3. Stale or out-of-stock offers last
    def sort_key(o: Dict[str, Any]):
        if o["comparable"]:
            return (0, o["total_estimate"] if o["total_estimate"] is not None else float("inf"))
        if o["in_stock"] and not o["stale"]:
            return (1, o["price"])
        return (2, o["price"])

    processed_offers.sort(key=sort_key)

    comparable_offers = [o for o in processed_offers if o["comparable"] and o["total_estimate"] is not None]

    best_offer = comparable_offers[0] if comparable_offers else None
    best_price = best_offer["total_estimate"] if best_offer else None
    best_marketplace = best_offer["marketplace"] if best_offer else None

    # Calculate savings
    if len(comparable_offers) >= 2:
        estimates = [o["total_estimate"] for o in comparable_offers if o["total_estimate"] is not None]
        savings = round(max(estimates) - min(estimates), 2)
    else:
        savings = None

    return {
        "offers": processed_offers,
        "best_offer": best_offer,
        "best_price": best_price,
        "best_marketplace": best_marketplace,
        "savings": savings,
        "has_comparable_offers": len(comparable_offers) > 0,
    }
