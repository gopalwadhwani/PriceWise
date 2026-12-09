from backend.app.services.product_classifier import build_verified_description
from backend.app.services.rapid_amazon import rapid_amazon_service
from backend.app.services.multi_market import multi_market_service


def test_cover_rejects_mismatched_smartphone_description():
    desc = build_verified_description(
        title="Spigen Rugged Armor Back Cover Case for iPhone 16",
        raw_description="Apple iPhone 16 features Super Retina XDR display, A18 Bionic chip, and 48MP fusion camera.",
        brand="Spigen",
        price=1299.0,
    )
    assert "super retina" not in desc.lower()
    assert "a18" not in desc.lower()
    assert "smartphone" not in desc.lower()
    assert "cover" in desc.lower() or "case" in desc.lower()


def test_uses_actual_marketplace_description_when_consistent():
    raw = "Slim shockproof matte back cover with raised camera lip and MagSafe ring compatibility."
    desc = build_verified_description(
        title="Ringke Onyx MagSafe Back Cover Case for iPhone 16",
        raw_description=raw,
        brand="Ringke",
        price=1199.0,
    )
    assert desc == raw


def test_never_invents_specs_for_minimal_product_and_uses_neutral_fallback():
    desc = build_verified_description(
        title="Generic USB Gadget X",
        raw_description=None,
        brand="Marketplace",
        specs={"brand": None, "ram": None, "storage": None, "color": None},
    )
    assert "gb" not in desc.lower()
    assert "camera" not in desc.lower()
    assert "verified marketplace" in desc.lower()


def test_rapid_amazon_and_multi_market_extract_verified_descriptions():
    amz_parsed = rapid_amazon_service._parse_response(
        {
            "data": {
                "products": [
                    {
                        "asin": "B0TESTDESC1",
                        "product_title": "Apple iPhone 16 (128GB) - Ultramarine",
                        "product_price": "₹74,900",
                        "about_product": ["6.1-inch Super Retina XDR display", "A18 chip and 48MP Fusion camera"],
                    }
                ]
            }
        },
        max_results=5,
    )
    assert len(amz_parsed) == 1
    assert amz_parsed[0]["is_accessory"] is False
    assert "Super Retina XDR display" in amz_parsed[0]["description"]

    mkt_parsed = multi_market_service._parse_response(
        {
            "data": {
                "products": [
                    {
                        "product_id": "mkt_desc_1",
                        "product_title": "Tempered Glass Screen Protector for iPhone 16",
                        "price": "₹399",
                        "store_name": "Flipkart",
                        "product_attributes": {"Hardness": "9H", "Compatibility": "iPhone 16"},
                    }
                ]
            }
        },
        max_results=5,
    )
    assert len(mkt_parsed) == 1
    assert mkt_parsed[0]["is_accessory"] is True
    assert "9H" in mkt_parsed[0]["description"]
