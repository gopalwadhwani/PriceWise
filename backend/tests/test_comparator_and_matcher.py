import pytest
from datetime import datetime, timedelta, timezone

from backend.app.services.product_matcher import (
    extract_specs,
    check_spec_conflict,
    match_products,
)
from backend.app.services.price_comparison import (
    process_marketplace_offer,
    compare_offers,
)
from backend.app.services.url_extractor import extract_product_from_url


def test_spec_extraction():
    specs = extract_specs("Apple iPhone 15 Pro Max 256GB Blue 8GB RAM")
    assert specs["brand"] == "apple"
    assert specs["storage"] == "256gb"
    assert specs["ram"] == "8gb"
    assert specs["color"] == "blue"


def test_variant_conflict_storage():
    """A 128GB phone must not be matched with a 256GB version."""
    phone_128 = {"brand": "Nova", "title": "Nova X5 128GB", "model": "X5", "variant": "8GB/128GB"}
    phone_256 = {"brand": "Nova", "title": "Nova X5 256GB", "model": "X5", "variant": "8GB/256GB"}

    classification, score, reason = match_products(phone_128, phone_256)
    assert classification == "not_a_match"
    assert score == 0.0
    assert "Storage mismatch" in reason


def test_variant_conflict_ram():
    """An 8GB RAM laptop must not be incorrectly matched with a 16GB RAM version."""
    laptop_8gb = {"brand": "Zenith", "title": "Zenith 15 Laptop 8GB RAM", "model": "Z15", "variant": "8GB RAM"}
    laptop_16gb = {"brand": "Zenith", "title": "Zenith 15 Laptop 16GB RAM", "model": "Z15", "variant": "16GB RAM"}

    classification, score, reason = match_products(laptop_8gb, laptop_16gb)
    assert classification == "not_a_match"
    assert score == 0.0
    assert "RAM mismatch" in reason


def test_brand_conflict():
    prod_a = {"brand": "Apple", "title": "iPhone 15", "model": "15", "variant": "128GB"}
    prod_b = {"brand": "Samsung", "title": "Galaxy S24", "model": "S24", "variant": "128GB"}

    classification, score, reason = match_products(prod_a, prod_b)
    assert classification == "not_a_match"
    assert score == 0.0
    assert "Brand mismatch" in reason


def test_exact_match():
    prod_a = {"brand": "Nova", "title": "Nova X5 Smartphone", "model": "X5", "variant": "8GB/128GB"}
    prod_b = {"brand": "Nova", "title": "Nova X5 Smartphone (8GB/128GB)", "model": "X5", "variant": "8GB/128GB"}

    classification, score, reason = match_products(prod_a, prod_b)
    assert classification == "exact"
    assert score >= 0.80


def test_price_comparison_rules_shipping_unknown():
    """Unknown shipping must not be treated as zero, and offer cannot be comparable."""
    offer = {
        "marketplace": "StoreA",
        "price": 1000.0,
        "shipping": None,  # Unknown
        "in_stock": True,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
    processed = process_marketplace_offer(offer)
    assert processed["shipping"] is None
    assert processed["shipping_known"] is False
    assert processed["total_estimate"] is None
    assert processed["comparable"] is False


def test_price_comparison_rules_out_of_stock():
    """Out-of-stock offers must not be considered comparable or best price."""
    offer = {
        "marketplace": "StoreB",
        "price": 500.0,
        "shipping": 0.0,
        "in_stock": False,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
    processed = process_marketplace_offer(offer)
    assert processed["in_stock"] is False
    assert processed["comparable"] is False


def test_price_comparison_rules_stale_price():
    """Old offers must be marked stale and not comparable."""
    stale_time = (datetime.now(timezone.utc) - timedelta(hours=60)).isoformat()
    offer = {
        "marketplace": "StoreC",
        "price": 800.0,
        "shipping": 50.0,
        "in_stock": True,
        "checked_at": stale_time,
    }
    processed = process_marketplace_offer(offer)
    assert processed["stale"] is True
    assert processed["freshness_label"] == "stale"
    assert processed["comparable"] is False


def test_price_comparison_best_price_and_savings():
    now_iso = datetime.now(timezone.utc).isoformat()
    offers = [
        # Low price but out of stock -> CANNOT BE BEST
        {"marketplace": "OOS Store", "price": 10000.0, "shipping": 0.0, "in_stock": False, "checked_at": now_iso},
        # Stale price -> CANNOT BE BEST
        {"marketplace": "Old Store", "price": 12000.0, "shipping": 0.0, "in_stock": True, "checked_at": (datetime.now(timezone.utc) - timedelta(hours=70)).isoformat()},
        # Unknown shipping -> CANNOT BE BEST
        {"marketplace": "Unknown Shipping Store", "price": 13000.0, "shipping": None, "in_stock": True, "checked_at": now_iso},
        # Comparable offer 1: Total = 15000 + 100 = 15100
        {"marketplace": "Store 1", "price": 15000.0, "shipping": 100.0, "in_stock": True, "checked_at": now_iso},
        # Comparable offer 2: Total = 14500 + 50 = 14550 -> BEST OFFER!
        {"marketplace": "Store 2", "price": 14500.0, "shipping": 50.0, "in_stock": True, "checked_at": now_iso},
        # Comparable offer 3: Total = 16000 + 0 = 16000
        {"marketplace": "Store 3", "price": 16000.0, "shipping": 0.0, "in_stock": True, "checked_at": now_iso},
    ]

    result = compare_offers(offers)
    assert result["best_price"] == 14550.0
    assert result["best_marketplace"] == "Store 2"
    # Savings between max comparable (16000) and min comparable (14550) = 1450.0
    assert result["savings"] == 1450.0


def test_url_extractor_flipkart():
    url = "https://www.flipkart.com/apple-iphone-15-blue-128-gb/p/itm21c43d7122137?pid=MOBGTAGPYYZZHGZ9"
    res = extract_product_from_url(url)
    assert res["marketplace"] == "Flipkart"
    assert res["product_id"] == "MOBGTAGPYYZZHGZ9"
    assert "apple iphone 15 blue 128 gb" in res["extracted_query"].lower()


def test_url_extractor_amazon():
    url = "https://www.amazon.in/Apple-iPhone-15-128-GB/dp/B0CHX1W1XY/"
    res = extract_product_from_url(url)
    assert res["marketplace"] == "Amazon"
    assert res["product_id"] == "B0CHX1W1XY"
    assert "apple iphone 15 128 gb" in res["extracted_query"].lower()
