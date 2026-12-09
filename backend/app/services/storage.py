
import json
import logging
import os
import threading
import time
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
        self._lock = threading.RLock()
        self._file_lock = threading.Lock()
        self._memory_products: Dict[str, Dict[str, Any]] = {}
        self._memory_history: Dict[str, List[Dict[str, Any]]] = {}
        self._memory_wishlist: List[Dict[str, Any]] = []
        self._memory_alerts: List[Dict[str, Any]] = []
        self._firestore_products_loaded_at: float = 0.0
        self._firestore_wishlist_loaded_at: float = 0.0
        self._firestore_alerts_loaded_at: float = 0.0
        self._firestore_cache_ttl: float = 300.0
        self._firestore_backoff_until: float = 0.0

        self._init_local_db()
        self._init_firestore()

    def _init_firestore(self):
        """Attempt to initialize Google Cloud Firestore."""
        cred_path = settings.FIREBASE_CREDENTIALS_PATH
        if not cred_path:
            logger.info("Firestore credentials not specified. Using local store.")
            return

        resolved_path = Path(cred_path)
        if not resolved_path.exists():
            # Also try relative to backend/ directory when launched from workspace root
            backend_relative = Path(__file__).resolve().parent.parent.parent / cred_path
            if backend_relative.exists():
                resolved_path = backend_relative
            else:
                logger.info("Firestore credentials file not found. Using local store.")
                return

        try:
            import firebase_admin
            from firebase_admin import credentials, firestore

            if not firebase_admin._apps:
                cred = credentials.Certificate(str(resolved_path))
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
        tmp_path = self.local_db_path.with_suffix(".tmp")
        with self._file_lock:
            try:
                with self._lock:
                    payload = {
                        "products": dict(self._memory_products),
                        "history": dict(self._memory_history),
                        "wishlist": list(self._memory_wishlist),
                        "alerts": list(self._memory_alerts),
                    }
                with open(tmp_path, "w", encoding="utf-8") as f:
                    json.dump(payload, f, indent=2)
                os.replace(tmp_path, self.local_db_path)
            except Exception as e:
                logger.error(f"Error persisting local_db.json: {e}")
            finally:
                if tmp_path.exists():
                    try:
                        tmp_path.unlink()
                    except OSError:
                        pass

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
            now = time.monotonic()
            with self._lock:
                cache_valid = (
                    (now < self._firestore_backoff_until)
                    or (
                        bool(self._memory_products)
                        and (now - self._firestore_products_loaded_at) < self._firestore_cache_ttl
                    )
                )
                if cache_valid:
                    return list(self._memory_products.values())

            try:
                docs = self.firestore_client.collection("products").stream(timeout=2.5, retry=None)
                loaded: Dict[str, Dict[str, Any]] = {}
                for doc in docs:
                    item = doc.to_dict()
                    if item and item.get("id"):
                        loaded[item["id"]] = item
                with self._lock:
                    if loaded:
                        self._memory_products.update(loaded)
                    self._firestore_products_loaded_at = time.monotonic()
                    return list(self._memory_products.values())
            except Exception as e:
                logger.warning(f"Firestore get_all_products unavailable, using local store: {e}")
                with self._lock:
                    self._firestore_backoff_until = time.monotonic() + 300.0
                    self._firestore_products_loaded_at = time.monotonic()

        with self._lock:
            return list(self._memory_products.values())

    def get_product(self, product_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            cached = self._memory_products.get(product_id)
        if cached is not None:
            return cached

        if self.is_firestore_active and time.monotonic() >= self._firestore_backoff_until:
            try:
                doc = self.firestore_client.collection("products").document(product_id).get(timeout=2.5, retry=None)
                if doc.exists:
                    data = doc.to_dict()
                    if data:
                        with self._lock:
                            self._memory_products[product_id] = data
                    return data
            except Exception as e:
                logger.warning(f"Firestore get_product error: {e}")
                with self._lock:
                    self._firestore_backoff_until = time.monotonic() + 300.0

        return None

    def save_product(self, product: Dict[str, Any]):
        self.save_products_batch([product], background_persist=False)

    def save_products_batch(self, products: List[Dict[str, Any]], background_persist: bool = True):
        """Persist multiple products in a single disk/Firestore batch without stalling search."""
        if not products:
            return

        now_iso = datetime.now(timezone.utc).isoformat()
        prepared: List[Dict[str, Any]] = []
        with self._lock:
            for prod in products:
                pid = prod.get("id")
                if not pid:
                    continue
                item = dict(prod)
                item["updated_at"] = now_iso
                self._memory_products[pid] = item
                prepared.append(item)

        if not prepared:
            return

        def _flush():
            if self.is_firestore_active and self.firestore_client is not None:
                try:
                    # Firestore batch writes support up to 500 operations per batch
                    for idx in range(0, len(prepared), 450):
                        batch = self.firestore_client.batch()
                        for item in prepared[idx:idx + 450]:
                            doc_ref = self.firestore_client.collection("products").document(item["id"])
                            batch.set(doc_ref, item, merge=True)
                        batch.commit()
                except Exception as e:
                    logger.error(f"Firestore save_products_batch error: {e}")
            else:
                self._save_local_file()

        if background_persist:
            threading.Thread(target=_flush, daemon=True).start()
        else:
            _flush()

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
        if self.is_firestore_active and time.monotonic() >= self._firestore_backoff_until:
            try:
                history_ref = (
                    self.firestore_client.collection("products")
                    .document(product_id)
                    .collection("history")
                    .order_by("timestamp")
                    .stream(timeout=2.5, retry=None)
                )
                return [h.to_dict() for h in history_ref]
            except Exception as e:
                logger.warning(f"Firestore get_price_history error: {e}")
                with self._lock:
                    self._firestore_backoff_until = time.monotonic() + 300.0

        return self._memory_history.get(product_id, [])

    def _alert_doc_id(self, product_id: str, email: str) -> str:
        raw = f"{product_id}__{email}".lower()
        return "".join(ch if ch.isalnum() or ch in ("_", "-", ".") else "_" for ch in raw)[:180]

    def get_wishlist(self) -> List[Dict[str, Any]]:
        if self.is_firestore_active and time.monotonic() >= self._firestore_backoff_until:
            now = time.monotonic()
            if (now - self._firestore_wishlist_loaded_at) >= self._firestore_cache_ttl:
                try:
                    docs = self.firestore_client.collection("wishlist").stream(timeout=2.5, retry=None)
                    loaded = [doc.to_dict() for doc in docs if doc.to_dict() and doc.to_dict().get("id")]
                    with self._lock:
                        if loaded:
                            self._memory_wishlist = loaded
                        self._firestore_wishlist_loaded_at = time.monotonic()
                except Exception as e:
                    logger.warning(f"Firestore get_wishlist error: {e}")
                    with self._lock:
                        self._firestore_backoff_until = time.monotonic() + 300.0

        with self._lock:
            return list(self._memory_wishlist)

    def add_to_wishlist(self, item: Dict[str, Any]) -> List[Dict[str, Any]]:
        prod_id = item.get("id")
        if not prod_id:
            return self.get_wishlist()

        added_item: Optional[Dict[str, Any]] = None
        with self._lock:
            if not any(w.get("id") == prod_id for w in self._memory_wishlist):
                added_item = dict(item)
                added_item["saved_at"] = datetime.now(timezone.utc).isoformat()
                self._memory_wishlist.append(added_item)
                self._firestore_wishlist_loaded_at = time.monotonic()
            snapshot = list(self._memory_wishlist)

        if added_item is not None:
            if self.is_firestore_active and time.monotonic() >= self._firestore_backoff_until:
                def _persist_fs():
                    try:
                        self.firestore_client.collection("wishlist").document(str(prod_id)).set(
                            added_item, merge=True
                        )
                    except Exception as e:
                        logger.warning(f"Firestore add_to_wishlist error: {e}")
                threading.Thread(target=_persist_fs, daemon=True).start()
            self._save_local_file()

        return snapshot

    def remove_from_wishlist(self, product_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            self._memory_wishlist = [w for w in self._memory_wishlist if w.get("id") != product_id]
            snapshot = list(self._memory_wishlist)

        if self.is_firestore_active and time.monotonic() >= self._firestore_backoff_until:
            def _delete_fs():
                try:
                    self.firestore_client.collection("wishlist").document(str(product_id)).delete()
                except Exception as e:
                    logger.warning(f"Firestore remove_from_wishlist error: {e}")
            threading.Thread(target=_delete_fs, daemon=True).start()

        self._save_local_file()
        return snapshot

    def save_alert(self, alert_data: Dict[str, Any]) -> Dict[str, Any]:
        """Save a user price drop alert (persists to Firestore + local fallback)."""
        payload = dict(alert_data)
        payload["created_at"] = datetime.now(timezone.utc).isoformat()
        payload["active"] = True
        doc_id = self._alert_doc_id(str(payload.get("product_id", "")), str(payload.get("email", "")))

        saved_record: Dict[str, Any] = payload
        with self._lock:
            updated_existing = False
            for a in self._memory_alerts:
                if a.get("email") == payload.get("email") and a.get("product_id") == payload.get("product_id"):
                    a.update(payload)
                    saved_record = dict(a)
                    updated_existing = True
                    break
            if not updated_existing:
                self._memory_alerts.append(payload)
            self._firestore_alerts_loaded_at = time.monotonic()

        if self.is_firestore_active and time.monotonic() >= self._firestore_backoff_until:
            def _persist_alert():
                try:
                    self.firestore_client.collection("alerts").document(doc_id).set(saved_record, merge=True)
                except Exception as e:
                    logger.warning(f"Firestore save_alert error: {e}")
            threading.Thread(target=_persist_alert, daemon=True).start()

        self._save_local_file()
        return saved_record

    def get_alerts(self, product_id: Optional[str] = None) -> List[Dict[str, Any]]:
        if self.is_firestore_active and time.monotonic() >= self._firestore_backoff_until:
            now = time.monotonic()
            if (now - self._firestore_alerts_loaded_at) >= self._firestore_cache_ttl:
                try:
                    docs = self.firestore_client.collection("alerts").stream(timeout=2.5, retry=None)
                    loaded = [doc.to_dict() for doc in docs if doc.to_dict() and doc.to_dict().get("product_id")]
                    with self._lock:
                        if loaded:
                            self._memory_alerts = loaded
                        self._firestore_alerts_loaded_at = time.monotonic()
                except Exception as e:
                    logger.warning(f"Firestore get_alerts error: {e}")
                    with self._lock:
                        self._firestore_backoff_until = time.monotonic() + 300.0

        with self._lock:
            if product_id:
                return [
                    a for a in self._memory_alerts
                    if a.get("product_id") == product_id and a.get("active", True)
                ]
            return list(self._memory_alerts)

    def mark_alert_notified(self, product_id: str, email: str, notified_price: float) -> None:
        now_iso = datetime.now(timezone.utc).isoformat()
        updated_record: Optional[Dict[str, Any]] = None
        with self._lock:
            for a in self._memory_alerts:
                if a.get("product_id") == product_id and a.get("email") == email:
                    a["last_notified_price"] = notified_price
                    a["last_notified_at"] = now_iso
                    updated_record = dict(a)
                    break

        if updated_record is not None:
            if self.is_firestore_active and time.monotonic() >= self._firestore_backoff_until:
                doc_id = self._alert_doc_id(product_id, email)
                def _persist():
                    try:
                        self.firestore_client.collection("alerts").document(doc_id).set(updated_record, merge=True)
                    except Exception as e:
                        logger.warning(f"Firestore mark_alert_notified error: {e}")
                threading.Thread(target=_persist, daemon=True).start()
            self._save_local_file()


storage_service = StorageService()
