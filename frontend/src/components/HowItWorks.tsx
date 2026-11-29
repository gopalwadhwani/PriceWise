
import { Search, GitCompareArrows, ShoppingBag } from "lucide-react";

const steps = [
  {
    icon: Search,
    number: "01",
    title: "Find your product",
    description: "Search by product name, upload an image or paste a product URL.",
  },
  {
    icon: GitCompareArrows,
    number: "02",
    title: "Compare prices",
    description: "Check prices and available offers across supported shopping platforms.",
  },
  {
    icon: ShoppingBag,
    number: "03",
    title: "Choose the best deal",
    description: "Find the best available offer and visit the shopping platform.",
  },
];

export default function HowItWorks() {
  return (
    <section id="how-it-works" className="py-20">
      <div className="mx-auto max-w-7xl px-5 lg:px-8">
        <div className="text-center">
          <p className="text-sm font-semibold uppercase tracking-widest text-blue-600">
            Simple process
          </p>
          <h2 className="mt-3 text-3xl font-bold text-slate-900 sm:text-4xl">
            How PriceWise works
          </h2>
        </div>

        <div className="mt-14 grid gap-10 md:grid-cols-3">
          {steps.map((step) => {
            const Icon = step.icon;

            return (
              <div key={step.number} className="text-center">
                <div className="relative mx-auto flex h-16 w-16 items-center justify-center rounded-2xl bg-blue-50 text-blue-600">
                  <Icon size={28} />
                  <span className="absolute -right-2 -top-2 rounded-full bg-blue-600 px-2 py-1 text-xs font-bold text-white">
                    {step.number}
                  </span>
                </div>

                <h3 className="mt-6 text-xl font-bold text-slate-900">
                  {step.title}
                </h3>
                <p className="mx-auto mt-3 max-w-xs text-sm leading-7 text-slate-500">
                  {step.description}
                </p>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
