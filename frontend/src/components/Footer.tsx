
import { ArrowUpRight } from "lucide-react";

export default function Footer() {
  return (
    <footer className="bg-slate-950 text-white">
      <div className="mx-auto grid max-w-7xl gap-12 px-5 py-16 md:grid-cols-2 lg:grid-cols-4 lg:px-8">
        <div className="lg:col-span-2">
          <h2 className="text-2xl font-bold">
            Price<span className="text-blue-400">Wise</span>
          </h2>
          <p className="mt-4 max-w-sm text-sm leading-7 text-slate-400">
            Compare prices across online shopping platforms and make
            smarter purchasing decisions.
          </p>
        </div>

        <div>
          <h3 className="font-semibold">Explore</h3>
          <div className="mt-5 flex flex-col gap-3 text-sm text-slate-400">
            <a href="#home" className="hover:text-white">Home</a>
            <a href="#trending" className="hover:text-white">Trending deals</a>
            <a href="#how-it-works" className="hover:text-white">How it works</a>
          </div>
        </div>

        <div>
          <h3 className="font-semibold">Our project</h3>
          <p className="mt-5 text-sm leading-7 text-slate-400">
            Built to make online price comparison easier, faster and
            more convenient.
          </p>
          <a href="#home" className="mt-4 inline-flex items-center gap-2 text-sm font-semibold text-blue-400">
            Back to top <ArrowUpRight size={16} />
          </a>
        </div>
      </div>

      <div className="border-t border-slate-800">
        <div className="mx-auto flex max-w-7xl flex-col justify-between gap-3 px-5 py-6 text-xs text-slate-500 sm:flex-row lg:px-8">
          <p>© {new Date().getFullYear()} PriceWise. All rights reserved.</p>
          <p>Shop smarter. Save better.</p>
        </div>
      </div>
    </footer>
  );
}
