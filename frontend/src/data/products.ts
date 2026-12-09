export interface Product {
  id: string;
  name: string;
  category: string;
  image: string;
  price: number;
  originalPrice: number;
  platform: string;
  discount: number;
  variant?: string;
  description?: string | null;
  productType?: string | null;
  isAccessory?: boolean;
  is_sample_data?: boolean;
  confidence?: number;
  offersCount?: number;
  rawItem?: BackendProduct;
}

export interface BackendOffer {
  marketplace: string;
  price: number;
  original_price?: number | null;
  shipping: number | null;
  in_stock: boolean;
  url: string;
  checked_at: string;
  stale: boolean;
  freshness_label: "live" | "recent" | "stale";
  shipping_known: boolean;
  total_estimate: number | null;
  comparable: boolean;
  is_live: boolean;
  seller?: string | null;
  rating?: number | null;
}

export interface BackendProduct {
  id: string;
  title: string;
  brand: string;
  model: string;
  variant: string;
  category?: string | null;
  is_accessory?: boolean;
  description?: string | null;
  image?: string | null;
  match: string;
  confidence: number;
  best_price: number | null;
  best_marketplace: string | null;
  savings: number | null;
  offers: BackendOffer[];
  is_sample_data?: boolean;
  last_checked?: string | null;
}

export interface SearchResponse {
  query: string;
  count: number;
  total_count?: number | null;
  page?: number;
  page_size?: number;
  has_more?: boolean;
  query_intent?: string | null;
  results: BackendProduct[];
  is_sample_data: boolean;
  marketplaces_queried?: string[];
  status_notice?: string | null;
  duration_ms?: number | null;
  cached?: boolean;
  partial?: boolean;
  pending_marketplaces?: string[];
}

export interface SearchMeta {
  durationMs?: number | null;
  cached?: boolean;
  partial?: boolean;
  pendingMarketplaces?: string[];
  marketplacesQueried?: string[];
  page?: number;
  totalCount?: number | null;
  hasMore?: boolean;
  queryIntent?: string | null;
  statusNotice?: string | null;
}

export interface PriceHistoryPoint {
  timestamp: string;
  marketplace: string;
  price: number;
  shipping: number | null;
  total: number | null;
}

export interface ProductHistoryResponse {
  product_id: string;
  title: string;
  history: PriceHistoryPoint[];
  lowest_recorded: number | null;
  highest_recorded: number | null;
  current_lowest: number | null;
}

export interface MarketplaceStatus {
  name: string;
  configured: boolean;
  enabled: boolean;
  status: string;
  message: string;
}

export interface UrlSearchResponse {
  url: string;
  detected_marketplace: string | null;
  product_identifier: string | null;
  extracted_query: string | null;
  search_result: SearchResponse | null;
  message: string;
}

// Backend API URL
export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

// Format Indian Rupees (₹) with Indian number formatting
export function formatINR(price: number): string {
  return `₹${price.toLocaleString("en-IN", {
    maximumFractionDigits: 2,
  })}`;
}

// Get representative fallback product images
export function getProductImage(product: BackendProduct): string {
  if (product.image && product.image.startsWith("http")) {
    return product.image;
  }

  const productName = (
    product.title +
    " " +
    product.brand +
    " " +
    product.model +
    " " +
    product.variant
  ).toLowerCase();

  if (
    productName.includes("earbud") ||
    productName.includes("headphone") ||
    productName.includes("buds")
  ) {
    return "https://images.unsplash.com/photo-1606220945770-b5b6c2c55bf1?w=600&auto=format&fit=crop";
  }

  if (
    productName.includes("laptop") ||
    productName.includes("notebook")
  ) {
    return "https://images.unsplash.com/photo-1496181133206-80ce9b88a853?w=600&auto=format&fit=crop";
  }

  if (
    productName.includes("phone") ||
    productName.includes("smartphone") ||
    productName.includes("mobile")
  ) {
    return "https://images.unsplash.com/photo-1592899677977-9c10ca588bbd?w=600&auto=format&fit=crop";
  }

  return "https://images.unsplash.com/photo-1526170375885-4d8ecf77b99f?w=600&auto=format&fit=crop";
}

export function mapBackendProductToUI(item: BackendProduct): Product {
  const availablePrices = item.offers
    .filter((offer) => offer.comparable && offer.total_estimate !== null)
    .map((offer) => offer.total_estimate as number);

  const highestPrice = Math.max(item.best_price ?? 0, ...availablePrices);

  return {
    id: item.id,
    name: item.title,
    category: item.brand,
    variant: item.variant,
    description: item.description,
    productType: item.category,
    isAccessory: item.is_accessory,
    image: getProductImage(item),
    price: item.best_price ?? 0,
    originalPrice: highestPrice,
    platform: item.best_marketplace ?? "Price unavailable",
    discount:
      highestPrice > 0 && item.best_price !== null
        ? Math.round(((highestPrice - item.best_price) / highestPrice) * 100)
        : 0,
    is_sample_data: item.is_sample_data,
    confidence: item.confidence,
    offersCount: item.offers.length,
    rawItem: item,
  };
}

