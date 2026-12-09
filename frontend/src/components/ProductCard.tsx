import { ArrowUpRight, Heart } from "lucide-react";
import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { API_BASE_URL, formatINR, type Product } from "../data/products";

interface ProductCardProps {
  product: Product;
  index?: number;
}

export default function ProductCard({ product, index = 0 }: ProductCardProps) {
  const navigate = useNavigate();
  const [isSaved, setIsSaved] = useState(false);
  const [heartAnimating, setHeartAnimating] = useState(false);

  useEffect(() => {
    // Check if item is currently in localStorage wishlist
    try {
      const saved = JSON.parse(localStorage.getItem("pricewise_wishlist") || "[]");
      setIsSaved(saved.some((item: any) => item.id === product.id));
    } catch {
      // ignore
    }
  }, [product.id]);

  const toggleWishlist = async (e: React.MouseEvent) => {
    e.stopPropagation();
    setHeartAnimating(true);
    window.setTimeout(() => setHeartAnimating(false), 380);
    try {
      const saved = JSON.parse(localStorage.getItem("pricewise_wishlist") || "[]");
      let updated;
      if (isSaved) {
        updated = saved.filter((item: any) => item.id !== product.id);
        setIsSaved(false);
        // Sync to backend DB asynchronously
        fetch(`${API_BASE_URL}/api/wishlist/${encodeURIComponent(product.id)}`, {
          method: "DELETE",
        }).catch(() => {});
      } else {
        updated = [...saved, product];
        setIsSaved(true);
        // Sync to backend DB asynchronously
        fetch(`${API_BASE_URL}/api/wishlist`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(product),
        }).catch(() => {});
      }
      localStorage.setItem("pricewise_wishlist", JSON.stringify(updated));
      window.dispatchEvent(new Event("wishlist-updated"));
    } catch {
      // ignore
    }
  };

  const handleCompare = () => {
    navigate(`/compare?id=${encodeURIComponent(product.id)}`, {
      state: { product },
    });
  };

  return (
    <article
      style={{ animationDelay: `${Math.min(index, 7) * 45}ms` }}
      className="product-card pw-card-enter group relative flex flex-col justify-between overflow-hidden rounded-2xl border border-slate-200/80 bg-white transition-all duration-300 hover:-translate-y-1 hover:border-blue-200 hover:shadow-xl hover:shadow-slate-200/50"
    >
      {/* Product Image */}
      <div className="relative flex h-52 items-center justify-center bg-slate-50/70 p-5 overflow-hidden">
        {product.discount > 0 && (
          <span className="absolute left-3 top-3 rounded-full bg-emerald-100 px-3 py-1 text-xs font-bold text-emerald-800 shadow-xs">
            {product.discount}% OFF
          </span>
        )}

        <button
          onClick={toggleWishlist}
          title={isSaved ? "Remove from Watchlist" : "Save to Watchlist"}
          className={`absolute right-3 top-3 z-10 flex h-8 w-8 items-center justify-center rounded-full border transition hover:scale-110 ${
            heartAnimating ? "pw-heart-pop" : ""
          } ${
            isSaved
              ? "border-red-200 bg-red-50 text-red-500 shadow-sm"
              : "border-slate-200 bg-white/90 text-slate-400 hover:border-red-200 hover:text-red-500"
          }`}
        >
          <Heart size={16} fill={isSaved ? "currentColor" : "none"} />
        </button>

        {product.variant && (
          <span className="absolute left-3 bottom-3 rounded-md bg-white/90 backdrop-blur-sm border border-slate-200 px-2 py-0.5 text-[11px] font-medium text-slate-700">
            {product.variant}
          </span>
        )}

        <img
          src={product.image}
          alt={product.name}
          className="product-card-img h-full w-full object-contain mix-blend-multiply"
          loading="lazy"
        />
      </div>

      {/* Product Details */}
      <div className="flex flex-1 flex-col justify-between p-5">
        <div>
          <div className="flex items-center justify-between text-xs font-medium capitalize text-slate-400">
            <span>{product.category}</span>
            {product.offersCount && product.offersCount > 1 && (
              <span className="text-blue-600 font-semibold">{product.offersCount} stores</span>
            )}
          </div>

          <h3 className="mt-2 min-h-12 font-semibold text-slate-900 line-clamp-2">
            {product.name}
          </h3>
        </div>

        {/* Price Details */}
        <div className="mt-4">
          <div className="flex items-end justify-between">
            <div>
              <p className="text-[11px] text-slate-400">
                {product.is_sample_data === false ? "Live best price" : "Lowest comparable price"}
              </p>

              <p className="mt-0.5 text-xl font-bold text-slate-900">
                {product.price > 0 ? formatINR(product.price) : "Price on request"}
              </p>

              {product.originalPrice > product.price && (
                <p className="text-xs text-slate-400 line-through">
                  {formatINR(product.originalPrice)}
                </p>
              )}
            </div>

            <span className="rounded-lg bg-blue-50 px-2 py-1 text-xs font-semibold text-blue-700">
              {product.platform}
            </span>
          </div>

          {/* Compare Button */}
          <button
            type="button"
            onClick={handleCompare}
            className="group/btn mt-5 flex w-full items-center justify-center gap-2 rounded-xl border border-blue-200 py-3 text-sm font-semibold text-blue-600 transition hover:bg-blue-600 hover:text-white"
          >
            Compare prices
            <ArrowUpRight size={16} className="transition-transform duration-200 group-hover/btn:translate-x-0.5 group-hover/btn:-translate-y-0.5" />
          </button>
        </div>
      </div>
    </article>
  );
}
