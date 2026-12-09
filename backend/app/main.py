import base64
import logging
from typing import Optional, Dict, Any
from fastapi import FastAPI, Query, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from .models import (
    SearchResponse,
    MarketplaceStatusResponse,
    ProductHistoryResponse,
    UrlSearchRequest,
    UrlSearchResponse,
)
from .search import (
    search_products,
    stream_search_products,
    compare_product,
    get_product_price_history,
    check_all_price_alerts,
)
from .services.flipkart import flipkart_service
from .services.amazon import amazon_service
from .services.rapid_amazon import rapid_amazon_service
from .services.storage import storage_service
from .services.email_notifier import email_notifier
from .services.url_extractor import extract_product_from_url
from .services.image_search import image_search_service

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("pricewise.main")

app = FastAPI(
    title="PriceWise API",
    description="Real-time multi-marketplace price comparison engine for e-commerce products",
    version="2.0.0",
)

# Frontend CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "*",  # Allow Vercel deployment domains
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", summary="API Root", tags=["System"])
def home():
    return {
        "message": "Welcome to PriceWise API",
        "version": "2.0.0",
        "status": "running",
        "docs": "/docs",
    }


@app.get("/api/health", summary="Health Check", tags=["System"])
def health():
    return {
        "status": "healthy",
        "storage": storage_service.get_status(),
    }


@app.get(
    "/api/marketplaces/status",
    response_model=MarketplaceStatusResponse,
    summary="Marketplace Integrations Status",
    tags=["Marketplaces"],
)
def get_marketplace_status():
    """Returns configuration and connectivity status of marketplace adapters."""
    return {
        "marketplaces": [
            rapid_amazon_service.get_status(),
            flipkart_service.get_status(),
            amazon_service.get_status(),
        ]
    }


@app.get(
    "/api/search",
    response_model=SearchResponse,
    summary="Search Products Across Marketplaces",
    tags=["Search & Comparison"],
)
def search(
    q: str = Query(..., min_length=2, max_length=100, description="Product query (e.g. 'iPhone 16 128GB')"),
    page: int = Query(1, ge=1, le=5, description="Result page number"),
    page_size: int = Query(12, ge=4, le=40, description="Results per page"),
):
    """
    Search for a product by name or specifications. Matches across Flipkart, Amazon,
    and verified catalog, performing spec verification and calculating comparable prices.
    """
    try:
        safe_page = page if isinstance(page, int) else 1
        safe_size = page_size if isinstance(page_size, int) else 12
        return search_products(q, page=safe_page, page_size=safe_size)
    except Exception as e:
        logger.error(f"Error executing search query '{q}': {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Search processing failed")


