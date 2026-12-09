import concurrent.futures
import time
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.search import search_products
from backend.app.services.multi_market import multi_market_service
from backend.app.services.rapid_amazon import rapid_amazon_service
from backend.app.services.search_cache import (
    adapter_result_cache,
    marketplace_circuit_breaker,
    search_response_cache,
)
from backend.app.services.storage import storage_service


def _clear_search_state():
    search_response_cache.clear()
    adapter_result_cache.clear()
    marketplace_circuit_breaker.reset()


def _make_item(item_id: str, marketplace: str, price: float):
    return {
        "id": item_id,
        "title": "SpeedTest Phone X9 128GB",
        "brand": "SpeedTest",
        "model": "SpeedTest Phone X9",
        "variant": "128GB",
        "image": None,
        "offers": [
            {
                "marketplace": marketplace,
                "price": price,
                "original_price": price + 2000,
                "shipping": 0.0,
                "in_stock": True,
                "url": f"https://example.com/{item_id}",
                "checked_at": "2026-12-03T12:00:00+00:00",
                "is_live": True,
            }
        ],
        "is_live": True,
    }


def test_concurrent_execution_and_caching():
    _clear_search_state()
    amz_calls = 0
    mkt_calls = 0

    def fake_amz(*args, **kwargs):
        nonlocal amz_calls
        amz_calls += 1
        time.sleep(0.35)
        return [_make_item("amz_speed_1", "Amazon", 19999.0)]

    def fake_mkt(*args, **kwargs):
        nonlocal mkt_calls
        mkt_calls += 1
        time.sleep(0.35)
        return [_make_item("mkt_speed_1", "Flipkart", 19499.0)]

    with (
        patch.object(rapid_amazon_service, "enabled", True),
        patch.object(multi_market_service, "enabled", True),
        patch.object(rapid_amazon_service, "search", side_effect=fake_amz),
        patch.object(multi_market_service, "search", side_effect=fake_mkt),
        patch.object(storage_service, "_save_local_file"),
    ):
        t0 = time.perf_counter()
        res1 = search_products("SpeedTest Phone X9 128GB")
        t1 = time.perf_counter()

        # Concurrent: both slept 0.35s, total should be well below sequential 0.70s
        assert (t1 - t0) < 0.60
        assert res1["cached"] is False
        assert res1["count"] >= 1
        assert amz_calls == 1
        assert mkt_calls == 1

        # Repeat search should hit TTL cache cleanly without touching APIs
        t2 = time.perf_counter()
        res2 = search_products("  speedtest phone x9 128gb ")
        t3 = time.perf_counter()
        assert res2["cached"] is True
        assert (t3 - t2) < 0.05
        assert amz_calls == 1
        assert mkt_calls == 1


def test_inflight_deduplication():
    _clear_search_state()
    calls = 0

    def slow_amz(*args, **kwargs):
        nonlocal calls
        calls += 1
        time.sleep(0.3)
        return [_make_item("amz_dedup_1", "Amazon", 25000.0)]

    with (
        patch.object(rapid_amazon_service, "enabled", True),
        patch.object(multi_market_service, "enabled", False),
        patch.object(rapid_amazon_service, "search", side_effect=slow_amz),
        patch.object(storage_service, "_save_local_file"),
    ):
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            futs = [
                pool.submit(search_products, "SpeedTest Phone X9"),
                pool.submit(search_products, "speedtest phone x9"),
                pool.submit(search_products, "  SpeedTest   Phone X9 "),
            ]
            results = [f.result() for f in futs]

        assert calls == 1
        assert all(r["count"] >= 1 for r in results)


def test_straggler_grace_does_not_block_on_slow_marketplace():
    _clear_search_state()

    def fast_amz(*args, **kwargs):
        time.sleep(0.05)
        return [_make_item("amz_fast_1", "Amazon", 29999.0)]

    def very_slow_mkt(*args, **kwargs):
        time.sleep(2.5)
        return [_make_item("mkt_slow_1", "Flipkart", 28999.0)]

    with (
        patch("backend.app.search._STRAGGLER_GRACE_SECONDS", 0.25),
        patch("backend.app.search._HARD_DEADLINE_SECONDS", 1.5),
        patch.object(rapid_amazon_service, "enabled", True),
        patch.object(multi_market_service, "enabled", True),
        patch.object(rapid_amazon_service, "search", side_effect=fast_amz),
        patch.object(multi_market_service, "search", side_effect=very_slow_mkt),
        patch.object(storage_service, "_save_local_file"),
    ):
        t0 = time.perf_counter()
        res = search_products("SpeedTest Phone X9")
        elapsed = time.perf_counter() - t0

        assert elapsed < 0.8
        assert res["partial"] is True
        assert "Indian Retailers (Live)" in res["pending_marketplaces"]
        assert res["count"] >= 1


def test_circuit_breaker_skips_rate_limited_adapter():
    _clear_search_state()
    marketplace_circuit_breaker.record_rate_limit("rapid_amazon", cooldown_seconds=60.0)

    def should_not_run(*args, **kwargs):
        raise AssertionError("Rate-limited adapter should have been skipped by circuit breaker")

    with (
        patch.object(rapid_amazon_service, "enabled", True),
        patch.object(multi_market_service, "enabled", False),
        patch.object(rapid_amazon_service, "search", side_effect=should_not_run),
        patch.object(storage_service, "_save_local_file"),
    ):
        res = search_products("nova")
        assert res["count"] > 0


def test_streaming_search_endpoint_emits_partial_and_complete():
    _clear_search_state()

    def fast_amz(*args, **kwargs):
        time.sleep(0.05)
        return [_make_item("amz_stream_1", "Amazon", 31999.0)]

    def slower_mkt(*args, **kwargs):
        time.sleep(0.25)
        return [_make_item("mkt_stream_1", "Flipkart", 30999.0)]

    with (
        patch.object(rapid_amazon_service, "enabled", True),
        patch.object(multi_market_service, "enabled", True),
        patch.object(rapid_amazon_service, "search", side_effect=fast_amz),
        patch.object(multi_market_service, "search", side_effect=slower_mkt),
        patch.object(storage_service, "_save_local_file"),
    ):
        client = TestClient(app)
        with client.stream("GET", "/api/search/stream?q=SpeedTest+Phone+X9") as resp:
            assert resp.status_code == 200
            body = "".join(resp.iter_text())

        assert "event: partial" in body
        assert "event: complete" in body
