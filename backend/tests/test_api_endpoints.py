import pytest
import base64
from fastapi import HTTPException
from backend.app.main import (
    home,
    health,
    get_marketplace_status,
    search,
    compare,
    get_history,
    search_by_url,
)
from backend.app.models import UrlSearchRequest


def test_home_endpoint():
    data = home()
    assert data["status"] == "running"
    assert data["version"] == "2.0.0"


def test_health_endpoint():
    data = health()
    assert data["status"] == "healthy"
    assert "storage" in data
    assert data["storage"]["connected"] is True


def test_marketplace_status_endpoint():
    data = get_marketplace_status()
    assert "marketplaces" in data
    names = [m["name"] for m in data["marketplaces"]]
    assert "Flipkart Affiliate API" in names
    assert any("Amazon" in n for n in names)


def test_search_endpoint():
    data = search(q="nova")
    assert data["query"] == "nova"
    assert data["count"] > 0
    assert len(data["results"]) > 0

    first_item = data["results"][0]
    assert "best_price" in first_item
    assert "offers" in first_item
    assert "is_sample_data" in data


def test_search_variant_filtering():
    data_128 = search(q="Nova X5 128GB")
    for item in data_128["results"]:
        assert "256gb" not in item["variant"].lower()


def test_compare_endpoint_success():
    data = compare(product_id="p1")
    assert data["id"] == "p1"
    assert data["best_price"] is not None
    assert len(data["offers"]) > 0
    for offer in data["offers"]:
        assert "shipping_known" in offer
        assert "comparable" in offer
        assert "freshness_label" in offer


def test_compare_endpoint_not_found():
    with pytest.raises(HTTPException) as exc_info:
        compare(product_id="non_existent_id")
    assert exc_info.value.status_code == 404


def test_history_endpoint():
    data = get_history(product_id="p1")
    assert data["product_id"] == "p1"
    assert "history" in data
    assert len(data["history"]) > 0


def test_url_search_endpoint():
    payload = UrlSearchRequest(
        url="https://www.flipkart.com/nova-x5-smartphone-8gb-128gb/p/itm123?pid=MOBNOVA128"
    )
    data = search_by_url(payload)
    assert data["detected_marketplace"] == "Flipkart"
    assert data["search_result"] is not None
    assert data["search_result"]["count"] > 0
