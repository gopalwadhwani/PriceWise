# PriceWise – Marketplace API & Architecture Guide

PriceWise is an intelligent, multi-marketplace e-commerce price comparison engine designed to identify authentic lowest prices, verify specifications, incorporate shipping charges, detect stale offers, and analyze historical price changes.

---

## 1. Quick Start (Local Development)

### Backend Setup
1. Open a terminal in the `backend/` directory.
2. Activate the Python virtual environment:
   ```powershell
   venv\Scripts\activate
   ```
3. Start the FastAPI server:
   ```powershell
   uvicorn app.main:app --reload --port 8000
   ```
4. Access API Swagger documentation: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

### Frontend Setup
1. Open a terminal in the `frontend/` directory.
2. Run Vite dev server:
   ```bash
   npm run dev
   ```
3. Access UI: [http://localhost:5173](http://localhost:5173)

---

## 2. Supported Marketplace Integrations

### A. Flipkart Affiliate API
- **Implementation**: `backend/app/services/flipkart.py`
- **Official Documentation**: [Flipkart Affiliate Program](https://affiliate.flipkart.com)
- **API Endpoint**: `https://affiliate-api.flipkart.net/affiliate/1.0/search.json`
- **Required Headers**:
  - `Fk-Affiliate-Id`: Your tracking/affiliate ID.
  - `Fk-Affiliate-Token`: Your secret affiliate API token.
- **Configuration** in `.env`:
  ```env
  FLIPKART_AFFILIATE_ID=your_flipkart_tracking_id
  FLIPKART_AFFILIATE_TOKEN=your_flipkart_api_token
  FLIPKART_API_ENABLED=true
  ```
- **Fallback / Disabled State**: If credentials are missing, Flipkart service returns a clean disabled status without crashing or fabricating mock data.

### B. Amazon Creators / Product Advertising API 5.0 (PA-API 5.0)
- **Implementation**: `backend/app/services/amazon.py`
- **Official Documentation**: [Amazon Associates PA-API 5.0](https://affiliate-program.amazon.in)
- **Authentication**: Native AWS Signature Version 4 (SigV4) HMAC-SHA256 request signing.
- **API Endpoint**: `https://webservices.amazon.in/paapi5/searchitems`
- **Configuration** in `.env`:
  ```env
  AMAZON_ACCESS_KEY=your_aws_access_key_id
  AMAZON_SECRET_KEY=your_aws_secret_access_key
  AMAZON_PARTNER_TAG=your_associates_partner_tag_21
  AMAZON_REGION=eu-west-1
  AMAZON_HOST=webservices.amazon.in
  AMAZON_API_ENABLED=true
  ```
- **Fallback / Disabled State**: If not configured, Amazon service reports `disabled_no_credentials` and leaves queries unaffected.

---

## 3. Product Matching Engine

- **Implementation**: `backend/app/services/product_matcher.py`
- **Key Rules**:
  - **Strict Variant Conflict Check**:
    - A **128GB** smartphone is **never** matched with a **256GB** version.
    - An **8GB RAM** laptop is **never** matched with a **16GB RAM** version.
    - Brand conflicts (e.g. Apple vs Samsung) immediately evaluate to `not_a_match` with confidence `0.0`.
  - **Confidence Classification**:
    - `exact`: Confidence $\ge 0.80$ and exact specification alignment.
    - `possible`: Confidence $\ge 0.45$ with overlapping keywords and zero spec contradictions.
    - `not_a_match`: Confidence $< 0.45$ or hard conflict detected.

---

## 4. Price Comparison Engine

- **Implementation**: `backend/app/services/price_comparison.py`
- **Rules**:
  1. **Total Price**: $\text{Total} = \text{Product Price} + \text{Shipping}$.
  2. **Unknown Shipping**: Unknown shipping charges are **never** treated as free (0). Offers with unknown shipping are flagged as non-comparable for best price calculations.
  3. **Stock Verification**: Out-of-stock offers are excluded from the lowest comparable price.
  4. **Stale Prices**: Offers older than 48 hours are automatically classified as `stale` and cannot be considered the best deal.
  5. **Savings Calculation**: $\text{Savings} = \max(\text{Comparable Totals}) - \min(\text{Comparable Totals})$.

---

## 5. Storage & Database (Firestore with Dev Fallback)

- **Implementation**: `backend/app/services/storage.py`
- **Firebase Firestore Setup**:
  1. Obtain a Firebase service account JSON key from Firebase Console > Project Settings > Service accounts.
  2. Save it securely on your backend (e.g. `backend/firebase-key.json`).
  3. Configure in `.env`:
     ```env
     FIREBASE_CREDENTIALS_PATH=./firebase-key.json
     FIREBASE_PROJECT_ID=your-firebase-project-id
     ```
- **Local Development Fallback**:
  - If Firestore credentials are not configured, PriceWise automatically activates its local storage engine backed by `backend/app/local_db.json` and in-memory cache.
  - Automatically records historical price points for price tracking.

---

## 6. URL & Image Search

- **URL Search (`POST /api/search/url`)**:
  - Automatically parses Flipkart product links (extracting item slug and `pid` / FSN).
  - Automatically parses Amazon product links (extracting title slug and ASIN).
  - Executes instant comparison search across all stores.
- **Image Search (`POST /api/search/image`)**:
  - Accepts image uploads via base64 or binary data.
  - Optional Cloudinary integration (`CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`).
  - Extracts product cues and matches products.

---

## 7. Automated Test Suite

Run unit and integration tests:
```powershell
backend\venv\Scripts\python.exe -m pytest backend/tests -v
```
To run frontend build checks:
```powershell
cd frontend
npm run build
```
