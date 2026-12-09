import { useEffect, useState } from "react";

export default function StartupSplash() {
  const [phase, setPhase] = useState<"visible" | "exiting" | "done">(() => {
    if (
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    ) {
      return "done";
    }
    return "visible";
  });

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return;
    }

    const exitTimer = window.setTimeout(() => {
      setPhase("exiting");
    }, 950);

    const doneTimer = window.setTimeout(() => {
      setPhase("done");
    }, 1300);

    return () => {
      window.clearTimeout(exitTimer);
      window.clearTimeout(doneTimer);
    };
  }, []);

  if (phase === "done") return null;

  return (
    <div
      aria-hidden="true"
      className={`fixed inset-0 z-50 flex flex-col items-center justify-center bg-white transition-all duration-300 ease-out ${
        phase === "exiting"
          ? "pointer-events-none opacity-0 scale-[1.02]"
          : "opacity-100 scale-100"
      }`}
    >
      <div className="flex items-center gap-3">
        <div className="pw-splash-logo flex h-12 w-12 items-center justify-center rounded-2xl bg-blue-600 text-2xl font-bold text-white shadow-lg shadow-blue-600/25">
          P
        </div>
        <span className="pw-splash-word text-3xl font-bold tracking-tight text-slate-900">
          Price<span className="text-blue-600">Wise</span>
        </span>
      </div>

      <p className="pw-splash-subtitle mt-3 text-xs font-medium tracking-wide text-slate-400">
        Comparing live prices across Indian stores
      </p>

      <div className="mt-5 h-1 w-36 overflow-hidden rounded-full bg-slate-100">
        <div className="pw-splash-bar h-full w-full rounded-full bg-blue-600" />
      </div>
    </div>
  );
}
