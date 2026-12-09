import { useEffect, useState } from "react";
import {
  ArrowLeft,
  CheckCircle2,
  Info,
  ExternalLink,
  LoaderCircle,
  AlertCircle,
  Clock,
  Truck,
  TrendingDown,
  History,
  ShieldCheck,
} from "lucide-react";
import { Link, useLocation, useSearchParams } from "react-router-dom";
import {
  formatINR,
  fetchProductComparison,
  fetchPriceHistory,
  getProductImage,
  type Product,
  type BackendProduct,
  type ProductHistoryResponse,
} from "../data/products";
import PriceHistoryChart from "../components/PriceHistoryChart";
import PriceAlertModal from "../components/PriceAlertModal";
import { Bell } from "lucide-react";

function formatTimestamp(isoString?: string): string {
  if (!isoString) return "Recently checked";
  try {
    const date = new Date(isoString);
    const now = new Date();
    const diffHours = Math.floor(
      (now.getTime() - date.getTime()) / (1000 * 60 * 60)
    );

    if (diffHours < 1) {
      const diffMins = Math.max(
        1,
        Math.floor((now.getTime() - date.getTime()) / (1000 * 60))
      );
      return `${diffMins} min${diffMins > 1 ? "s" : ""} ago`;
    }
    if (diffHours < 24) {
      return `${diffHours} hour${diffHours > 1 ? "s" : ""} ago`;
    }
    const diffDays = Math.floor(diffHours / 24);
    return `${diffDays} day${diffDays > 1 ? "s" : ""} ago`;
  } catch {
    return "Recently checked";
  }
}

