from unittest.mock import patch

from backend.app.search import search_products
from backend.app.services.multi_market import multi_market_service
from backend.app.services.product_classifier import classify_product, detect_query_intent
from backend.app.services.product_matcher import score_search_relevance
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


def _item(pid: str, title: str, price: float, marketplace: str = "Amazon", brand: str = "Marketplace"):
    return {
        "id": pid,
        "title": title,
        "brand": brand,
        "model": title,
        "variant": "Standard",
        "image": None,
        "offers": [
            {
                "marketplace": marketplace,
                "price": price,
                "original_price": None,
                "shipping": 0.0,
                "in_stock": True,
                "url": f"https://example.com/{pid}",
                "checked_at": "2026-12-05T12:00:00+00:00",
                "is_live": True,
            }
        ],
        "is_live": True,
    }


def test_classifier_distinguishes_bundled_cover_in_box_from_actual_cover():
    phone = classify_product(
        "Lava Bold N4 Lite (Empire Gold, 3GB RAM, 32GB Storage) | 5000 mAh Battery | Charger & Phone-Cover in Box",
        price=8299.0,
    )
    assert phone["category"] == "smartphone"
    assert phone["is_accessory"] is False

    cover = classify_product(
        "Spigen Rugged Armor Back Cover Case Compatible with iPhone 16 (Matte Black)",
        price=1299.0,
    )
    assert cover["category"] == "accessory"
    assert cover["is_accessory"] is True
    assert cover["accessory_type"] == "case_cover"

    oled_part = classify_product(
        "Compatible with iPhone 15 - Original-Quality OLED Screen with Touch Digitizer",
        price=12999.0,
    )
    assert oled_part["is_accessory"] is True
    assert oled_part["accessory_type"] == "replacement_part"


def test_search_iphone_excludes_covers_and_screen_protectors():
    _clear_state()
    mock_catalog = [
        _item("p_ip16", "Apple iPhone 16 (128GB) - Ultramarine", 74900.0, brand="Apple"),
        _item("p_ip15", "Apple iPhone 15 (128GB) - Black", 59900.0, brand="Apple"),
        _item("p_cov16", "Spigen Liquid Air Back Cover Case for iPhone 16", 1199.0, brand="Spigen"),
        _item("p_glass", "Tempered Glass Screen Protector for iPhone 16", 399.0),
        _item("p_oled", "Compatible with iPhone 15 OLED Screen with Touch Digitizer", 12999.0),
    ]

    with (
        patch.object(rapid_amazon_service, "enabled", False),
        patch.object(multi_market_service, "enabled", False),
        patch.object(storage_service, "get_all_products", return_value=mock_catalog),
    ):
        res = search_products("iPhone")
        titles = [r["title"] for r in res["results"]]
        assert "Apple iPhone 16 (128GB) - Ultramarine" in titles
        assert "Apple iPhone 15 (128GB) - Black" in titles
        assert all("Cover" not in t and "Protector" not in t and "Digitizer" not in t for t in titles)


def test_search_iphone_16_cover_prioritizes_compatible_covers():
    _clear_state()
    mock_catalog = [
        _item("p_ip16", "Apple iPhone 16 (128GB) - Black", 74900.0, brand="Apple"),
        _item("p_cov16", "Spigen MagSafe Back Cover Case for iPhone 16", 1499.0, brand="Spigen"),
        _item("p_cov15", "Silicone Back Cover Case for iPhone 15", 799.0),
        _item("p_chrg", "20W USB-C Fast Charger for iPhone 16", 1599.0),
    ]

    with (
        patch.object(rapid_amazon_service, "enabled", False),
        patch.object(multi_market_service, "enabled", False),
        patch.object(storage_service, "get_all_products", return_value=mock_catalog),
    ):
        res = search_products("iPhone 16 cover")
        assert res["query_intent"] == "accessory"
        titles = [r["title"] for r in res["results"]]
        assert titles == ["Spigen MagSafe Back Cover Case for iPhone 16"]


