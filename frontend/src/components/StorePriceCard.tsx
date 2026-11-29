
import { ExternalLink, ShoppingBag } from "lucide-react";

interface StorePriceCardProps {
  store: string;
  description: string;
  available: boolean;
  price?: number;
  isBest?: boolean;
  url?: string;
}

export default function StorePriceCard({
  store,
  description,
  available,
  price,
  isBest = false,
  url,
}: StorePriceCardProps) {
  return (
    <div className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-5 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-center gap-4">
        <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-slate-100 text-slate-600">
          <ShoppingBag size={23} />
        </div>

        <div>
          <h3 className="font-bold text-slate-900">{store}</h3>
          <p className="mt-1 text-xs text-slate-500">{description}</p>
        </div>
      </div>

      <div className="flex items-center justify-between gap-4 sm:justify-end">
        <div>
          {available && price !== undefined ? (
            <>
              <p className="text-lg font-bold text-slate-900">
                ${price.toLocaleString("en-US")}
              </p>
              {isBest && (
                <span className="text-xs font-semibold text-green-600">
                  Best price
                </span>
              )}
            </>
          ) : (
            <span className="text-sm font-medium text-slate-400">
              Price unavailable
            </span>
          )}
        </div>

        {available && url ? (
          <a
            href={url}
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-3 text-xs font-semibold text-white hover:bg-blue-700"
          >
            Visit store <ExternalLink size={14} />
          </a>
        ) : (
          <span className="rounded-xl bg-slate-100 px-4 py-3 text-xs font-semibold text-slate-500">
            Coming soon
          </span>
        )}
      </div>
    </div>
  );
}
