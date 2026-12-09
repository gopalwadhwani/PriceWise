import asyncio
import concurrent.futures
import json
import logging
import time
from datetime import datetime, timezone
from typing import AsyncGenerator, Callable, List, Dict, Any, Optional, Tuple

from .services.flipkart import flipkart_service
from .services.amazon import amazon_service
from .services.rapid_amazon import rapid_amazon_service
from .services.multi_market import multi_market_service
from .services.product_matcher import (
    match_products,
    extract_specs,
    score_search_relevance,
)
from .services.product_classifier import (
    classify_product,
    detect_query_intent,
    infer_brand,
    build_verified_description,
)
from .services.price_comparison import compare_offers
from .services.storage import storage_service
from .services.email_notifier import email_notifier
from .services.search_cache import (
    adapter_result_cache,
    marketplace_circuit_breaker,
    normalize_query,
    search_inflight,
    search_response_cache,
)

logger = logging.getLogger("pricewise.search")

# Shared thread pool so concurrent marketplace requests avoid thread-creation overhead
_SEARCH_EXECUTOR = concurrent.futures.ThreadPoolExecutor(
    max_workers=8, thread_name_prefix="pricewise-mkt"
)

_HARD_DEADLINE_SECONDS = 12.0
_STRAGGLER_GRACE_SECONDS = 3.0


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


def _get_enabled_adapters(clean_q: str, page: int = 1) -> List[Tuple[str, str, Callable[[], List[Dict[str, Any]]]]]:
    """Return enabled live marketplace adapter jobs as (display_name, cache_key, fn)."""
    adapters: List[Tuple[str, str, Callable[[], List[Dict[str, Any]]]]] = []

    if flipkart_service.enabled:
        adapters.append((
            "Flipkart",
            "flipkart",
            lambda: flipkart_service.search(clean_q, max_results=16),
        ))

    if amazon_service.enabled:
        adapters.append((
            "Amazon",
            "amazon_pa",
            lambda: amazon_service.search(clean_q, max_results=10),
        ))
    elif rapid_amazon_service.enabled:
        adapters.append((
            "Amazon India (Live)",
            "rapid_amazon",
            lambda p=page: rapid_amazon_service.search(clean_q, max_results=16, page=p),
        ))

    if multi_market_service.enabled:
        adapters.append((
            "Indian Retailers (Live)",
            "multi_market",
            lambda p=page: multi_market_service.search(clean_q, max_results=16, page=p),
        ))

    return adapters


def _resolve_verified_metadata(
    prod: Dict[str, Any],
    best_price: Optional[float],
    prod_specs: Dict[str, Optional[str]],
) -> Tuple[str, Dict[str, Any], str]:
    """Resolve consistent brand, category/accessory classification, and verified description."""
    title = prod.get("title", "")
    variant = prod.get("variant", "Standard")
    prod_class = classify_product(
        title,
        variant=variant,
        category_hint=str(prod.get("category", "")),
        price=best_price,
    )

    resolved_brand = prod.get("brand", "General")
    if resolved_brand.lower() in ("amazon", "flipkart", "product", "marketplace", "general", ""):
        inferred_b = infer_brand(title)
        if inferred_b:
            resolved_brand = inferred_b.capitalize()

    verified_desc = build_verified_description(
        title=title,
        raw_description=prod.get("description"),
        variant=variant,
        brand=resolved_brand,
        specs=prod_specs,
        price=best_price,
        category_hint=prod_class["category"],
    )
    return resolved_brand, prod_class, verified_desc


