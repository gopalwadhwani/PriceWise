import { useEffect, useState, useMemo } from "react";
import { TrendingDown, Sparkles, ArrowUpDown, Filter } from "lucide-react";
import ProductCard from "./ProductCard";
import { fetchProducts, type Product } from "../data/products";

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
  const [error, setError] = useState("");

  // Filter & Sort states
  const [sortBy, setSortBy] = useState<"relevance" | "price_asc" | "price_desc" | "savings">("relevance");
  const [selectedBrand, setSelectedBrand] = useState<string>("all");

  useEffect(() => {
    if (overrideProducts !== null) {
      setProducts(overrideProducts);
      setLoading(false);
      setError("");
      return;
    }

    let cancelled = false;

    const loadProducts = async () => {
      // If user provided a query, search for it; otherwise load trending default "Nova"
      const queryToRun = searchQuery.trim().length >= 2 ? searchQuery.trim() : "phone";

      try {
        setLoading(true);
        setError("");

        const data = await fetchProducts(queryToRun);

        if (!cancelled) {
          setProducts(data);
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof Error
              ? err.message
              : "Something went wrong while fetching products."
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    };

    loadProducts();

    return () => {
      cancelled = true;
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
              {searchQuery
                ? `Found ${products.length} matching models across verified marketplaces.`
                : "Select any model to compare real-time prices, shipping, and availability."}
            </p>
          </div>

          <div className="flex items-center gap-2">
            {isLive ? (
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
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {filteredAndSortedProducts.map((product) => (
              <ProductCard key={product.id} product={product} />
            ))}
          </div>
        )}

        {!loading && !error && filteredAndSortedProducts.length === 0 && (
          <div className="rounded-2xl border border-slate-200 bg-white p-12 text-center">
            <h3 className="text-lg font-bold text-slate-900">
              No products found for this filter
            </h3>
            <p className="mt-2 text-sm text-slate-500">
              Try switching your brand filter or search term.
            </p>
          </div>
        )}

        <div className="mt-10 flex flex-wrap items-center justify-center gap-6 text-xs text-slate-400">
          <span>• Prices updated automatically</span>
          <span>• Out of stock offers excluded from best deal</span>
          <span>• All amounts in Indian Rupees (₹)</span>
        </div>
      </div>
    </section>
  );
}