const CLIENT_CACHE_TTL_MS = 180_000;
const MAX_CLIENT_CACHE_ENTRIES = 30;

interface CachedSearchEntry {
  products: Product[];
  meta: SearchMeta;
  expiresAt: number;
}

const searchClientCache = new Map<string, CachedSearchEntry>();
const inFlightSearches = new Map<string, Promise<Product[]>>();

function normalizeSearchKey(query: string): string {
  return query.trim().toLowerCase().replace(/\s+/g, " ");
}

function getCachedSearch(key: string): CachedSearchEntry | null {
  const entry = searchClientCache.get(key);
  if (!entry) return null;
  if (Date.now() >= entry.expiresAt) {
    searchClientCache.delete(key);
    return null;
  }
  return entry;
}

function setCachedSearch(key: string, products: Product[], meta: SearchMeta): void {
  if (searchClientCache.has(key)) {
    searchClientCache.delete(key);
  }
  searchClientCache.set(key, {
    products,
    meta,
    expiresAt: Date.now() + CLIENT_CACHE_TTL_MS,
  });
  if (searchClientCache.size > MAX_CLIENT_CACHE_ENTRIES) {
    const oldestKey = searchClientCache.keys().next().value;
    if (oldestKey !== undefined) {
      searchClientCache.delete(oldestKey);
    }
  }
}

// Fetch paged search results from FastAPI
export async function fetchProductsPage(
  query: string = "",
  page: number = 1,
  pageSize: number = 12,
  signal?: AbortSignal
): Promise<{ products: Product[]; meta: SearchMeta }> {
  const trimmed = query.trim();
  if (trimmed.length < 2) {
    return { products: [], meta: { page: 1, hasMore: false, totalCount: 0 } };
  }

  const key = `${normalizeSearchKey(trimmed)}:p${page}`;
  const cached = getCachedSearch(key);
  if (cached) {
    return {
      products: cached.products,
      meta: { ...cached.meta, cached: true },
    };
  }

  const response = await fetch(
    `${API_BASE_URL}/api/search?q=${encodeURIComponent(trimmed)}&page=${page}&page_size=${pageSize}`,
    { signal }
  );

  if (!response.ok) {
    throw new Error("Unable to fetch products from PriceWise API");
  }

  const data: SearchResponse = await response.json();
  const mapped = data.results.map(mapBackendProductToUI);
  const meta: SearchMeta = {
    durationMs: data.duration_ms,
    cached: data.cached,
    partial: data.partial,
    pendingMarketplaces: data.pending_marketplaces,
    marketplacesQueried: data.marketplaces_queried,
    page: data.page ?? page,
    totalCount: data.total_count ?? mapped.length,
    hasMore: Boolean(data.has_more),
    queryIntent: data.query_intent,
    statusNotice: data.status_notice,
  };

  if (!data.partial) {
    setCachedSearch(key, mapped, meta);
  }
  return { products: mapped, meta };
}

// Fetch products from FastAPI (with TTL cache, deduplication, and abort support)
export async function fetchProducts(
  query: string = "",
  signal?: AbortSignal
): Promise<Product[]> {
  const trimmed = query.trim();
  if (trimmed.length < 2) {
    return [];
  }

  const key = `${normalizeSearchKey(trimmed)}:p1`;
  const cached = getCachedSearch(key);
  if (cached) {
    return cached.products;
  }

  const existingInFlight = inFlightSearches.get(key);
  if (existingInFlight && !signal) {
    return existingInFlight;
  }

  const requestPromise = (async () => {
    const res = await fetchProductsPage(trimmed, 1, 12, signal);
    return res.products;
  })();

  if (!signal) {
    inFlightSearches.set(key, requestPromise);
  }

  try {
    return await requestPromise;
  } finally {
    if (!signal) {
      inFlightSearches.delete(key);
    }
  }
}

export interface ProgressiveSearchCallbacks {
  onStatus?: (pendingMarketplaces: string[]) => void;
  onPartial?: (products: Product[], meta: SearchMeta) => void;
  onComplete: (products: Product[], meta: SearchMeta) => void;
}

