import { useState } from "react";
import { Bell, X, CheckCircle2, LoaderCircle } from "lucide-react";
import { API_BASE_URL, formatINR } from "../data/products";

interface PriceAlertModalProps {
  isOpen: boolean;
  onClose: () => void;
  productId: string;
  productTitle: string;
  currentPrice: number;
}

export default function PriceAlertModal({
  isOpen,
  onClose,
  productId,
  productTitle,
  currentPrice,
}: PriceAlertModalProps) {
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState<{ message: string; isError?: boolean } | null>(null);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email.trim() || !email.includes("@")) {
      setStatus({ message: "Please enter a valid email address.", isError: true });
      return;
    }

    try {
      setLoading(true);
      setStatus(null);

      const res = await fetch(`${API_BASE_URL}/api/alerts`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: email.trim(),
          product_id: productId,
          product_title: productTitle,
          current_price: currentPrice,
        }),
      });

      if (!res.ok) {
        throw new Error("Unable to save price alert. Please try again.");
      }

      const data = await res.json();
      setStatus({ message: data.message });
      setTimeout(() => {
        onClose();
        setStatus(null);
      }, 2500);
    } catch (err) {
      setStatus({
        message: err instanceof Error ? err.message : "Failed to set alert.",
        isError: true,
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="pw-backdrop-in fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
      <div className="pw-modal-in relative w-full max-w-md rounded-3xl bg-white p-6 shadow-2xl sm:p-8">
        <button
          onClick={onClose}
          className="absolute right-5 top-5 rounded-full p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
        >
          <X size={18} />
        </button>

        <div className="flex items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-amber-50 text-amber-600 border border-amber-100">
            <Bell size={24} />
          </div>
          <div>
            <h3 className="text-lg font-bold text-slate-900">Track Price Drop</h3>
            <p className="text-xs text-slate-500">Get notified when this item becomes cheaper</p>
          </div>
        </div>

        <div className="mt-5 rounded-2xl bg-slate-50 p-4 border border-slate-100">
          <p className="truncate text-xs font-semibold text-slate-800">{productTitle}</p>
          <div className="mt-1 flex items-center justify-between">
            <span className="text-xs text-slate-500">Current Best Price</span>
            <span className="text-sm font-extrabold text-blue-600">{formatINR(currentPrice)}</span>
          </div>
        </div>

        {status && (
          <div
            className={`mt-4 flex items-center gap-2 rounded-xl p-3 text-xs font-semibold ${
              status.isError ? "bg-red-50 text-red-600" : "bg-emerald-50 text-emerald-700 border border-emerald-100"
            }`}
          >
            {!status.isError && <CheckCircle2 size={16} className="shrink-0" />}
            {status.message}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700">
              Your Email Address
            </label>
            <input
              type="email"
              required
              placeholder="e.g. name@gmail.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-slate-200 px-4 py-3 text-sm focus:border-blue-500 focus:outline-none focus:ring-4 focus:ring-blue-100"
            />
            <p className="mt-1.5 text-[11px] text-slate-400">
              We'll send an email the moment this price drops below {formatINR(currentPrice)}.
            </p>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 py-3.5 text-sm font-bold text-white shadow-md shadow-blue-600/20 transition hover:bg-blue-700 disabled:opacity-50"
          >
            {loading ? (
              <>
                <LoaderCircle size={17} className="animate-spin" />
                Setting Alert...
              </>
            ) : (
              <>
                <Bell size={16} />
                Notify Me on Price Drop
              </>
            )}
          </button>
        </form>
      </div>
    </div>
  );
}
