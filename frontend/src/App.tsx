import { useState, useEffect } from "react";
import { BrowserRouter, Routes, Route, useLocation } from "react-router-dom";

import Navbar from "./components/Navbar";
import Hero from "./components/Hero";
import UploadSection from "./components/UploadSection";
import TrendingProducts from "./components/TrendingProducts";
import HowItWorks from "./components/HowItWorks";
import Footer from "./components/Footer";
import StartupSplash from "./components/StartupSplash";

import ComparePage from "./pages/ComparePage";
import type { Product } from "./data/products";

function ScrollToTop() {
  const { pathname } = useLocation();

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);

  return null;
}

function HomePage() {
  const [searchQuery, setSearchQuery] = useState("");
  const [injectedProducts, setInjectedProducts] = useState<Product[] | null>(null);

  const handleImageResults = (products: Product[], keywords: string) => {
    setInjectedProducts(products);
    setSearchQuery(keywords);
    const element = document.getElementById("trending");
    if (element) {
      element.scrollIntoView({ behavior: "smooth" });
    }
  };

  const handleUrlResults = (products: Product[], extractedQuery: string) => {
    setInjectedProducts(products);
    setSearchQuery(extractedQuery);
    const element = document.getElementById("trending");
    if (element) {
      element.scrollIntoView({ behavior: "smooth" });
    }
  };

  const handleHeroSearch = (query: string) => {
    setInjectedProducts(null);
    setSearchQuery(query);
    const element = document.getElementById("trending");
    if (element) {
      element.scrollIntoView({ behavior: "smooth" });
    }
  };

  return (
    <div className="min-h-screen bg-white">
      <Navbar />

      <main>
        <Hero onSearch={handleHeroSearch} />

        <UploadSection
          onImageResults={handleImageResults}
          onUrlResults={handleUrlResults}
        />

        <TrendingProducts
          searchQuery={searchQuery}
          overrideProducts={injectedProducts}
        />

        <HowItWorks />
      </main>

      <Footer />
    </div>
  );
}

function AnimatedRoutes() {
  const location = useLocation();

  return (
    <div key={location.pathname} className="pw-page-enter">
      <Routes location={location}>
        <Route path="/" element={<HomePage />} />
        <Route path="/compare" element={<ComparePage />} />
      </Routes>
    </div>
  );
}

function App() {
  return (
    <BrowserRouter>
      <StartupSplash />
      <ScrollToTop />
      <AnimatedRoutes />
    </BrowserRouter>
  );
}

export default App;