def _build_status_notice(
    adapters: List[Tuple[str, str, Callable[[], List[Dict[str, Any]]]]],
    has_live_offers: bool,
) -> Optional[str]:
    if has_live_offers:
        return None
    open_reasons = marketplace_circuit_breaker.get_open_reasons()
    adapter_keys = {k for _, k, _ in adapters}
    active_reasons = [reason for key, reason in open_reasons.items() if key in adapter_keys]
    if "rate_limited" in active_reasons:
        return (
            "Live marketplace search quota reached (RapidAPI 429). "
            "Showing cached catalog matches only — refresh RAPIDAPI_KEY or wait for quota reset for all live products."
        )
    if "auth_failed" in active_reasons:
        return (
            "Live marketplace API authentication failed. "
            "Showing cached catalog matches only — verify RAPIDAPI_KEY configuration."
        )
    if "temporarily_unavailable" in active_reasons:
        return "Live marketplace APIs are temporarily unreachable. Showing cached catalog matches."
    return None


def _build_search_results(
    clean_q: str,
    live_items: List[Dict[str, Any]],
    catalog_products: List[Dict[str, Any]],
    marketplaces_queried: List[str],
    persist_new: bool = True,
    page: int = 1,
    page_size: int = 12,
    raw_live_counts: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:
    """
    Merge catalog + live items, match variants, filter & rank by search relevance,
    compute comparable pricing, paginate cleanly, and persist newly discovered live products.
    """
    query_intent = detect_query_intent(clean_q)

    has_live_offers = len(live_items) > 0
    # On page 1 merge catalog + live; on page > 1 slice catalog only when no live offers arrived
    candidate_products = [dict(p) for p in catalog_products] if (page == 1 or not has_live_offers) else []
    existing_ids = {p.get("id") for p in catalog_products if p.get("id")}

    for live_item in live_items:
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
            resolved_brand = specs.get("brand") or infer_brand(live_item["title"]) or live_item.get("brand") or "Marketplace"
            prod_class = classify_product(live_item["title"], variant=live_item.get("variant", ""))
            new_prod = {
                "id": live_item["id"],
                "title": live_item["title"],
                "brand": resolved_brand.capitalize(),
                "model": specs.get("model") or live_item["title"],
                "variant": live_item.get("variant", "Standard"),
                "category": live_item.get("category") or prod_class["category"],
                "is_accessory": live_item.get("is_accessory", prod_class["is_accessory"]),
                "description": live_item.get("description"),
                "image": live_item.get("image"),
                "offers": live_item.get("offers", []),
                "is_live": True,
            }
            candidate_products.append(new_prod)

    now_iso = datetime.now(timezone.utc).isoformat()
    all_matched_results = []
    new_live_to_persist: List[Dict[str, Any]] = []

    for prod in candidate_products:
        classification, score, _reason = score_search_relevance(
            clean_q, prod, query_intent=query_intent
        )

        if classification == "not_a_match":
            continue

        comp_result = compare_offers(prod.get("offers", []), is_live=prod.get("is_live", False))
        prod_specs = extract_specs(f"{prod.get('title', '')} {prod.get('variant', '')}")
        resolved_brand, prod_class, verified_desc = _resolve_verified_metadata(
            prod, comp_result["best_price"], prod_specs
        )

        if persist_new and prod.get("is_live") and prod["id"] not in existing_ids:
            new_live_to_persist.append({**prod, "description": verified_desc, "brand": resolved_brand})
            existing_ids.add(prod["id"])

        all_matched_results.append({
            "id": prod["id"],
            "title": prod["title"],
            "brand": resolved_brand,
            "model": prod.get("model", prod["title"]),
            "variant": prod.get("variant", "Standard"),
            "category": prod_class["category"],
            "is_accessory": prod_class["is_accessory"],
            "description": verified_desc,
            "image": prod.get("image"),
            "match": classification,
            "confidence": score,
            "best_price": comp_result["best_price"],
            "best_marketplace": comp_result["best_marketplace"],
            "savings": comp_result["savings"],
            "offers": comp_result["offers"],
            "is_sample_data": not any(o.get("is_live", False) for o in comp_result["offers"]),
            "specs": prod_specs,
            "last_checked": now_iso,
        })

    if new_live_to_persist:
        storage_service.save_products_batch(new_live_to_persist, background_persist=True)

    # Sort results by match precision, relevance confidence, live/price availability, and savings
    all_matched_results.sort(
        key=lambda r: (
            1 if r["match"] == "exact" else 0,
            r["confidence"],
            0 if r["is_sample_data"] else 1,
            r["best_price"] is not None,
            len(r["offers"]),
            -(r["savings"] or 0),
        ),
        reverse=True,
    )

    total_count = len(all_matched_results)
    if page == 1:
        paged_results = all_matched_results[:page_size]
        has_local_more = total_count > page_size
    elif not has_live_offers:
        start_idx = (page - 1) * page_size
        paged_results = all_matched_results[start_idx:start_idx + page_size]
        has_local_more = total_count > (start_idx + page_size)
    else:
        paged_results = all_matched_results[:page_size]
        has_local_more = total_count > page_size

    # If live adapters returned substantial items on this page, upstream page + 1 may have more
    has_upstream_more = bool(
        page < 3
        and raw_live_counts
        and any(cnt >= 8 for cnt in raw_live_counts.values())
    )

    return {
        "query": clean_q,
        "count": len(paged_results),
        "total_count": total_count,
        "page": page,
        "page_size": page_size,
        "has_more": has_local_more or has_upstream_more,
        "query_intent": query_intent["target_category"],
        "results": paged_results,
        "is_sample_data": not has_live_offers,
        "marketplaces_queried": marketplaces_queried,
    }


def _execute_concurrent_search(clean_q: str, norm_q: str, page: int = 1, page_size: int = 12) -> Dict[str, Any]:
    start_time = time.perf_counter()
    catalog_products = storage_service.get_all_products()

    marketplaces_queried = ["PriceWise Catalog"]
    live_items: List[Dict[str, Any]] = []
    raw_live_counts: Dict[str, int] = {}
    any_live_from_adapter = False
    had_cooldown_skip = False

    adapters = _get_enabled_adapters(clean_q, page=page)
    future_to_meta: Dict[concurrent.futures.Future, Tuple[str, str]] = {}

    for display_name, adapter_key, fn in adapters:
        cache_key = f"{adapter_key}:{norm_q}:p{page}"
        cached_adapter_items = adapter_result_cache.get(cache_key)
        if cached_adapter_items is not None:
            marketplaces_queried.append(display_name)
            live_items.extend(cached_adapter_items)
            raw_live_counts[adapter_key] = len(cached_adapter_items)
            if cached_adapter_items:
                any_live_from_adapter = True
            continue

        is_open, _reason = marketplace_circuit_breaker.is_open(adapter_key)
        if is_open:
            had_cooldown_skip = True
            continue

        marketplaces_queried.append(display_name)
        fut = _SEARCH_EXECUTOR.submit(fn)
        future_to_meta[fut] = (display_name, adapter_key)

    pending = set(future_to_meta.keys())
    hard_deadline = time.monotonic() + _HARD_DEADLINE_SECONDS
    straggler_deadline: Optional[float] = None
    if any_live_from_adapter:
        straggler_deadline = time.monotonic() + _STRAGGLER_GRACE_SECONDS

    while pending:
        now = time.monotonic()
        effective_deadline = min(hard_deadline, straggler_deadline) if straggler_deadline else hard_deadline
        remaining = effective_deadline - now
        if remaining <= 0:
            break

        done, pending = concurrent.futures.wait(
            pending,
            timeout=remaining,
            return_when=concurrent.futures.FIRST_COMPLETED,
        )

        for fut in done:
            display_name, adapter_key = future_to_meta[fut]
            try:
                items = fut.result() or []
            except Exception as exc:
                logger.warning(f"Marketplace adapter '{display_name}' failed: {exc}")
                items = []

            raw_live_counts[adapter_key] = len(items)
            if items:
                any_live_from_adapter = True
                adapter_result_cache.set(f"{adapter_key}:{norm_q}:p{page}", items, ttl=300.0)
                live_items.extend(items)
                if straggler_deadline is None:
                    straggler_deadline = time.monotonic() + _STRAGGLER_GRACE_SECONDS

    pending_marketplaces: List[str] = []
    search_cache_key = f"{norm_q}:p{page}:{page_size}"
    if pending:
        # Let slow adapters populate the adapter cache in the background without blocking this response
        for fut in pending:
            display_name, adapter_key = future_to_meta[fut]
            pending_marketplaces.append(display_name)

            def _on_late_finish(
                done_fut: concurrent.futures.Future,
                a_key: str = adapter_key,
                n_q: str = norm_q,
                pg: int = page,
                s_key: str = search_cache_key,
            ):
                try:
                    late_items = done_fut.result() or []
                    if late_items:
                        adapter_result_cache.set(f"{a_key}:{n_q}:p{pg}", late_items, ttl=300.0)
                        search_response_cache.delete(s_key)
                        existing = {p.get("id") for p in storage_service.get_all_products() if p.get("id")}
                        to_save = [it for it in late_items if it.get("id") and it["id"] not in existing]
                        if to_save:
                            storage_service.save_products_batch(to_save, background_persist=True)
                except Exception:
                    pass

            fut.add_done_callback(_on_late_finish)

    response = _build_search_results(
        clean_q=clean_q,
        live_items=live_items,
        catalog_products=catalog_products,
        marketplaces_queried=marketplaces_queried,
        persist_new=True,
        page=page,
        page_size=page_size,
        raw_live_counts=raw_live_counts,
    )

    elapsed_ms = round((time.perf_counter() - start_time) * 1000.0, 1)
    is_partial = len(pending_marketplaces) > 0
    response["duration_ms"] = elapsed_ms
    response["cached"] = False
    response["partial"] = is_partial
    response["pending_marketplaces"] = pending_marketplaces
    response["status_notice"] = _build_status_notice(adapters, not response["is_sample_data"])

    if not is_partial:
        ttl = 30.0 if had_cooldown_skip else 180.0
        search_response_cache.set(search_cache_key, response, ttl=ttl)

    return response


def search_products(q: str, page: int = 1, page_size: int = 12) -> Dict[str, Any]:
    """
    Search products concurrently across enabled marketplaces and PriceWise Catalog,
    with TTL caching, singleflight deduplication, circuit breakers, and straggler bounds.
    """
    t0 = time.perf_counter()
    clean_q = q.strip()
    norm_q = normalize_query(clean_q)
    safe_page = max(1, page)
    safe_size = max(1, min(40, page_size))
    cache_key = f"{norm_q}:p{safe_page}:{safe_size}"

    cached_result = search_response_cache.get(cache_key)
    if cached_result is not None:
        cached_result["cached"] = True
        cached_result["duration_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
        return cached_result

    return search_inflight.run_once(
        cache_key,
        lambda: _execute_concurrent_search(clean_q, norm_q, page=safe_page, page_size=safe_size),
    )


async def stream_search_products(q: str, page: int = 1, page_size: int = 12) -> AsyncGenerator[str, None]:
    """
    Progressive SSE stream generator:
    1. Immediately sends cached results or local catalog matches (0-10ms).
    2. Runs independent marketplace APIs concurrently.
    3. Streams updated results immediately as each marketplace finishes.
    """
    def _sse(event_name: str, payload: Dict[str, Any]) -> str:
        return f"event: {event_name}\ndata: {json.dumps(payload)}\n\n"

    start_time = time.perf_counter()
    clean_q = q.strip()
    norm_q = normalize_query(clean_q)
    safe_page = max(1, page)
    safe_size = max(1, min(40, page_size))
    search_cache_key = f"{norm_q}:p{safe_page}:{safe_size}"

    # Fast cache hit
    cached_result = search_response_cache.get(search_cache_key)
    if cached_result is not None:
        cached_result["cached"] = True
        cached_result["duration_ms"] = round((time.perf_counter() - start_time) * 1000.0, 2)
        yield _sse("complete", cached_result)
        return

    catalog_products = storage_service.get_all_products()
    adapters = _get_enabled_adapters(clean_q, page=safe_page)

    marketplaces_queried = ["PriceWise Catalog"]
    live_items: List[Dict[str, Any]] = []
    raw_live_counts: Dict[str, int] = {}
    pending_tasks: Dict[asyncio.Future, Tuple[str, str]] = {}
    had_cooldown_skip = False

    loop = asyncio.get_running_loop()

    for display_name, adapter_key, fn in adapters:
        cache_key = f"{adapter_key}:{norm_q}:p{safe_page}"
        cached_adapter_items = adapter_result_cache.get(cache_key)
        if cached_adapter_items is not None:
            marketplaces_queried.append(display_name)
            live_items.extend(cached_adapter_items)
            raw_live_counts[adapter_key] = len(cached_adapter_items)
            continue

        is_open, _ = marketplace_circuit_breaker.is_open(adapter_key)
        if is_open:
            had_cooldown_skip = True
            continue

        marketplaces_queried.append(display_name)
        c_fut = _SEARCH_EXECUTOR.submit(fn)
        a_fut = asyncio.wrap_future(c_fut, loop=loop)
        pending_tasks[a_fut] = (display_name, adapter_key)

    pending_names = [meta[0] for meta in pending_tasks.values()]

    # Emit instant catalog / cached-adapter snapshot if we have matches or pending stores
    initial_res = _build_search_results(
        clean_q=clean_q,
        live_items=live_items,
        catalog_products=catalog_products,
        marketplaces_queried=list(marketplaces_queried),
        persist_new=False,
        page=safe_page,
        page_size=safe_size,
        raw_live_counts=raw_live_counts,
    )
    initial_res["duration_ms"] = round((time.perf_counter() - start_time) * 1000.0, 1)
    initial_res["cached"] = False
    initial_res["partial"] = len(pending_names) > 0
    initial_res["pending_marketplaces"] = list(pending_names)

    if not pending_tasks:
        initial_res["status_notice"] = _build_status_notice(adapters, not initial_res["is_sample_data"])
        search_response_cache.set(search_cache_key, initial_res, ttl=30.0 if had_cooldown_skip else 180.0)
        yield _sse("complete", initial_res)
        return

    if initial_res["count"] > 0:
        yield _sse("partial", initial_res)
    else:
        yield _sse("status", {
            "query": clean_q,
            "pending_marketplaces": list(pending_names),
            "duration_ms": initial_res["duration_ms"],
        })

    # Stream incremental results as each independent marketplace completes
    remaining_futs = set(pending_tasks.keys())
    hard_deadline = time.monotonic() + 12.0

    while remaining_futs:
        timeout = max(0.1, hard_deadline - time.monotonic())
        done, remaining_futs = await asyncio.wait(
            remaining_futs,
            timeout=timeout,
            return_when=asyncio.FIRST_COMPLETED,
        )

        if not done:
            # Hard deadline reached; remaining marketplaces timed out
            break

        updated = False
        for fut in done:
            display_name, adapter_key = pending_tasks[fut]
            if display_name in pending_names:
                pending_names.remove(display_name)
            try:
                items = fut.result() or []
            except Exception as exc:
                logger.warning(f"Streaming adapter '{display_name}' error: {exc}")
                items = []

            raw_live_counts[adapter_key] = len(items)
            if items:
                adapter_result_cache.set(f"{adapter_key}:{norm_q}:p{safe_page}", items, ttl=300.0)
                live_items.extend(items)
                updated = True

        if updated or not remaining_futs:
            snapshot = _build_search_results(
                clean_q=clean_q,
                live_items=live_items,
                catalog_products=catalog_products,
                marketplaces_queried=list(marketplaces_queried),
                persist_new=not remaining_futs,
                page=safe_page,
                page_size=safe_size,
                raw_live_counts=raw_live_counts,
            )
            snapshot["duration_ms"] = round((time.perf_counter() - start_time) * 1000.0, 1)
            snapshot["cached"] = False
            snapshot["partial"] = len(remaining_futs) > 0
            snapshot["pending_marketplaces"] = [pending_tasks[f][0] for f in remaining_futs]

            if remaining_futs:
                snapshot["status_notice"] = None
                yield _sse("partial", snapshot)
            else:
                snapshot["status_notice"] = _build_status_notice(adapters, not snapshot["is_sample_data"])
                ttl = 30.0 if had_cooldown_skip else 180.0
                search_response_cache.set(search_cache_key, snapshot, ttl=ttl)
                yield _sse("complete", snapshot)
                return

    # If loop exited due to deadline with stragglers remaining
    timed_out_names = [pending_tasks[f][0] for f in remaining_futs]
    final_snapshot = _build_search_results(
        clean_q=clean_q,
        live_items=live_items,
        catalog_products=catalog_products,
        marketplaces_queried=list(marketplaces_queried),
        persist_new=True,
        page=safe_page,
        page_size=safe_size,
        raw_live_counts=raw_live_counts,
    )
    final_snapshot["duration_ms"] = round((time.perf_counter() - start_time) * 1000.0, 1)
    final_snapshot["cached"] = False
    final_snapshot["partial"] = len(timed_out_names) > 0
    final_snapshot["pending_marketplaces"] = timed_out_names
    final_snapshot["status_notice"] = _build_status_notice(adapters, not final_snapshot["is_sample_data"])
    yield _sse("complete", final_snapshot)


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
        trigger_price_drop_alerts(
            product_id=product["id"],
            product_title=product["title"],
            current_best_price=float(comp_result["best_price"]),
            store_name=comp_result["best_marketplace"],
            product_url=best_off.get("url", "#"),
        )

    prod_specs = extract_specs(f"{product.get('title', '')} {product.get('variant', '')}")
    resolved_brand, prod_class, verified_desc = _resolve_verified_metadata(
        product, comp_result["best_price"], prod_specs
    )

    return {
        "id": product["id"],
        "title": product["title"],
        "brand": resolved_brand,
        "model": product.get("model", product["title"]),
        "variant": product.get("variant", "Standard"),
        "category": prod_class["category"],
        "is_accessory": prod_class["is_accessory"],
        "description": verified_desc,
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


def trigger_price_drop_alerts(
    product_id: str,
    product_title: str,
    current_best_price: float,
    store_name: str,
    product_url: str,
) -> int:
    """
    Evaluate active alerts for a product and dispatch price-drop notifications
    whenever current_best_price drops strictly below initial_price (without repeating
    for the exact same notified price). Returns count of notifications sent.
    """
    alerts = storage_service.get_alerts(product_id=product_id)
    triggered = 0
    for alert in alerts:
        initial_price = float(alert.get("initial_price") or 0.0)
        last_notified = alert.get("last_notified_price")
        email = alert.get("email", "")
        if not email or initial_price <= 0:
            continue
        baseline = float(last_notified) if last_notified is not None else initial_price
        if current_best_price < baseline:
            email_notifier.send_price_drop_alert(
                email=email,
                product_title=product_title,
                old_price=baseline,
                new_price=current_best_price,
                store_name=store_name,
                product_url=product_url,
            )
            storage_service.mark_alert_notified(product_id, email, current_best_price)
            triggered += 1
    return triggered


def check_all_price_alerts() -> Dict[str, Any]:
    """Check all active price alerts against latest known comparison prices."""
    all_alerts = storage_service.get_alerts()
    checked = 0
    triggered = 0
    seen_products = set()
    for alert in all_alerts:
        pid = alert.get("product_id")
        if not pid or pid in seen_products or not alert.get("active", True):
            continue
        seen_products.add(pid)
        checked += 1
        comp = compare_product(pid)
        if comp and comp.get("best_price") is not None:
            # compare_product already triggers matching alerts; count updates
            pass
    # Count alerts that now have last_notified_price recorded
    for alert in storage_service.get_alerts():
        if alert.get("last_notified_price") is not None:
            triggered += 1
    return {"checked_products": checked, "triggered_alerts": triggered}
