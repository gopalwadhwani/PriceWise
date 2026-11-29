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
  results: BackendProduct[];
  is_sample_data: boolean;
  marketplaces_queried?: string[];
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

// Fetch products from FastAPI
export async function fetchProducts(query: string = ""): Promise<Product[]> {
  if (query.trim().length < 2) {
    return [];
  }

  const response = await fetch(
    `${API_BASE_URL}/api/search?q=${encodeURIComponent(query.trim())}`
  );

  if (!response.ok) {
    throw new Error("Unable to fetch products from PriceWise API");
  }

  const data: SearchResponse = await response.json();
  return data.results.map(mapBackendProductToUI);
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