export default function ComparePage() {
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const product = location.state?.product as Product | undefined;
  const productId = product?.id || searchParams.get("id") || "";

  const [comparison, setComparison] = useState<BackendProduct | null>(null);
  const [historyData, setHistoryData] = useState<ProductHistoryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [isAlertModalOpen, setIsAlertModalOpen] = useState(false);

  useEffect(() => {
    if (!productId) {
      setLoading(false);
      return;
    }

    let cancelled = false;

    async function loadData() {
      try {
        setLoading(true);
        setError("");

        const [compData, hist] = await Promise.all([
          fetchProductComparison(productId).catch((err) => {
            // If backend comparison lookup is not found (e.g. fresh live search item not in DB),
            // fallback gracefully to the full item details already passed via route state!
            if (product?.rawItem) {
              return product.rawItem;
            }
            throw err;
          }),
          fetchPriceHistory(productId).catch(() => null),
        ]);

        if (!cancelled) {
          setComparison(compData);
          setHistoryData(hist);
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof Error
              ? err.message
              : "Something went wrong while loading prices."
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadData();

    return () => {
      cancelled = true;
    };
  }, [productId, product?.rawItem]);

  if (!productId) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center px-5 text-center">
        <h1 className="text-2xl font-bold text-slate-900">
          Product not found
        </h1>
        <p className="mt-3 text-slate-500">
          Please select a product from the homepage.
        </p>
        <Link
          to="/"
          className="mt-6 rounded-xl bg-blue-600 px-6 py-3 text-sm font-semibold text-white hover:bg-blue-700"
        >
          Back to homepage
        </Link>
      </div>
    );
  }

  const offers = comparison?.offers ?? [];

  const comparableOffers = offers.filter(
    (offer) => offer.comparable && offer.total_estimate !== null
  );

  const lowestPrice =
    comparableOffers.length > 0
      ? Math.min(
          ...comparableOffers.map((offer) => offer.total_estimate as number)
        )
      : null;

  const bestOffer = comparableOffers.find(
    (offer) => offer.total_estimate === lowestPrice
  );

  const displayImage =
    comparison?.image ||
    product?.image ||
    (comparison ? getProductImage(comparison) : "https://images.unsplash.com/photo-1526170375885-4d8ecf77b99f?w=600&auto=format&fit=crop");

  return (
    <div className="min-h-screen bg-slate-50">
      {/* Header */}
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex h-20 max-w-7xl items-center px-5 lg:px-8">
          <Link
            to="/"
            className="flex items-center gap-2 text-sm font-semibold text-slate-600 hover:text-blue-600"
          >
            <ArrowLeft size={18} />
            Back to products
          </Link>

          <span className="ml-auto text-xl font-bold text-slate-900">
            Price<span className="text-blue-600">Wise</span>
          </span>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-5 py-12 lg:px-8">
        {/* Page Heading */}
        <div>
          <p className="text-sm font-semibold uppercase tracking-widest text-blue-600">
            Product comparison & price tracker
          </p>

          <h1 className="mt-3 text-3xl font-bold text-slate-900 sm:text-4xl">
            Compare prices & availability
          </h1>

          <p className="mt-3 text-slate-500">
            Real-time price aggregation, shipping evaluation, and verified comparability.
          </p>
        </div>

        {/* Product Information */}
        <section className="pw-fade-up mt-10 grid gap-8 rounded-3xl border border-slate-200 bg-white p-6 sm:p-8 md:grid-cols-[280px_1fr]">
          <div className="flex h-72 items-center justify-center rounded-2xl bg-slate-50 p-6">
            <img
              src={displayImage}
              alt={comparison?.title ?? product?.name ?? "Product"}
              className="h-full w-full object-contain"
            />
          </div>

          <div className="flex flex-col justify-center">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-blue-50 px-3 py-1 text-xs font-semibold capitalize text-blue-600">
                {comparison?.brand ?? product?.category ?? "Marketplace"}
              </span>

              {(comparison?.is_accessory ?? product?.isAccessory) && (
                <span className="rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-700 border border-amber-200">
                  Accessory
                </span>
              )}

              {comparison?.is_sample_data === false ? (
                <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
                  <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
                  Live Marketplace Data
                </span>
              ) : (
                <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-600">
                  Verified Catalog Data
                </span>
              )}
            </div>

            <h2 className="mt-4 text-2xl font-bold text-slate-900 sm:text-3xl">
              {comparison?.title ?? product?.name ?? "Loading product details..."}
            </h2>

            {comparison?.variant && (
              <p className="mt-2 text-sm font-medium text-slate-600">
                Specification: <span className="font-semibold text-slate-900">{comparison.variant}</span>
              </p>
            )}

            {(comparison?.description ?? product?.description) && (
              <p className="mt-3 text-sm leading-relaxed text-slate-600">
                {comparison?.description ?? product?.description}
              </p>
            )}

            <div className="mt-5 grid grid-cols-1 sm:grid-cols-2 gap-4 border-t border-slate-100 pt-5">
              <div>
                <p className="text-xs uppercase tracking-wider text-slate-500 font-semibold">
                  Lowest Comparable Total Price
                </p>
                <p
                  key={loading ? "loading" : String(lowestPrice ?? "none")}
                  className="pw-price-reveal mt-1 text-3xl font-bold text-slate-900"
                >
                  {loading
                    ? "Loading..."
                    : lowestPrice !== null
                    ? formatINR(lowestPrice)
                    : "Not available"}
                </p>
                {bestOffer && (
                  <p className="mt-1 text-sm font-medium text-green-600 flex items-center gap-1">
                    <CheckCircle2 size={15} />
                    Best deal at {bestOffer.marketplace} (including shipping)
                  </p>
                )}
              </div>

              {comparison?.savings !== null &&
                comparison?.savings !== undefined &&
                comparison.savings > 0 && (
                  <div className="rounded-2xl bg-emerald-50 p-4 border border-emerald-100">
                    <p className="text-xs font-semibold uppercase tracking-wider text-emerald-800 flex items-center gap-1">
                      <TrendingDown size={15} />
                      Potential Savings
                    </p>
                    <p className="mt-1 text-2xl font-bold text-emerald-700">
                      Save {formatINR(comparison.savings)}
                    </p>
                    <p className="mt-0.5 text-xs text-emerald-600">
                      Between lowest and highest comparable marketplace offers
                    </p>
                  </div>
                )}
            </div>

            <div className="mt-6 flex flex-wrap items-center gap-4 text-xs text-slate-500">
              <span className="flex items-center gap-1.5">
                <ShieldCheck size={16} className="text-blue-600" />
                Comparable prices include shipping
              </span>
              <span className="flex items-center gap-1.5">
                <Clock size={16} className="text-blue-600" />
                Last updated {formatTimestamp(comparison?.last_checked || "")}
              </span>
            </div>
          </div>
        </section>

        {/* Marketplace Comparison */}
        <section className="mt-12">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-2xl font-bold text-slate-900">
                Marketplace Offers ({offers.length})
              </h2>
              <p className="mt-2 text-sm text-slate-500">
                Compare verified prices, shipping fees, stock status, and freshness.
              </p>
            </div>

            <div className="flex items-center gap-3">
              {comparison?.best_price && (
                <button
                  onClick={() => setIsAlertModalOpen(true)}
                  className="flex items-center gap-2 rounded-full border border-amber-200 bg-amber-50 px-4 py-2 text-xs font-bold text-amber-800 shadow-sm transition hover:bg-amber-100"
                >
                  <Bell size={14} className="text-amber-600" />
                  Track Price Drop
                </button>
              )}

              <span className="flex items-center gap-2 rounded-full bg-blue-50 px-3.5 py-1.5 text-xs font-semibold text-blue-700">
                <CheckCircle2 size={14} />
                Engine active
              </span>
            </div>
          </div>

          {/* Loading */}
          {loading && (
            <div className="mt-8 flex items-center justify-center gap-3 rounded-2xl border border-slate-200 bg-white p-12 text-slate-500">
              <LoaderCircle className="animate-spin text-blue-600" size={24} />
              Evaluating marketplace offers...
            </div>
          )}

          {/* Error */}
          {!loading && error && (
            <div className="mt-8 flex items-start gap-3 rounded-2xl border border-red-200 bg-red-50 p-6">
              <AlertCircle className="mt-0.5 shrink-0 text-red-600" />
              <div>
                <h3 className="font-semibold text-red-800">
                  Unable to load prices
                </h3>
                <p className="mt-1 text-sm text-red-700">{error}</p>
                <button
                  onClick={() => window.location.reload()}
                  className="mt-4 rounded-lg bg-red-600 px-4 py-2 text-sm font-semibold text-white hover:bg-red-700"
                >
                  Try again
                </button>
              </div>
            </div>
          )}

          {/* No Offers */}
          {!loading && !error && offers.length === 0 && (
            <div className="mt-8 rounded-2xl border border-slate-200 bg-white p-10 text-center">
              <Info className="mx-auto text-slate-400" size={30} />
              <h3 className="mt-4 font-semibold text-slate-900">
                No marketplace offers found
              </h3>
              <p className="mt-2 text-sm text-slate-500">
                There are currently no offers available for this product.
              </p>
            </div>
          )}

          {/* Marketplace Offers Cards */}
          {!loading && !error && offers.length > 0 && (
            <div className="mt-6 space-y-4">
              {offers.map((offer, index) => {
                const isBest =
                  offer.comparable &&
                  offer.total_estimate !== null &&
                  offer.total_estimate === lowestPrice;

                return (
                  <article
                    key={`${offer.marketplace}-${index}`}
                    style={{ animationDelay: `${Math.min(index, 6) * 55}ms` }}
                    className={`pw-card-enter rounded-2xl border bg-white p-6 transition duration-200 hover:-translate-y-0.5 hover:shadow-md ${
                      isBest
                        ? "border-emerald-400 ring-2 ring-emerald-100 bg-emerald-50/20"
                        : "border-slate-200"
                    }`}
                  >
                    <div className="flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
                      {/* Marketplace Details */}
                      <div className="space-y-2.5">
                        <div className="flex flex-wrap items-center gap-2.5">
                          <h3 className="text-xl font-bold text-slate-900">
                            {offer.marketplace}
                          </h3>

                          {isBest && (
                            <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-bold text-emerald-800">
                              Lowest total price
                            </span>
                          )}

                          {offer.is_live && (
                            <span className="rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-xs font-medium text-emerald-700 flex items-center gap-1">
                              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                              Live API
                            </span>
                          )}
                        </div>

                        {/* Status Pills */}
                        <div className="flex flex-wrap gap-2 pt-1">
                          {/* Stock Status */}
                          <span
                            className={`rounded-full px-3 py-1 text-xs font-semibold ${
                              offer.in_stock
                                ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                                : "bg-rose-50 text-rose-700 border border-rose-200"
                            }`}
                          >
                            {offer.in_stock ? "In Stock" : "Out of Stock"}
                          </span>

                          {/* Shipping Status */}
                          <span
                            className={`flex items-center gap-1 rounded-full px-3 py-1 text-xs font-semibold ${
                              offer.shipping_known
                                ? offer.shipping === 0
                                  ? "bg-blue-50 text-blue-700 border border-blue-200"
                                  : "bg-slate-100 text-slate-700"
                                : "bg-amber-50 text-amber-700 border border-amber-200"
                            }`}
                          >
                            <Truck size={13} />
                            {offer.shipping_known
                              ? offer.shipping === 0
                                ? "Free Delivery"
                                : `Shipping: ${formatINR(offer.shipping!)}`
                              : "Shipping Unknown"}
                          </span>

                          {/* Freshness Status */}
                          <span
                            className={`flex items-center gap-1 rounded-full px-3 py-1 text-xs font-semibold ${
                              offer.freshness_label === "live"
                                ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                                : offer.freshness_label === "recent"
                                ? "bg-slate-100 text-slate-700"
                                : "bg-amber-50 text-amber-700 border border-amber-200"
                            }`}
                          >
                            <Clock size={13} />
                            {offer.freshness_label === "live"
                              ? "Live Price"
                              : offer.freshness_label === "recent"
                              ? "Checked recently"
                              : "Price Outdated"}
                          </span>

                          {/* Comparability indicator */}
                          {!offer.comparable && (
                            <span className="rounded-full bg-slate-100 text-slate-500 px-3 py-1 text-xs font-medium">
                              Not comparable (
                              {!offer.in_stock
                                ? "out of stock"
                                : !offer.shipping_known
                                ? "unknown shipping"
                                : "stale price"}
                              )
                            </span>
                          )}
                        </div>

                        <p className="text-xs text-slate-400">
                          Last verified: {formatTimestamp(offer.checked_at)}
                        </p>
                      </div>

                      {/* Pricing Breakdown & Action */}
                      <div className="flex flex-col sm:flex-row sm:items-center gap-6 lg:text-right">
                        <div className="space-y-1">
                          <p className="text-xs text-slate-500">
                            Base product price
                          </p>
                          <p className="text-xl font-bold text-slate-900">
                            {formatINR(offer.price)}
                          </p>
                          <p className="text-xs text-slate-500">
                            + Shipping:{" "}
                            {offer.shipping_known && offer.shipping !== null
                              ? offer.shipping === 0
                                ? "Free"
                                : formatINR(offer.shipping)
                              : "Unknown (not included)"}
                          </p>
                          <div className="pt-1.5 border-t border-slate-100">
                            <span className="text-xs font-semibold text-slate-500">
                              Estimated Total:{" "}
                            </span>
                            <span className="text-lg font-extrabold text-slate-900">
                              {offer.total_estimate !== null
                                ? formatINR(offer.total_estimate)
                                : "Cannot calculate"}
                            </span>
                          </div>
                        </div>

                        <div>
                          {offer.url && offer.url !== "#" ? (
                            <a
                              href={offer.url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className={`inline-flex items-center justify-center gap-2 rounded-xl px-5 py-3 text-sm font-semibold transition ${
                                isBest
                                  ? "bg-emerald-600 text-white hover:bg-emerald-700 shadow-sm"
                                  : "bg-slate-900 text-white hover:bg-slate-800"
                              }`}
                            >
                              Visit Store
                              <ExternalLink size={15} />
                            </a>
                          ) : (
                            <button
                              disabled
                              className="inline-flex items-center justify-center rounded-xl bg-slate-100 px-5 py-3 text-sm font-medium text-slate-400 cursor-not-allowed"
                            >
                              Store Link Pending
                            </button>
                          )}
                        </div>
                      </div>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </section>

        {/* Price History Section */}
        {historyData && historyData.history && historyData.history.length > 0 && (
          <section className="mt-12 rounded-3xl border border-slate-200 bg-white p-6 sm:p-8">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <div className="flex items-center gap-2 text-sm font-semibold text-blue-600">
                  <History size={17} />
                  Price Trend Analysis
                </div>
                <h3 className="mt-2 text-2xl font-bold text-slate-900">
                  Historical Price Changes
                </h3>
                <p className="mt-1 text-sm text-slate-500">
                  Track how prices for this product have changed across marketplaces.
                </p>
              </div>

              <div className="flex items-center gap-4 text-sm">
                {historyData.lowest_recorded && (
                  <div className="rounded-xl bg-emerald-50 px-4 py-2 border border-emerald-100">
                    <span className="text-xs text-emerald-700 block">Lowest Recorded</span>
                    <span className="font-bold text-emerald-800">{formatINR(historyData.lowest_recorded)}</span>
                  </div>
                )}
                {historyData.highest_recorded && (
                  <div className="rounded-xl bg-slate-50 px-4 py-2 border border-slate-200">
                    <span className="text-xs text-slate-500 block">Highest Recorded</span>
                    <span className="font-bold text-slate-700">{formatINR(historyData.highest_recorded)}</span>
                  </div>
                )}
              </div>
            </div>

            {/* Interactive Trend Chart */}
            <PriceHistoryChart history={historyData.history} />

            {/* History Timeline */}
            <div className="mt-8 space-y-3">
              {historyData.history.map((point, idx) => (
                <div
                  key={idx}
                  className="flex items-center justify-between rounded-xl bg-slate-50 p-4 border border-slate-100"
                >
                  <div className="flex items-center gap-3">
                    <span className="h-2 w-2 rounded-full bg-blue-600" />
                    <div>
                      <p className="text-sm font-semibold text-slate-900">
                        {point.marketplace}
                      </p>
                      <p className="text-xs text-slate-400">
                        {formatTimestamp(point.timestamp)}
                      </p>
                    </div>
                  </div>

                  <div className="text-right">
                    <p className="text-base font-bold text-slate-900">
                      {formatINR(point.total ?? point.price)}
                    </p>
                    {point.shipping !== null && point.shipping > 0 && (
                      <p className="text-xs text-slate-400">
                        Includes {formatINR(point.shipping)} shipping
                      </p>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Informational Methodology Notice */}
        <div className="mt-10 flex items-start gap-3 rounded-2xl border border-blue-100 bg-blue-50/80 p-5">
          <Info className="mt-0.5 shrink-0 text-blue-600" />
          <div className="text-sm leading-6 text-slate-700">
            <h4 className="font-semibold text-slate-900">
              PriceWise Comparison Rules
            </h4>
            <p className="mt-1">
              • Total estimated price always equals base product price plus verified shipping charges.
              <br />
              • Unknown shipping costs are never treated as zero.
              <br />
              • Out-of-stock offers and stale prices older than 48 hours are automatically excluded from the lowest comparable price calculation.
            </p>
          </div>
        </div>

        {/* Price Alert Subscription Modal */}
        {comparison && (
          <PriceAlertModal
            isOpen={isAlertModalOpen}
            onClose={() => setIsAlertModalOpen(false)}
            productId={comparison.id}
            productTitle={comparison.title}
            currentPrice={comparison.best_price ?? 0}
          />
        )}
      </main>
    </div>
  );
}
