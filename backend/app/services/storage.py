
import json
import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional

from ..config import settings
from ..data import PRODUCTS as INITIAL_SEED_PRODUCTS

logger = logging.getLogger("pricewise.storage")


class StorageService:
    """
    Unified storage service supporting Firebase Cloud Firestore with automatic
    local development fallback (JSON file + in-memory store).
    """

    def __init__(self):
        self.firestore_client = None
        self.is_firestore_active = False
        self.local_db_path = Path(__file__).resolve().parent.parent / "local_db.json"
        self._memory_products: Dict[str, Dict[str, Any]] = {}
        self._memory_history: Dict[str, List[Dict[str, Any]]] = {}
        self._memory_wishlist: List[Dict[str, Any]] = []
        self._memory_alerts: List[Dict[str, Any]] = []

        self._init_firestore()
        if not self.is_firestore_active:
            self._init_local_db()

    def _init_firestore(self):
        """Attempt to initialize Google Cloud Firestore."""
        cred_path = settings.FIREBASE_CREDENTIALS_PATH
        if not cred_path or not Path(cred_path).exists():
            logger.info("Firestore credentials not specified or file not found. Using local store.")
            return

        try:
            import firebase_admin
            from firebase_admin import credentials, firestore

            if not firebase_admin._apps:
                cred = credentials.Certificate(cred_path)
                firebase_admin.initialize_app(cred, {
                    "projectId": settings.FIREBASE_PROJECT_ID
                })

            self.firestore_client = firestore.client()
            self.is_firestore_active = True
            logger.info("Firebase Cloud Firestore successfully connected.")

        except ImportError:
            logger.warning("firebase-admin package not installed. Firestore disabled.")
        except Exception as e:
            logger.error(f"Error connecting to Firestore: {e}")

    def _init_local_db(self):
        """Initialize local JSON database and refresh sample products."""
        now = datetime.now(timezone.utc)

        if self.local_db_path.exists():
            try:
                with open(self.local_db_path, "r", encoding="utf-8") as f:
                    data = json.load(f)

                self._memory_products = data.get("products", {})
                self._memory_history = data.get("history", {})
                self._memory_wishlist = data.get("wishlist", [])
                self._memory_alerts = data.get("alerts", [])

                if self._memory_products:
                    # Refresh existing sample products without deleting history.
                    for p in INITIAL_SEED_PRODUCTS:
                        pid = p["id"]

                        if pid in self._memory_products:
                            self._memory_products[pid].update(p)
                        else:
                            self._memory_products[pid] = dict(p)

                    self._save_local_file()
                    return

            except Exception as e:
                logger.warning(f"Could not read local_db.json: {e}")

        # Seed initial products if the database is empty.
        for p in INITIAL_SEED_PRODUCTS:
            pid = p["id"]
            self._memory_products[pid] = dict(p)

            self._memory_history[pid] = [
                {
                    "timestamp": (now - timedelta(days=14)).isoformat(),
                    "marketplace": p["offers"][0]["marketplace"],
                    "price": p["offers"][0]["price"] * 1.05,
                    "shipping": p["offers"][0]["shipping"],
                    "total": (p["offers"][0]["price"] * 1.05)
                    + (p["offers"][0]["shipping"] or 0),
                },
                {
                    "timestamp": (now - timedelta(days=7)).isoformat(),
                    "marketplace": p["offers"][0]["marketplace"],
                    "price": p["offers"][0]["price"] * 1.02,
                    "shipping": p["offers"][0]["shipping"],
                    "total": (p["offers"][0]["price"] * 1.02)
                    + (p["offers"][0]["shipping"] or 0),
                },
                {
                    "timestamp": now.isoformat(),
                    "marketplace": p["offers"][0]["marketplace"],
                    "price": p["offers"][0]["price"],
                    "shipping": p["offers"][0]["shipping"],
                    "total": p["offers"][0]["price"]
                    + (p["offers"][0]["shipping"] or 0),
                },
            ]

        self._save_local_file()

    def _save_local_file(self):
        try:
            with open(self.local_db_path, "w", encoding="utf-8") as f:
                json.dump({
                    "products": self._memory_products,
                    "history": self._memory_history,
                    "wishlist": self._memory_wishlist,
                    "alerts": self._memory_alerts,
                }, f, indent=2)
        except Exception as e:
            logger.error(f"Error persisting local_db.json: {e}")

    def get_status(self) -> Dict[str, Any]:
        if self.is_firestore_active:
            return {
                "engine": "Firebase Cloud Firestore",
                "connected": True,
                "project_id": settings.FIREBASE_PROJECT_ID,
            }

        return {
            "engine": "Local In-Memory / JSON File",
            "connected": True,
            "path": str(self.local_db_path),
            "total_products": len(self._memory_products),
        }

    def get_all_products(self) -> List[Dict[str, Any]]:
        if self.is_firestore_active:
            try:
                docs = self.firestore_client.collection("products").stream()
                return [doc.to_dict() for doc in docs]
            except Exception as e:
                logger.error(f"Firestore get_all_products error: {e}")

        return list(self._memory_products.values())

    def get_product(self, product_id: str) -> Optional[Dict[str, Any]]:
        if self.is_firestore_active:
            try:
                doc = self.firestore_client.collection("products").document(product_id).get()
                if doc.exists:
                    return doc.to_dict()
            except Exception as e:
                logger.error(f"Firestore get_product error: {e}")

        return self._memory_products.get(product_id)

    def save_product(self, product: Dict[str, Any]):
        product_id = product["id"]
        product["updated_at"] = datetime.now(timezone.utc).isoformat()

        if self.is_firestore_active:
            try:
                self.firestore_client.collection("products").document(product_id).set(
                    product, merge=True
                )
            except Exception as e:
                logger.error(f"Firestore save_product error: {e}")

        self._memory_products[product_id] = product
        self._save_local_file()

    def record_price_history(
        self,
        product_id: str,
        marketplace: str,
        price: float,
        shipping: Optional[float] = None
    ):
        now = datetime.now(timezone.utc)
        total = (price + shipping) if shipping is not None else None

        # Deduplication: skip if the same marketplace already has a record
        # from within the last hour with the same price.
        existing = self._memory_history.get(product_id, [])
        one_hour_ago = now - timedelta(hours=1)
        for past in reversed(existing):
            try:
                past_time = datetime.fromisoformat(past["timestamp"])
                if past_time.tzinfo is None:
                    past_time = past_time.replace(tzinfo=timezone.utc)
            except Exception:
                continue
            if past_time < one_hour_ago:
                # We've gone past the 1-hour window; no duplicate found
                break
            if past.get("marketplace") == marketplace and past.get("price") == price:
                # Identical record already exists within the last hour — skip
                logger.debug(
                    f"Skipping duplicate price history for {product_id} "
                    f"({marketplace} ₹{price}) — recorded within the last hour."
                )
                return

        point = {
            "timestamp": now.isoformat(),
            "marketplace": marketplace,
            "price": price,
            "shipping": shipping,
            "total": total,
        }

        if self.is_firestore_active:
            try:
                self.firestore_client.collection("products").document(
                    product_id
                ).collection("history").add(point)
            except Exception as e:
                logger.error(f"Firestore record_price_history error: {e}")

        if product_id not in self._memory_history:
            self._memory_history[product_id] = []

        self._memory_history[product_id].append(point)
        self._save_local_file()

    def get_price_history(self, product_id: str) -> List[Dict[str, Any]]:
        if self.is_firestore_active:
            try:
                history_ref = (
                    self.firestore_client.collection("products")
                    .document(product_id)
                    .collection("history")
                    .order_by("timestamp")
                    .stream()
                )
                return [h.to_dict() for h in history_ref]
            except Exception as e:
                logger.error(f"Firestore get_price_history error: {e}")

        return self._memory_history.get(product_id, [])

    def get_wishlist(self) -> List[Dict[str, Any]]:
        return list(self._memory_wishlist)

    def add_to_wishlist(self, item: Dict[str, Any]) -> List[Dict[str, Any]]:
        prod_id = item.get("id")
        # Check if already in wishlist
        if not any(w.get("id") == prod_id for w in self._memory_wishlist):
            item["saved_at"] = datetime.now(timezone.utc).isoformat()
            self._memory_wishlist.append(item)
            self._save_local_file()
        return self._memory_wishlist

    def remove_from_wishlist(self, product_id: str) -> List[Dict[str, Any]]:
        self._memory_wishlist = [w for w in self._memory_wishlist if w.get("id") != product_id]
        self._save_local_file()
        return self._memory_wishlist

    def save_alert(self, alert_data: Dict[str, Any]) -> Dict[str, Any]:
        """Save a user price drop alert."""
        alert_data["created_at"] = datetime.now(timezone.utc).isoformat()
        alert_data["active"] = True

        # Avoid exact duplicate email + product_id
        for a in self._memory_alerts:
            if a.get("email") == alert_data.get("email") and a.get("product_id") == alert_data.get("product_id"):
                a.update(alert_data)
                self._save_local_file()
                return a

        self._memory_alerts.append(alert_data)
        self._save_local_file()
        return alert_data

    def get_alerts(self, product_id: Optional[str] = None) -> List[Dict[str, Any]]:
        if product_id:
            return [a for a in self._memory_alerts if a.get("product_id") == product_id and a.get("active", True)]
        return list(self._memory_alerts)


storage_service = StorageService()
