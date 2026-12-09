from unittest.mock import patch

from backend.app.search import search_products
from backend.app.services.multi_market import multi_market_service
from backend.app.services.product_matcher import match_products
from backend.app.services.rapid_amazon import rapid_amazon_service
from backend.app.services.search_cache import (
    adapter_result_cache,
    marketplace_circuit_breaker,
    search_response_cache,
)
from backend.app.services.storage import storage_service


def _clear_state():
    search_response_cache.clear()
    adapter_result_cache.clear()
    marketplace_circuit_breaker.reset()


def _live_offer_item(pid: str, title: str, variant: str, marketplace: str, price: float, brand: str = "Apple"):
    return {
        "id": pid,
        "title": title,
        "brand": brand,
        "model": title,
        "variant": variant,
        "image": None,
        "offers": [
            {
                "marketplace": marketplace,
                "price": price,
                "original_price": None,
                "shipping": 0.0,
                "in_stock": True,
                "url": f"https://example.com/{pid}",
                "checked_at": "2026-12-07T12:00:00+00:00",
                "is_live": True,
            }
        ],
        "is_live": True,
    }


def test_iphone_16_variants_and_cover_stay_distinct():
    ip16_128 = {
        "brand": "Apple",
        "title": "Apple iPhone 16 (128GB) - Black",
        "model": "iPhone 16",
        "variant": "128GB / Black",
    }
    ip16_256 = {
        "brand": "Apple",
        "title": "Apple iPhone 16 (256GB) - Black",
        "model": "iPhone 16",
        "variant": "256GB / Black",
    }
    ip16_128_blue = {
        "brand": "Apple",
        "title": "Apple iPhone 16 (128GB) - Blue",
        "model": "iPhone 16",
        "variant": "128GB / Blue",
    }
    ip16_pro_128 = {
        "brand": "Apple",
        "title": "Apple iPhone 16 Pro (128GB) - Black",
        "model": "iPhone 16 Pro",
        "variant": "128GB / Black",
    }
    ip16_cover = {
        "brand": "Spigen",
        "title": "Spigen Silicone Back Cover Case for iPhone 16 - Black",
        "model": "iPhone 16 Cover",
        "variant": "Black",
    }

    cls1, s1, _ = match_products(ip16_128, ip16_256)
    assert cls1 == "not_a_match" and s1 == 0.0

    cls2, s2, _ = match_products(ip16_128, ip16_128_blue)
    assert cls2 == "not_a_match" and s2 == 0.0

    cls3, s3, _ = match_products(ip16_128, ip16_pro_128)
    assert cls3 == "not_a_match" and s3 == 0.0

    cls4, s4, _ = match_products(ip16_128, ip16_cover)
    assert cls4 == "not_a_match" and s4 == 0.0


def test_same_iphone_16_variant_merges_across_stores_while_others_stay_separate():
    _clear_state()

    amz_items = [
        _live_offer_item("amz_128_blk", "Apple iPhone 16 (128GB) - Black", "128GB / Black", "Amazon", 74900.0),
        _live_offer_item("amz_256_blk", "Apple iPhone 16 (256GB) - Black", "256GB / Black", "Amazon", 84900.0),
        _live_offer_item("amz_cov", "Back Cover Case for iPhone 16 - Black", "Black", "Amazon", 599.0, brand="Spigen"),
    ]
    mkt_items = [
        _live_offer_item("mkt_128_blk", "Apple iPhone 16 128GB Black", "128GB / Black", "Flipkart", 73900.0),
    ]

    with (
        patch.object(rapid_amazon_service, "enabled", True),
        patch.object(multi_market_service, "enabled", True),
        patch.object(rapid_amazon_service, "search", return_value=amz_items),
        patch.object(multi_market_service, "search", return_value=mkt_items),
        patch.object(storage_service, "get_all_products", return_value=[]),
        patch.object(storage_service, "save_products_batch"),
    ):
        res = search_products("iPhone 16")
        assert res["count"] == 2  # 128GB (merged) + 256GB (separate); Cover excluded
        by_variant = {r["variant"]: r for r in res["results"]}
        assert "128GB / Black" in by_variant
        assert "256GB / Black" in by_variant

        stores_128 = {o["marketplace"] for o in by_variant["128GB / Black"]["offers"]}
        assert stores_128 == {"Amazon", "Flipkart"}
        assert by_variant["128GB / Black"]["best_price"] == 73900.0
        assert len(by_variant["256GB / Black"]["offers"]) == 1