@app.get(
    "/api/search/stream",
    summary="Stream Product Search Results Progressively",
    tags=["Search & Comparison"],
)
async def search_stream(
    q: str = Query(..., min_length=2, max_length=100, description="Product query (e.g. 'iPhone 16 128GB')"),
    page: int = Query(1, ge=1, le=5, description="Result page number"),
    page_size: int = Query(12, ge=4, le=40, description="Results per page"),
):
    """
    Progressive Server-Sent Events (SSE) search endpoint. Returns fast cached/catalog
    matches immediately, then streams live marketplace results as each source responds.
    """
    safe_page = page if isinstance(page, int) else 1
    safe_size = page_size if isinstance(page_size, int) else 12
    return StreamingResponse(
        stream_search_products(q, page=safe_page, page_size=safe_size),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get(
    "/api/compare/{product_id}",
    summary="Compare Product Across Marketplaces",
    tags=["Search & Comparison"],
)
def compare(product_id: str):
    """
    Retrieve all marketplace offers for a product with total price estimation,
    stale detection, shipping evaluation, and savings calculation.
    """
    result = compare_product(product_id)

    if result is None:
        raise HTTPException(
            status_code=404,
            detail=f"Product with id '{product_id}' not found in PriceWise database."
        )

    return result


@app.get(
    "/api/history/{product_id}",
    response_model=ProductHistoryResponse,
    summary="Get Historical Price Trends",
    tags=["Analytics"],
)
def get_history(product_id: str):
    """
    Retrieve historical price points and lowest/highest recorded prices for a product.
    """
    result = get_product_price_history(product_id)
    if not result:
        raise HTTPException(status_code=404, detail="Price history not found for this product")
    return result


@app.post(
    "/api/search/url",
    response_model=UrlSearchResponse,
    summary="Compare Product via Marketplace URL",
    tags=["Search & Comparison"],
)
def search_by_url(body: UrlSearchRequest):
    """
    Extract product identifier and keywords from a Flipkart or Amazon URL
    and perform an instant cross-marketplace comparison.
    """
    url = body.url.strip()
    extracted = extract_product_from_url(url)

    query = extracted.get("extracted_query") or extracted.get("product_id")
    if not query:
        return {
            "url": url,
            "detected_marketplace": extracted["marketplace"],
            "product_identifier": extracted["product_id"],
            "extracted_query": None,
            "search_result": None,
            "message": "Could not identify a valid product name or ID from the provided URL.",
        }

    search_result = search_products(query)

    return {
        "url": url,
        "detected_marketplace": extracted["marketplace"],
        "product_identifier": extracted["product_id"],
        "extracted_query": query,
        "search_result": search_result,
        "message": f"Successfully extracted query from {extracted['marketplace']} URL.",
    }


@app.post(
    "/api/search/image",
    summary="Search Products by Image",
    tags=["Search & Comparison"],
)
async def search_by_image(request: Request):
    """
    Accepts image data via JSON base64 or raw binary image, uploads to Cloudinary
    (if configured), and finds matching product offers.
    """
    content_type = request.headers.get("content-type", "")

    file_bytes = b""
    filename = "upload.jpg"

    if "application/json" in content_type:
        body = await request.json()
        b64_data = body.get("image_base64", "")
        if "," in b64_data:
            b64_data = b64_data.split(",", 1)[1]
        if b64_data:
            try:
                file_bytes = base64.b64decode(b64_data)
            except Exception:
                raise HTTPException(status_code=400, detail="Invalid base64 image data")
        filename = body.get("filename", "upload.jpg")
    else:
        file_bytes = await request.body()

    if not file_bytes:
        raise HTTPException(status_code=400, detail="No image bytes provided")

    processed = await image_search_service.process_image(file_bytes, filename)
    keywords = processed["detected_keywords"]

    search_result = search_products(keywords)

    return {
        "image_metadata": processed,
        "keywords": keywords,
        "search_result": search_result,
        "message": f"Processed image '{filename}' and matched products.",
    }


@app.get(
    "/api/wishlist",
    summary="Get user wishlist items",
    tags=["Wishlist"],
)
def get_wishlist():
    return storage_service.get_wishlist()


@app.post(
    "/api/wishlist",
    summary="Add product to wishlist",
    tags=["Wishlist"],
)
async def add_to_wishlist(request: Request):
    item = await request.json()
    if not item.get("id"):
        raise HTTPException(status_code=400, detail="Product ID required")
    updated = storage_service.add_to_wishlist(item)
    return {"status": "added", "wishlist": updated}


@app.delete(
    "/api/wishlist/{product_id}",
    summary="Remove product from wishlist",
    tags=["Wishlist"],
)
def remove_from_wishlist(product_id: str):
    updated = storage_service.remove_from_wishlist(product_id)
    return {"status": "removed", "wishlist": updated}


@app.post(
    "/api/alerts",
    summary="Subscribe to Price Drop Alert",
    tags=["Price Alerts"],
)
async def subscribe_price_alert(request: Request):
    """
    Subscribes a user's email to price drop alerts for a product.
    Logs email notification and saves to storage.
    """
    data = await request.json()
    email = data.get("email", "").strip()
    product_id = data.get("product_id", "")
    product_title = data.get("product_title", "Product")
    current_price = float(data.get("current_price", 0.0))

    if not email or "@" not in email:
        raise HTTPException(status_code=400, detail="A valid email address is required")
    if not product_id:
        raise HTTPException(status_code=400, detail="Product ID is required")

    saved = storage_service.save_alert({
        "email": email,
        "product_id": product_id,
        "product_title": product_title,
        "initial_price": current_price,
    })

    # Dispatch confirmation notice
    email_notifier.send_confirmation(email, product_title, current_price)

    return {
        "status": "subscribed",
        "message": f"Alert set! We will notify {email} when the price drops.",
        "alert": saved,
    }


@app.get(
    "/api/alerts",
    summary="List Active Price Alerts",
    tags=["Price Alerts"],
)
def list_price_alerts():
    return {"alerts": storage_service.get_alerts()}


@app.post(
    "/api/alerts/check",
    summary="Evaluate Active Price Alerts",
    tags=["Price Alerts"],
)
def run_price_alerts_check():
    return check_all_price_alerts()
