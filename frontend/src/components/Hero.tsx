
import { ArrowRight, ShieldCheck, TrendingDown, Zap } from "lucide-react";
import SearchBar from "./SearchBar";

interface HeroProps {
  onSearch: (query: string) => void;
}

export default function Hero({ onSearch }: HeroProps) {
  return (
    <section id="home" className="relative overflow-hidden bg-slate-50">
      <div className="pw-blob-float pointer-events-none absolute -right-32 -top-32 h-96 w-96 rounded-full bg-blue-100/70 blur-3xl" />
      <div className="pw-blob-float-slow pointer-events-none absolute -bottom-40 -left-32 h-96 w-96 rounded-full bg-indigo-100/60 blur-3xl" />

      <div className="relative mx-auto max-w-7xl px-5 pb-24 pt-20 text-center sm:pt-28 lg:px-8">
        <div className="pw-fade-up mb-7 inline-flex items-center gap-2 rounded-full border border-blue-100 bg-white px-4 py-2 text-xs font-semibold text-blue-700 shadow-sm sm:text-sm">
          <Zap size={15} />
          Smarter shopping starts here
          <ArrowRight size={14} />
        </div>

        <h1 className="pw-fade-up pw-delay-1 mx-auto max-w-4xl text-4xl font-bold leading-tight tracking-tight text-slate-950 sm:text-6xl lg:text-7xl">
          Compare prices.
          <br />
          <span className="text-blue-600">Save more money.</span>
        </h1>

        <p className="pw-fade-up pw-delay-2 mx-auto mt-6 max-w-2xl text-base leading-8 text-slate-500 sm:text-lg">
          Find the best deals across online stores. Compare products,
          discover lower prices and shop smarter without wasting time.
        </p>

        <div className="pw-fade-up pw-delay-3 mt-10">
          <SearchBar onSearch={onSearch} />
        </div>

        {/* Quick Search Chips */}
        <div className="pw-fade-up pw-delay-3 mt-5 flex flex-wrap items-center justify-center gap-2">
          <span className="text-xs font-medium text-slate-400">Popular:</span>
          {[
            "iPhone 15",
            "MacBook Air M2",
            "Sony WH-1000XM4",
            "Samsung Galaxy S24",
            "AirPods Pro",
          ].map((chip) => (
            <button
              key={chip}
              onClick={() => onSearch(chip)}
              className="rounded-full border border-slate-200 bg-white/80 px-3.5 py-1 text-xs font-semibold text-slate-700 shadow-sm backdrop-blur-sm transition hover:-translate-y-0.5 hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700"
            >
              {chip}
            </button>
          ))}
        </div>

        <div className="pw-fade-up pw-delay-4 mt-14 flex flex-wrap justify-center gap-7 text-sm text-slate-600 sm:gap-12">
          <div className="flex items-center gap-2">
            <TrendingDown className="text-blue-600" size={19} />
            Better prices
          </div>
          <div className="flex items-center gap-2">
            <ShieldCheck className="text-blue-600" size={19} />
            Smarter decisions
          </div>
          <div className="flex items-center gap-2">
            <Zap className="text-blue-600" size={19} />
            Easy comparison
          </div>
        </div>
      </div>
    </section>
  );
}
