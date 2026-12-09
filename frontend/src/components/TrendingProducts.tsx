import { useEffect, useState, useMemo } from "react";
import { TrendingDown, Sparkles, ArrowUpDown, Filter, LoaderCircle } from "lucide-react";
import ProductCard from "./ProductCard";
import {
  fetchProductsPage,
  searchProductsProgressive,
  type Product,
  type SearchMeta,
} from "../data/products";

interface TrendingProductsProps {
  searchQuery?: string;
  overrideProducts?: Product[] | null;
}

export default function TrendingProducts({
  searchQuery = "",
  overrideProducts = null,
}: TrendingProductsProps) {
  const [products, setProducts] = useState<Product[]>([]);
  const [loading, setLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [currentPage, setCurrentPage] = useState(1);
  const [hasMore, setHasMore] = useState(false);
  const [updatingStores, setUpdatingStores] = useState(false);
  const [pendingMarketplaces, setPendingMarketplaces] = useState<string[]>([]);
  const [searchMeta, setSearchMeta] = useState<SearchMeta | null>(null);
  const [error, setError] = useState("");

  // Filter & Sort states
  const [sortBy, setSortBy] = useState<"relevance" | "price_asc" | "price_desc" | "savings">("relevance");
  const [selectedBrand, setSelectedBrand] = useState<string>("all");

  useEffect(() => {
    setSelectedBrand("all");
    setCurrentPage(1);
    setHasMore(false);
    setLoadingMore(false);

    if (overrideProducts !== null) {
      setProducts(overrideProducts);
      setLoading(false);
      setUpdatingStores(false);
      setPendingMarketplaces([]);
      setSearchMeta(null);
      setError("");
      return;
    }

    const controller = new AbortController();

    const loadProducts = async () => {
      const queryToRun = searchQuery.trim().length >= 2 ? searchQuery.trim() : "phone";

      try {
        setLoading(true);
        setUpdatingStores(false);
        setPendingMarketplaces([]);
        setSearchMeta(null);
        setError("");

        await searchProductsProgressive(
          queryToRun,
          {
            onStatus: (pending) => {
              if (!controller.signal.aborted) {
                setPendingMarketplaces(pending);
              }
            },
            onPartial: (partialProducts, meta) => {
              if (!controller.signal.aborted) {
                setProducts(partialProducts);
                setLoading(false);
                setUpdatingStores(true);
                setPendingMarketplaces(meta.pendingMarketplaces || []);
                setHasMore(Boolean(meta.hasMore));
                setSearchMeta(meta);
              }
            },
            onComplete: (finalProducts, meta) => {
              if (!controller.signal.aborted) {
                setProducts(finalProducts);
                setLoading(false);
                setUpdatingStores(false);
                setPendingMarketplaces(meta.pendingMarketplaces || []);
                setCurrentPage(meta.page || 1);
                setHasMore(Boolean(meta.hasMore));
                setSearchMeta(meta);
              }
            },
          },
          controller.signal
        );
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(
            err instanceof Error
              ? err.message
              : "Something went wrong while fetching products."
          );
          setLoading(false);
          setUpdatingStores(false);
        }
      }
    };

    loadProducts();

    return () => {
      controller.abort();
    };
  }, [searchQuery, overrideProducts]);

  const isLive = products.some((p) => p.is_sample_data === false);

  // Derive unique brands present in results
  const availableBrands = useMemo(() => {
    const brands = new Set<string>();
    products.forEach((p) => {
      if (p.category && p.category.trim()) {
        brands.add(p.category.trim());
      }
    });
    return Array.from(brands);
  }, [products]);

  // Apply Brand Filter and Sorting
  const filteredAndSortedProducts = useMemo(() => {
    let result = [...products];

    // Filter by Brand
    if (selectedBrand !== "all") {
      result = result.filter(
        (p) => p.category.toLowerCase() === selectedBrand.toLowerCase()
      );
    }

    // Sort
    if (sortBy === "price_asc") {
      result.sort((a, b) => a.price - b.price);
    } else if (sortBy === "price_desc") {
      result.sort((a, b) => b.price - a.price);
    } else if (sortBy === "savings") {
      result.sort((a, b) => (b.discount || 0) - (a.discount || 0));
    }

    return result;
  }, [products, selectedBrand, sortBy]);

  const handleLoadMore = async () => {
    if (loadingMore || !hasMore || overrideProducts !== null) return;
    const queryToRun = searchQuery.trim().length >= 2 ? searchQuery.trim() : "phone";
    const nextPage = currentPage + 1;

    try {
      setLoadingMore(true);
      const { products: nextItems, meta } = await fetchProductsPage(queryToRun, nextPage, 12);
      setProducts((prev) => {
        const seen = new Set(prev.map((p) => p.id));
        const uniqueNew = nextItems.filter((item) => !seen.has(item.id));
        return [...prev, ...uniqueNew];
      });
      setCurrentPage(nextPage);
      setHasMore(Boolean(meta.hasMore) && nextItems.length > 0);
    } catch {
      setHasMore(false);
    } finally {
      setLoadingMore(false);
    }
  };

  return (
    <section id="trending" className="bg-slate-50 py-20">
      <div className="mx-auto max-w-7xl px-5 lg:px-8">
        <div className="mb-10 flex flex-col md:flex-row md:items-end justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 text-sm font-semibold text-blue-600">
              <TrendingDown size={17} />
              Product comparison
            </div>

            <h2 className="mt-3 text-3xl font-bold text-slate-900 sm:text-4xl">
              {searchQuery
                ? `Search results for "${searchQuery}"`
                : "Explore & compare products"}
            </h2>

            <p className="mt-3 text-slate-500">
              {loading
                ? `Searching across marketplaces${pendingMarketplaces.length > 0 ? ` (${pendingMarketplaces.join(", ")})` : ""}...`
                : searchQuery
                ? `Found ${products.length} matching models across verified marketplaces.`
                : "Select any model to compare real-time prices, shipping, and availability."}
            </p>
          </div>

          <div className="flex items-center gap-2">
            {(loading || updatingStores) ? (
              <span className="flex items-center gap-1.5 rounded-full bg-blue-50 border border-blue-200 px-3.5 py-1.5 text-xs font-semibold text-blue-700">
                <LoaderCircle size={13} className="animate-spin" />
                {updatingStores
                  ? `Checking remaining stores${pendingMarketplaces.length > 0 ? ` (${pendingMarketplaces.length})` : ""}...`
                  : "Fetching live prices..."}
              </span>
            ) : isLive ? (
              <span className="flex items-center gap-1.5 rounded-full bg-emerald-50 border border-emerald-200 px-3.5 py-1.5 text-xs font-semibold text-emerald-700">
                <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
                Live Marketplace Feed
              </span>
            ) : (
              <span className="flex items-center gap-1.5 rounded-full bg-blue-50 border border-blue-200 px-3.5 py-1.5 text-xs font-semibold text-blue-700">
                <Sparkles size={13} />
                PriceWise Catalog
              </span>
            )}
          </div>
        </div>

        {/* Filter and Sort Toolbar (Visible when products exist) */}
        {!loading && products.length > 0 && (
          <div className="mb-8 flex flex-wrap items-center justify-between gap-4 rounded-2xl bg-white p-4 border border-slate-200/80 shadow-sm">
            {/* Brand Filter */}
            <div className="flex flex-wrap items-center gap-2">
              <span className="flex items-center gap-1.5 text-xs font-bold text-slate-500 mr-1">
                <Filter size={14} /> Brand:
              </span>
              <button
                onClick={() => setSelectedBrand("all")}
                className={`rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
                  selectedBrand === "all"
                    ? "bg-blue-600 text-white shadow-sm"
                    : "bg-slate-50 text-slate-600 hover:bg-slate-100 border border-slate-100"
                }`}
              >
                All Brands ({products.length})
              </button>
              {availableBrands.map((brand) => (
                <button
                  key={brand}
                  onClick={() => setSelectedBrand(brand)}
                  className={`rounded-xl px-3 py-1.5 text-xs font-semibold capitalize transition ${
                    selectedBrand.toLowerCase() === brand.toLowerCase()
                      ? "bg-blue-600 text-white shadow-sm"
                      : "bg-slate-50 text-slate-600 hover:bg-slate-100 border border-slate-100"
                  }`}
                >
                  {brand}
                </button>
              ))}
            </div>

            {/* Sort Options Dropdown */}
            <div className="flex items-center gap-2">
              <span className="flex items-center gap-1.5 text-xs font-bold text-slate-500">
                <ArrowUpDown size={14} /> Sort By:
              </span>
              <select
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value as any)}
                className="rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-1.5 text-xs font-semibold text-slate-700 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100 cursor-pointer"
              >
                <option value="relevance">Best Match / Relevance</option>
                <option value="price_asc">Price: Low to High (₹)</option>
                <option value="price_desc">Price: High to Low (₹)</option>
                <option value="savings">Highest Savings / Discount</option>
              </select>
            </div>
          </div>
        )}

        {loading && (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {[1, 2, 3, 4].map((item) => (
              <div
                key={item}
                className="h-80 animate-pulse rounded-2xl bg-slate-200"
              />
            ))}
          </div>
        )}

        {error && (
          <div className="rounded-2xl bg-red-50 p-6 text-center text-red-600 border border-red-200">
            {error}
          </div>
        )}

        {!loading && !error && filteredAndSortedProducts.length > 0 && (
          <>
            <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
              {filteredAndSortedProducts.map((product, index) => (
                <ProductCard key={product.id} product={product} index={index} />
              ))}
            </div>

            {hasMore && overrideProducts === null && (
              <div className="mt-10 flex justify-center">
                <button
                  type="button"
                  onClick={handleLoadMore}
                  disabled={loadingMore}
                  className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-6 py-3 text-sm font-semibold text-slate-700 shadow-sm transition hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700 disabled:opacity-60"
                >
                  {loadingMore ? (
                    <>
                      <LoaderCircle size={16} className="animate-spin text-blue-600" />
                      Loading more products...
                    </>
                  ) : (
                    "Load more products"
                  )}
                </button>
              </div>
            )}
          </>
        )}

        {!loading && !error && searchMeta?.statusNotice && (
          <div className="mb-6 rounded-2xl border border-amber-200 bg-amber-50 px-5 py-3 text-xs font-medium text-amber-800">
            {searchMeta.statusNotice}
          </div>
        )}

        {!loading && !error && filteredAndSortedProducts.length === 0 && (
          <div className="rounded-2xl border border-slate-200 bg-white p-12 text-center">
            <h3 className="text-lg font-bold text-slate-900">
              {searchMeta?.statusNotice
                ? "Live marketplace search unavailable right now"
                : "No products found for this filter"}
            </h3>
            <p className="mt-2 text-sm text-slate-500">
              {searchMeta?.statusNotice ||
                "Try switching your brand filter or search term."}
            </p>
          </div>
        )}

        <div className="mt-10 flex flex-wrap items-center justify-center gap-6 text-xs text-slate-400">
          <span>• Prices updated automatically</span>
          <span>• Out of stock offers excluded from best deal</span>
          <span>• All amounts in Indian Rupees (₹)</span>
          {searchMeta?.durationMs !== undefined && searchMeta?.durationMs !== null && !loading && (
            <span>
              • {searchMeta.cached ? "Instant cached results" : `Searched in ${(searchMeta.durationMs / 1000).toFixed(2)}s`}
            </span>
          )}
        </div>
      </div>
    </section>
  );
}
