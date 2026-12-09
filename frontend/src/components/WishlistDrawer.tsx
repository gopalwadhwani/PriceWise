import { useState, useEffect } from "react";
import { X, Trash2 } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { API_BASE_URL, formatINR, type Product } from "../data/products";

interface WishlistDrawerProps {
  isOpen: boolean;
  onClose: () => void;
}

export default function WishlistDrawer({ isOpen, onClose }: WishlistDrawerProps) {
  const [items, setItems] = useState<Product[]>([]);
  const navigate = useNavigate();

  const loadWishlist = () => {
    try {
      const saved = JSON.parse(localStorage.getItem("pricewise_wishlist") || "[]");
      setItems(saved);
    } catch {
      setItems([]);
    }
  };

  useEffect(() => {
    loadWishlist();
    window.addEventListener("wishlist-updated", loadWishlist);
    return () => window.removeEventListener("wishlist-updated", loadWishlist);
  }, []);

  const removeItem = (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    const updated = items.filter((item) => item.id !== id);
    setItems(updated);
    localStorage.setItem("pricewise_wishlist", JSON.stringify(updated));
    window.dispatchEvent(new Event("wishlist-updated"));
    fetch(`${API_BASE_URL}/api/wishlist/${encodeURIComponent(id)}`, {
      method: "DELETE",
    }).catch(() => {});
  };

  const handleOpenCompare = (product: Product) => {
    onClose();
    navigate(`/compare?id=${encodeURIComponent(product.id)}`, {
      state: { product },
    });
  };

  if (!isOpen) return null;

  return (
    <div className="pw-backdrop-in fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-sm">
      <div className="pw-drawer-in relative flex h-full w-full max-w-md flex-col bg-white shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-100 p-5">
          <div className="flex items-center gap-2">
            <h2 className="text-lg font-bold text-slate-900">My Watchlist</h2>
            <span className="rounded-full bg-blue-100 px-2 py-0.5 text-xs font-semibold text-blue-700">
              {items.length}
            </span>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            <X size={20} />
          </button>
        </div>

        {/* Content list */}
        <div className="flex-1 overflow-y-auto p-5">
          {items.length === 0 ? (
            <div className="flex h-64 flex-col items-center justify-center text-center">
              <div className="flex h-16 w-16 items-center justify-center rounded-full bg-slate-100 text-slate-400">
                ❤️
              </div>
              <h3 className="mt-4 font-semibold text-slate-900">Your watchlist is empty</h3>
              <p className="mt-1 text-xs text-slate-500">
                Click the heart icon on any product card to track its price!
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              {items.map((item) => (
                <div
                  key={item.id}
                  onClick={() => handleOpenCompare(item)}
                  className="group flex cursor-pointer items-center gap-4 rounded-xl border border-slate-100 bg-slate-50/50 p-3 transition hover:border-blue-200 hover:bg-blue-50/30"
                >
                  <img
                    src={item.image}
                    alt={item.name}
                    className="h-16 w-16 rounded-lg bg-white object-contain p-1 border border-slate-100"
                  />
                  <div className="flex-1 min-w-0">
                    <h4 className="truncate text-sm font-semibold text-slate-900 group-hover:text-blue-600">
                      {item.name}
                    </h4>
                    <p className="mt-1 text-sm font-bold text-slate-900">
                      {formatINR(item.price)}
                    </p>
                    <p className="text-xs text-slate-400">Best at {item.platform}</p>
                  </div>
                  <button
                    onClick={(e) => removeItem(item.id, e)}
                    className="p-2 text-slate-300 hover:text-red-500"
                    title="Remove from watchlist"
                  >
                    <Trash2 size={16} />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