def test_search_gaming_laptop_returns_multi_brand_gaming_laptops():
    _clear_state()
    mock_catalog = [
        _item("l_rog", "ASUS ROG Strix G16 Intel Core i7 RTX 4060 16GB/1TB", 134990.0, brand="Asus"),
        _item("l_victus", "HP Victus AMD Ryzen 7 RTX 4050 16GB/512GB 144Hz", 84990.0, brand="HP"),
        _item("l_pad", "Cosmic Byte Cooling Pad Stand for Gaming Laptop", 1499.0),
        _item("l_office", "Lenovo IdeaPad Slim 3 Intel Core i3 8GB/512GB Laptop", 36990.0, brand="Lenovo"),
    ]

    with (
        patch.object(rapid_amazon_service, "enabled", False),
        patch.object(multi_market_service, "enabled", False),
        patch.object(storage_service, "get_all_products", return_value=mock_catalog),
    ):
        res = search_products("Gaming Laptop")
        assert res["query_intent"] == "gaming_laptop"
        titles = [r["title"] for r in res["results"]]
        assert "ASUS ROG Strix G16 Intel Core i7 RTX 4060 16GB/1TB" in titles
        assert "HP Victus AMD Ryzen 7 RTX 4050 16GB/512GB 144Hz" in titles
        assert all("Cooling Pad" not in t for t in titles)
        assert all("IdeaPad Slim 3" not in t for t in titles)


def test_cross_generation_iphone_mismatch_excluded():
    cls, score, _ = score_search_relevance(
        "iPhone 15",
        _item("amz_17e", "Apple iPhone 17e 256 GB Black", 74990.0, brand="Apple"),
        query_intent=detect_query_intent("iPhone 15"),
    )
    assert cls == "not_a_match"
    assert score == 0.0


def test_pagination_slices_without_fake_products():
    _clear_state()
    mock_catalog = [
        _item(f"ip_{i}", f"Apple iPhone 16 {128 if i % 2 == 0 else 256}GB Edition {i}", 74900.0 + i, brand="Apple")
        for i in range(15)
    ]

    with (
        patch.object(rapid_amazon_service, "enabled", False),
        patch.object(multi_market_service, "enabled", False),
        patch.object(storage_service, "get_all_products", return_value=mock_catalog),
    ):
        p1 = search_products("iPhone 16", page=1, page_size=10)
        p2 = search_products("iPhone 16", page=2, page_size=10)

        assert p1["count"] == 10
        assert p1["total_count"] == 15
        assert p1["has_more"] is True

        assert p2["count"] == 5
        assert p2["has_more"] is False
        assert len({r["id"] for r in p1["results"]} & {r["id"] for r in p2["results"]}) == 0


def test_generic_category_search_does_not_leak_unrelated_categories():
    _clear_state()
    mock_catalog = [
        _item("p_ip16", "Apple iPhone 16 (128GB)", 74900.0, brand="Apple"),
        _item("p_lap", "Zenith 15 Laptop", 52999.0, brand="Zenith"),
        _item("p_buds", "Aero Buds Pro Earbuds", 2299.0, brand="Aero"),
    ]

    with (
        patch.object(rapid_amazon_service, "enabled", False),
        patch.object(multi_market_service, "enabled", False),
        patch.object(storage_service, "get_all_products", return_value=mock_catalog),
    ):
        phone_res = search_products("phone")
        assert [r["title"] for r in phone_res["results"]] == ["Apple iPhone 16 (128GB)"]

        watch_res = search_products("watch")
        assert watch_res["count"] == 0

        laptop_res = search_products("laptop")
        assert [r["title"] for r in laptop_res["results"]] == ["Zenith 15 Laptop"]


def test_rate_limited_marketplaces_surface_status_notice():
    _clear_state()
    marketplace_circuit_breaker.record_rate_limit("rapid_amazon", cooldown_seconds=60.0)
    marketplace_circuit_breaker.record_rate_limit("multi_market", cooldown_seconds=60.0)

    with (
        patch.object(rapid_amazon_service, "enabled", True),
        patch.object(multi_market_service, "enabled", True),
        patch.object(storage_service, "get_all_products", return_value=[]),
    ):
        res = search_products("shoes")
        assert res["count"] == 0
        assert res["status_notice"] is not None
        assert "429" in res["status_notice"]