// Progressive SSE search with immediate cached/partial rendering and automatic fallback
export async function searchProductsProgressive(
  query: string,
  callbacks: ProgressiveSearchCallbacks,
  signal?: AbortSignal
): Promise<void> {
  const trimmed = query.trim();
  if (trimmed.length < 2) {
    callbacks.onComplete([], { cached: false, durationMs: 0 });
    return;
  }

  const key = `${normalizeSearchKey(trimmed)}:p1`;
  const cached = getCachedSearch(key);
  if (cached) {
    callbacks.onComplete(cached.products, {
      ...cached.meta,
      cached: true,
      durationMs: 0,
    });
    return;
  }

  const start = performance.now();

  try {
    const response = await fetch(
      `${API_BASE_URL}/api/search/stream?q=${encodeURIComponent(trimmed)}&page=1&page_size=12`,
      {
        signal,
        headers: { Accept: "text/event-stream" },
      }
    );

    if (!response.ok || !response.body) {
      throw new Error("Stream unavailable");
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";
    let completed = false;

    const handleEventBlock = (block: string) => {
      const lines = block.split("\n");
      let eventType = "message";
      const dataLines: string[] = [];

      for (const line of lines) {
        if (line.startsWith("event:")) {
          eventType = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          dataLines.push(line.slice(5).trim());
        }
      }

      if (dataLines.length === 0) return;
      const parsed = JSON.parse(dataLines.join("\n"));

      if (eventType === "status") {
        callbacks.onStatus?.(parsed.pending_marketplaces || []);
        return;
      }

      const data = parsed as SearchResponse;
      const mapped = (data.results || []).map(mapBackendProductToUI);
      const meta: SearchMeta = {
        durationMs: data.duration_ms ?? Math.round(performance.now() - start),
        cached: Boolean(data.cached),
        partial: Boolean(data.partial),
        pendingMarketplaces: data.pending_marketplaces || [],
        marketplacesQueried: data.marketplaces_queried || [],
        page: data.page ?? 1,
        totalCount: data.total_count ?? mapped.length,
        hasMore: Boolean(data.has_more),
        queryIntent: data.query_intent,
        statusNotice: data.status_notice,
      };

      if (eventType === "partial") {
        callbacks.onPartial?.(mapped, meta);
      } else if (eventType === "complete") {
        completed = true;
        if (!meta.partial) {
          setCachedSearch(key, mapped, meta);
        }
        callbacks.onComplete(mapped, meta);
      }
    };

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");

      let sepIndex = buffer.indexOf("\n\n");
      while (sepIndex !== -1) {
        const block = buffer.slice(0, sepIndex).trim();
        buffer = buffer.slice(sepIndex + 2);
        if (block) {
          handleEventBlock(block);
        }
        sepIndex = buffer.indexOf("\n\n");
      }
    }

    if (buffer.trim()) {
      handleEventBlock(buffer.trim());
    }

    if (!completed && !signal?.aborted) {
      const fallback = await fetchProducts(trimmed, signal);
      callbacks.onComplete(fallback, {
        durationMs: Math.round(performance.now() - start),
        cached: false,
      });
    }
  } catch (err) {
    if (signal?.aborted || (err instanceof DOMException && err.name === "AbortError")) {
      return;
    }
    const fallback = await fetchProducts(trimmed, signal);
    if (!signal?.aborted) {
      callbacks.onComplete(fallback, {
        durationMs: Math.round(performance.now() - start),
        cached: false,
      });
    }
  }
}

// Fetch single product comparison details
export async function fetchProductComparison(productId: string): Promise<BackendProduct> {
  const response = await fetch(
    `${API_BASE_URL}/api/compare/${encodeURIComponent(productId)}`
  );

  if (!response.ok) {
    if (response.status === 404) {
      throw new Error("Product not found in PriceWise database.");
    }
    throw new Error("Unable to load comparison data.");
  }

  return await response.json();
}

// Fetch price history
export async function fetchPriceHistory(productId: string): Promise<ProductHistoryResponse> {
  const response = await fetch(
    `${API_BASE_URL}/api/history/${encodeURIComponent(productId)}`
  );

  if (!response.ok) {
    throw new Error("Price history unavailable for this product.");
  }

  return await response.json();
}

// URL search
export async function searchByUrl(url: string): Promise<UrlSearchResponse> {
  const response = await fetch(`${API_BASE_URL}/api/search/url`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });

  if (!response.ok) {
    throw new Error("Failed to process product URL");
  }

  return await response.json();
}

// Image search
export async function searchByImage(file: File): Promise<{
  keywords: string;
  products: Product[];
  filename: string;
}> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = async () => {
      try {
        const base64Data = reader.result as string;
        const response = await fetch(`${API_BASE_URL}/api/search/image`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            image_base64: base64Data,
            filename: file.name,
          }),
        });

        if (!response.ok) {
          throw new Error("Failed to match product image with backend");
        }

        const data = await response.json();
        const results = (data.search_result?.results || []).map(mapBackendProductToUI);
        resolve({
          keywords: data.keywords,
          products: results,
          filename: file.name,
        });
      } catch (err) {
        reject(err);
      }
    };
    reader.onerror = () => reject(new Error("Failed to read image file"));
    reader.readAsDataURL(file);
  });
}
