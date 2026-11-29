import { ImagePlus, Link2, UploadCloud, LoaderCircle, CheckCircle2, AlertCircle } from "lucide-react";
import { useRef, useState } from "react";
import { searchByUrl, searchByImage, type Product } from "../data/products";

interface UploadSectionProps {
  onImageResults?: (products: Product[], keywords: string) => void;
  onUrlResults?: (products: Product[], extractedQuery: string, marketplace: string) => void;
}

export default function UploadSection({
  onImageResults,
  onUrlResults,
}: UploadSectionProps) {
  const fileRef = useRef<HTMLInputElement>(null);
  const [url, setUrl] = useState("");
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);

  // Status states
  const [imageLoading, setImageLoading] = useState(false);
  const [imageStatus, setImageStatus] = useState<{ message: string; isError?: boolean } | null>(null);

  const [urlLoading, setUrlLoading] = useState(false);
  const [urlStatus, setUrlStatus] = useState<{ message: string; isError?: boolean } | null>(null);

  const handleFile = async (file?: File) => {
    if (!file || !file.type.startsWith("image/")) return;

    try {
      setImageLoading(true);
      setImageStatus({ message: `Analyzing ${file.name}...` });
      setPreviewUrl(URL.createObjectURL(file));

      const res = await searchByImage(file);
      setImageStatus({
        message: `Extracted keywords: "${res.keywords}". Found ${res.products.length} matching products.`,
      });

      if (onImageResults) {
        onImageResults(res.products, res.keywords);
      }
    } catch (err) {
      setImageStatus({
        message: err instanceof Error ? err.message : "Failed to analyze image.",
        isError: true,
      });
    } finally {
      setImageLoading(false);
    }
  };

  const handleUrlSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!url.trim()) return;

    try {
      setUrlLoading(true);
      setUrlStatus({ message: "Connecting to PriceWise URL extractor..." });

      const res = await searchByUrl(url.trim());
      const results = (res.search_result?.results || []).map((item) => {
        const availablePrices = item.offers
          .filter((offer) => offer.comparable && offer.total_estimate !== null)
          .map((offer) => offer.total_estimate as number);
        const highestPrice = Math.max(item.best_price ?? 0, ...availablePrices);

        return {
          id: item.id,
          name: item.title,
          category: item.brand,
          variant: item.variant,
          image: item.image || "https://images.unsplash.com/photo-1526170375885-4d8ecf77b99f?w=600&auto=format&fit=crop",
          price: item.best_price ?? 0,
          originalPrice: highestPrice,
          platform: item.best_marketplace ?? "Price unavailable",
          discount: highestPrice > 0 && item.best_price !== null
            ? Math.round(((highestPrice - item.best_price) / highestPrice) * 100)
            : 0,
          is_sample_data: item.is_sample_data,
        };
      });

      setUrlStatus({
        message: `Identified ${res.detected_marketplace ?? "Store"} product ("${res.extracted_query}"). Found ${results.length} offers.`,
      });

      if (onUrlResults && res.extracted_query) {
        onUrlResults(results, res.extracted_query, res.detected_marketplace ?? "Marketplace");
      }
    } catch (err) {
      setUrlStatus({
        message: err instanceof Error ? err.message : "Failed to extract product from URL.",
        isError: true,
      });
    } finally {
      setUrlLoading(false);
    }
  };

  return (
    <section className="mx-auto max-w-7xl px-5 py-20 lg:px-8">
      <div className="mb-10 text-center">
        <p className="text-sm font-semibold uppercase tracking-widest text-blue-600">
          Smart Product Discovery
        </p>
        <h2 className="mt-3 text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">
          Find a product your way
        </h2>
        <p className="mt-3 text-slate-500">
          Search by product name, upload an image, or paste a Flipkart / Amazon product link.
        </p>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        {/* Image Upload Box */}
        <div
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            handleFile(e.dataTransfer.files[0]);
          }}
          className="flex flex-col justify-between rounded-3xl border-2 border-dashed border-blue-200 bg-blue-50/50 p-8 text-center transition hover:border-blue-400 sm:p-10"
        >
          <div>
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-100 text-blue-600">
              <ImagePlus size={27} />
            </div>
            <h3 className="mt-5 text-xl font-bold text-slate-900">
              Upload product image
            </h3>
            <p className="mt-2 text-sm text-slate-500">
              Drag and drop an image or browse your device to match products.
            </p>

            {previewUrl && (
              <div className="mt-4 flex justify-center">
                <img
                  src={previewUrl}
                  alt="Upload preview"
                  className="h-24 w-24 object-contain rounded-xl border border-blue-200 bg-white p-2"
                />
              </div>
            )}
          </div>

          <div className="mt-6">
            <input
              ref={fileRef}
              type="file"
              accept="image/*"
              className="hidden"
              onChange={(e) => handleFile(e.target.files?.[0])}
            />

            <button
              onClick={() => fileRef.current?.click()}
              disabled={imageLoading}
              className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-6 py-3 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
            >
              {imageLoading ? (
                <>
                  <LoaderCircle className="animate-spin" size={17} />
                  Analyzing image...
                </>
              ) : (
                <>
                  <UploadCloud size={17} />
                  Choose image
                </>
              )}
            </button>

            {imageStatus && (
              <div
                className={`mt-4 flex items-center justify-center gap-2 text-xs font-medium ${
                  imageStatus.isError ? "text-red-600" : "text-emerald-700"
                }`}
              >
                {imageStatus.isError ? (
                  <AlertCircle size={15} />
                ) : (
                  <CheckCircle2 size={15} />
                )}
                {imageStatus.message}
              </div>
            )}
          </div>
        </div>

        {/* URL Submission Box */}
        <div className="flex flex-col justify-between rounded-3xl border border-slate-200 bg-white p-8 shadow-sm sm:p-10">
          <div>
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
              <Link2 size={27} />
            </div>
            <h3 className="mt-5 text-xl font-bold text-slate-900">
              Paste product URL
            </h3>
            <p className="mt-2 text-sm text-slate-500">
              Paste a Flipkart (p/itm... or ?pid=...) or Amazon (dp/ASIN...) link.
            </p>
          </div>

          <div className="mt-6">
            <form onSubmit={handleUrlSubmit} className="flex flex-col gap-3 sm:flex-row">
              <input
                type="url"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="https://www.flipkart.com/... or https://www.amazon.in/..."
                className="min-w-0 flex-1 rounded-xl border border-slate-200 px-4 py-3 text-sm outline-none focus:border-blue-400 focus:ring-1 focus:ring-blue-400"
                required
              />
              <button
                type="submit"
                disabled={urlLoading}
                className="shrink-0 rounded-xl bg-slate-900 px-5 py-3 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-60 flex items-center justify-center gap-2"
              >
                {urlLoading ? (
                  <>
                    <LoaderCircle className="animate-spin" size={16} />
                    Extracting...
                  </>
                ) : (
                  "Compare"
                )}
              </button>
            </form>

            {urlStatus && (
              <div
                className={`mt-4 flex items-center gap-2 text-xs font-medium ${
                  urlStatus.isError ? "text-red-600" : "text-emerald-700"
                }`}
              >
                {urlStatus.isError ? (
                  <AlertCircle size={15} />
                ) : (
                  <CheckCircle2 size={15} />
                )}
                {urlStatus.message}
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
