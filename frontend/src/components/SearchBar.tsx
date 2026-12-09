
import { Search } from "lucide-react";
import { useState } from "react";

interface SearchBarProps {
  onSearch: (query: string) => void;
}

export default function SearchBar({ onSearch }: SearchBarProps) {
  const [query, setQuery] = useState("");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (query.trim()) onSearch(query.trim());
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="group mx-auto flex w-full max-w-2xl items-center rounded-2xl border border-slate-200 bg-white p-2 shadow-xl shadow-blue-950/5 transition-all duration-300 focus-within:border-blue-400 focus-within:ring-4 focus-within:ring-blue-100/80 focus-within:shadow-blue-600/10"
    >
      <Search
        className="ml-3 shrink-0 text-slate-400 transition-all duration-200 group-focus-within:scale-110 group-focus-within:text-blue-600"
        size={21}
      />

      <input
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="Search any product..."
        className="min-w-0 flex-1 bg-transparent px-4 py-3 text-sm text-slate-800 outline-none placeholder:text-slate-400 sm:text-base"
      />

      <button
        type="submit"
        className="shrink-0 rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-blue-700 hover:shadow-md hover:shadow-blue-600/20 sm:px-7"
      >
        Search
      </button>
    </form>
  );
}
