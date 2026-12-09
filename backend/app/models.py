from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class ProductSpecs(BaseModel):
    brand: Optional[str] = None
    model: Optional[str] = None
    variant: Optional[str] = None
    ram: Optional[str] = None
    storage: Optional[str] = None
    color: Optional[str] = None
    raw_specs: Dict[str, Any] = Field(default_factory=dict)


class MarketplaceOffer(BaseModel):
    marketplace: str
    price: float
    original_price: Optional[float] = None
    shipping: Optional[float] = None  # None indicates unknown shipping
    in_stock: bool = True
    url: str = "#"
    checked_at: str
    stale: bool = False
    freshness_label: str = "recent"  # "live", "recent", "stale"
    shipping_known: bool = True
    total_estimate: Optional[float] = None
    comparable: bool = False
    is_live: bool = False
    seller: Optional[str] = None
    rating: Optional[float] = None


class ProductItem(BaseModel):
    id: str
    title: str
    brand: str
    model: str
    variant: str
    category: Optional[str] = None
    is_accessory: bool = False
    description: Optional[str] = None
    image: Optional[str] = None
    match: str = "exact"  # "exact", "possible", "not_a_match"
    confidence: float = 1.0
    best_price: Optional[float] = None
    best_marketplace: Optional[str] = None
    savings: Optional[float] = None
    offers: List[MarketplaceOffer] = Field(default_factory=list)
    is_sample_data: bool = False
    specs: Optional[ProductSpecs] = None
    last_checked: Optional[str] = None


class SearchResponse(BaseModel):
    query: str
    count: int
    total_count: Optional[int] = None
    page: int = 1
    page_size: int = 12
    has_more: bool = False
    query_intent: Optional[str] = None
    results: List[ProductItem]
    is_sample_data: bool = False
    marketplaces_queried: List[str] = Field(default_factory=list)
    status_notice: Optional[str] = None
    duration_ms: Optional[float] = None
    cached: bool = False
    partial: bool = False
    pending_marketplaces: List[str] = Field(default_factory=list)


class PriceHistoryPoint(BaseModel):
    timestamp: str
    marketplace: str
    price: float
    shipping: Optional[float] = None
    total: Optional[float] = None


class ProductHistoryResponse(BaseModel):
    product_id: str
    title: str
    history: List[PriceHistoryPoint] = Field(default_factory=list)
    lowest_recorded: Optional[float] = None
    highest_recorded: Optional[float] = None
    current_lowest: Optional[float] = None


class MarketplaceStatus(BaseModel):
    name: str
    configured: bool
    enabled: bool
    status: str
    message: str


class MarketplaceStatusResponse(BaseModel):
    marketplaces: List[MarketplaceStatus]


class UrlSearchRequest(BaseModel):
    url: str


class UrlSearchResponse(BaseModel):
    url: str
    detected_marketplace: Optional[str] = None
    product_identifier: Optional[str] = None
    extracted_query: Optional[str] = None
    search_result: Optional[SearchResponse] = None
    message: str
