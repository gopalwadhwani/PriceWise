# PriceWise 🛍️ – Real-Time E-Commerce Price Comparison Engine

[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/Frontend-React%20%7C%20TypeScript-61DAFB.svg?logo=react&logoColor=black)](https://react.dev)
[![Tailwind CSS](https://img.shields.io/badge/Styling-Tailwind%20CSS-38B2AC.svg?logo=tailwind-css&logoColor=white)](https://tailwindcss.com)
[![Firebase Firestore](https://img.shields.io/badge/Database-Cloud%20Firestore-FFA611.svg?logo=firebase&logoColor=white)](https://firebase.google.com)
[![Cloudinary](https://img.shields.io/badge/Media-Cloudinary%20CDN-3448C5.svg?logo=cloudinary&logoColor=white)](https://cloudinary.com)
[![Tests](https://img.shields.io/badge/Tests-20%2F20%20Passing-success.svg)](https://docs.pytest.org)

> **PriceWise** is an intelligent, multi-store price comparison engine that aggregates authentic, real-time prices across **Amazon India** and top Indian retailers (Flipkart, Croma, Reliance Digital, etc.). It verifies technical specifications, isolates product variants (e.g., 128GB vs 256GB), factors in verified shipping costs, and tracks historical price changes to highlight genuine lowest deals.

---

## 🌟 Key Features

- **⚡ Live Multi-Marketplace Aggregation**: Queries Amazon India (`amazon.in`) and Indian retail platforms in real time with genuine prices in Indian Rupees (₹).
- **🧠 Strict Product Matching & Spec Isolation**: Ensures fair comparison by matching brand, model, RAM, storage, and color attributes. Never confuses a 128GB phone with a 256GB model.
- **🚚 Accurate Total Price Comparison**: Evaluates `Total Price = Base Price + Verified Shipping`. Automatically excludes out-of-stock items and stale prices (> 48h) from the best price crown.
- **📈 Interactive 30-Day Price History Chart**: Visual SVG trend curve on the comparison page with interactive point inspection and highest/lowest price milestones.
- **🔔 Price Drop Email Alerts**: Users can subscribe with their email to receive notification dispatches whenever a product's price drops below its current rate.
- **❤️ Watchlist / Saved Items**: Save favorite products with a heart icon; manage and review deals in a responsive slide-over drawer synced with the database.
- **🏷️ Filter & Sort Toolbar**: Instant client-side sorting by **Price: Low to High**, **Price: High to Low**, and **Highest Savings**, plus dynamic **Brand Filter Pills** (Apple, Samsung, Sony, etc.).
- **📸 Cloudinary-Powered Image Search**: Drag & drop or upload product pictures; images are securely hosted on Cloudinary, keywords are extracted, and live comparison results load automatically.
- **🔗 Product URL Search**: Paste direct Amazon or Flipkart product links to instantly extract identifiers and load multi-store deals.
- **🔥 Cloud Firestore Database**: Fully integrated with Google Cloud Firestore for persistent storage of products, history, watchlists, and price alerts.
- **📱 Fully Responsive UX**: Optimized for mobile phones (with hamburger menu), tablets, and widescreen desktops.

---

## 🔄 Project Architecture & Data Flow

```mermaid
flowchart TD
    User([User in Browser]) -->|1. Keyword / URL / Image| FE[React + Vite Frontend]
    
    subgraph Frontend [Client Layer]
        FE --> Hero[Hero Quick Chips]
        FE --> SearchBar[Search Bar / Filters]
        FE --> UploadBox[URL & Image Dropzone]
        FE --> Watchlist[Watchlist Drawer]
    end

    FE -->|2. REST API / HTTPX| BE[FastAPI Backend Engine]

    subgraph Backend [Backend Core]
        BE --> PM[Product Matcher & Spec Engine]
        BE --> CE[Price Comparison Evaluator]
        BE --> Router{Search Pipeline}
        
        Router -->|Live Query| R_AMZ[Amazon India API]
        Router -->|Live Query| R_MKT[Indian Retailers Multi-Market API]
        Router -->|Image CDN| CDN[Cloudinary Media CDN]
    end

    subgraph Storage [Database Layer]
        BE --> FS[(Firebase Cloud Firestore)]
        FS --> Col1[products collection]
        FS --> Col2[history collection]
        FS --> Col3[wishlist collection]
        FS --> Col4[alerts collection]
    end

    BE -->|3. Normalized Multi-Store Offers| FE
    FE -->|4. Interactive UI| User
```

### Detailed Search Flow:
1. **Query Input**: The user searches via text query, product URL, or image upload.
2. **Parallel Live Retrieval**: The backend asynchronously queries live Amazon India and Indian multi-store endpoints.
3. **Spec Verification**: `product_matcher.py` tokenizes titles and extracts RAM, storage, and color attributes, preventing mismatched variants from combining.
4. **Price Evaluation**: `price_comparison.py` calculates the effective total price (base + shipping), checks stock availability and timestamp freshness, and computes savings.
5. **Persistence**: Discovered products, price snapshots, and history points are persisted into Cloud Firestore.
6. **Result Rendering**: The frontend displays real store cards, highlights the lowest comparable deal, and plots historical price trends.

---

## 🛠️ Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Lucide React, React Router |
| **Backend** | Python 3.13, FastAPI, Uvicorn, HTTPX, Pydantic, python-dotenv |
| **APIs** | RapidAPI Real-Time Amazon India & Multi-Marketplace Product Search |
| **Database** | Firebase Cloud Firestore (`firebase-admin`), Local JSON dev fallback |
| **Media Storage** | Cloudinary CDN SDK |
| **Testing** | Pytest (20/20 unit and integration tests) |

---

## 🚀 Quick Start (Local Setup)

### Prerequisites
- **Node.js** (v18+)
- **Python** (v3.10+)
- **Git**

### 1. Clone the Repository
```bash
git clone https://github.com/gopalwadhwani/PriceWise.git
cd PriceWise
```

### 2. Backend Setup
```bash
cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# Mac/Linux:
# source venv/bin/activate

# Install dependencies
pip install fastapi uvicorn httpx pydantic python-dotenv pytest cloudinary firebase-admin
```

Create a `.env` file in the `backend/` directory:
```env
DEBUG=true

# RapidAPI (Amazon India & Multi-Retailer Live Data)
RAPIDAPI_KEY=your_rapidapi_key_here
RAPIDAPI_AMAZON_ENABLED=true

# Firebase Cloud Firestore (Optional - uses local JSON fallback if omitted)
FIREBASE_CREDENTIALS_PATH=./firebase_credentials.json
FIREBASE_PROJECT_ID=your_project_id

# Cloudinary (Image Search)
CLOUDINARY_CLOUD_NAME=your_cloud_name
CLOUDINARY_API_KEY=your_api_key
CLOUDINARY_API_SECRET=your_api_secret

STALE_AFTER_HOURS=48
```

Start the backend server:
```bash
python -m uvicorn app.main:app --reload --port 8000
```
- Interactive Swagger API docs: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- Health status: [http://127.0.0.1:8000/api/health](http://127.0.0.1:8000/api/health)

### 3. Frontend Setup
In a new terminal window:
```bash
cd frontend

# Install packages
npm install

# Start Vite development server
npm run dev
```
Open **[http://localhost:5173](http://localhost:5173)** in your browser!

---

## 🧪 Running Automated Tests

Run the full backend test suite covering API endpoints, variant filtering, shipping logic, and URL extractors:

```bash
cd backend
python -m pytest tests -v
```
**Result:** `20 passed in 0.7s` ✅

To run the frontend TypeScript type check:
```bash
cd frontend
npx tsc --noEmit
```

---

## 📂 Project Directory Structure

```text
pricecompare/
├── backend/
│   ├── app/
│   │   ├── services/
│   │   │   ├── rapid_amazon.py      # Real-Time Amazon India live adapter
│   │   │   ├── multi_market.py      # Indian retailers live adapter
│   │   │   ├── product_matcher.py   # Spec extraction & variant conflict checks
│   │   │   ├── price_comparison.py  # Shipping calculation & lowest price engine
│   │   │   ├── email_notifier.py    # Price drop alert email dispatcher
│   │   │   ├── image_search.py      # Cloudinary upload & keyword detection
│   │   │   ├── storage.py           # Firebase Firestore & local JSON storage
│   │   │   └── url_extractor.py     # Amazon/Flipkart URL parser
│   │   ├── config.py                # Environment configuration loader
│   │   ├── main.py                  # FastAPI application & API endpoints
│   │   ├── models.py                # Pydantic schemas for requests & responses
│   │   └── search.py                # Aggregation & comparison orchestrator
│   └── tests/                       # 20 automated unit & integration tests
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── Navbar.tsx           # Responsive header & Watchlist counter
│   │   │   ├── Hero.tsx             # Search bar & Quick Popular search chips
│   │   │   ├── ProductCard.tsx      # Card UI with price badge & heart toggle
│   │   │   ├── TrendingProducts.tsx # Product grid with Brand & Sort controls
│   │   │   ├── WishlistDrawer.tsx   # Slide-over saved products panel
│   │   │   ├── PriceHistoryChart.tsx# Interactive SVG 30-day price trend curve
│   │   │   ├── PriceAlertModal.tsx  # Price drop email alert subscription modal
│   │   │   └── UploadSection.tsx    # Drag-and-drop image & URL input
│   │   ├── pages/
│   │   │   └── ComparePage.tsx      # Comprehensive multi-store comparison view
│   │   └── data/
│   │       └── products.ts          # Frontend API client & types
│   └── package.json
│
├── .gitignore                       # Enterprise-grade secrets & cache exclusion
└── README.md                        # Documentation
```

---

## 🛡️ Security & Privacy

- **No Secrets in Frontend**: Zero API keys, private keys, or tokens are exposed to the client bundle.
- **Strict `.gitignore`**: Environment files (`.env`), Firebase service account private keys (`*.json`), and database dumps are permanently blocked from Git tracking.
- **CORS Configured**: Restricted to authorized origins to prevent cross-site request abuse.

---

## 📜 License

This project is licensed under the [MIT License](LICENSE).
