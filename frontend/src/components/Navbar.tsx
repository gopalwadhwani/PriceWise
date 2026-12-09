
import { Menu, X, Heart } from "lucide-react";
import { useState, useEffect } from "react";
import WishlistDrawer from "./WishlistDrawer";

export default function Navbar() {
  const [isWishlistOpen, setIsWishlistOpen] = useState(false);
  const [wishlistCount, setWishlistCount] = useState(0);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);

  const updateCount = () => {
    try {
      const saved = JSON.parse(localStorage.getItem("pricewise_wishlist") || "[]");
      setWishlistCount(saved.length);
    } catch {
      setWishlistCount(0);
    }
  };

  useEffect(() => {
    updateCount();
    window.addEventListener("wishlist-updated", updateCount);
    return () => window.removeEventListener("wishlist-updated", updateCount);
  }, []);

  return (
    <>
      <header className="pw-nav-enter sticky top-0 z-40 border-b border-slate-100 bg-white/95 backdrop-blur-xl">
        <nav className="mx-auto flex h-16 sm:h-20 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <a href="/" className="flex items-center gap-2">
            <div className="flex h-9 w-9 sm:h-10 sm:w-10 items-center justify-center rounded-xl bg-blue-600 text-lg sm:text-xl font-bold text-white shadow-sm">
              P
            </div>
            <span className="text-lg sm:text-xl font-bold tracking-tight text-slate-900">
              Price<span className="text-blue-600">Wise</span>
            </span>
          </a>

          {/* Desktop Links */}
          <div className="hidden items-center gap-8 text-sm font-semibold text-slate-600 md:flex">
            <a href="/" className="text-blue-600 transition hover:text-blue-700">Home</a>
            <a href="/#trending" className="transition hover:text-blue-600">Trending Deals</a>
            <a href="/#how-it-works" className="transition hover:text-blue-600">How it works</a>
          </div>

          {/* Right Action buttons */}
          <div className="flex items-center gap-2 sm:gap-3">
            <button
              onClick={() => setIsWishlistOpen(true)}
              className="flex items-center gap-1.5 sm:gap-2 rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 sm:px-4 sm:py-2 text-xs font-semibold text-slate-700 transition hover:border-red-200 hover:bg-red-50 hover:text-red-600"
            >
              <Heart size={14} className="text-red-500 fill-red-500" />
              <span className="hidden xs:inline">Watchlist</span>
              {wishlistCount > 0 && (
                <span
                  key={wishlistCount}
                  className="pw-heart-pop rounded-full bg-red-500 px-1.5 py-0.2 text-[10px] text-white"
                >
                  {wishlistCount}
                </span>
              )}
            </button>

            <button
              onClick={() => setIsMobileMenuOpen(!isMobileMenuOpen)}
              className="rounded-xl border border-slate-200 p-2 text-slate-600 hover:bg-slate-50 md:hidden"
              aria-label="Toggle navigation menu"
            >
              {isMobileMenuOpen ? <X size={20} /> : <Menu size={20} />}
            </button>
          </div>
        </nav>

        {/* Mobile Navigation Dropdown */}
        {isMobileMenuOpen && (
          <div className="pw-slide-down border-b border-slate-100 bg-white px-5 py-4 shadow-lg md:hidden">
            <div className="flex flex-col gap-3 text-sm font-semibold text-slate-700">
              <a
                href="/"
                onClick={() => setIsMobileMenuOpen(false)}
                className="rounded-lg px-3 py-2 text-blue-600 hover:bg-blue-50"
              >
                Home
              </a>
              <a
                href="/#trending"
                onClick={() => setIsMobileMenuOpen(false)}
                className="rounded-lg px-3 py-2 hover:bg-slate-50"
              >
                Trending Deals
              </a>
              <a
                href="/#how-it-works"
                onClick={() => setIsMobileMenuOpen(false)}
                className="rounded-lg px-3 py-2 hover:bg-slate-50"
              >
                How it works
              </a>
            </div>
          </div>
        )}
      </header>

      <WishlistDrawer isOpen={isWishlistOpen} onClose={() => setIsWishlistOpen(false)} />
    </>
  );
}
