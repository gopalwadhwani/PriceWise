import copy
import threading
import time
from collections import OrderedDict
from typing import Any, Callable, Dict, Optional, Tuple


def normalize_query(query: str) -> str:
    """Normalize a search query for consistent cache keys and deduplication."""
    return " ".join(query.strip().lower().split())


class TTLCache:
    """Thread-safe bounded in-memory TTL cache with LRU eviction."""

    def __init__(self, max_entries: int = 256, default_ttl: float = 300.0):
        self.max_entries = max_entries
        self.default_ttl = default_ttl
        self._store: "OrderedDict[str, Tuple[float, Any]]" = OrderedDict()
        self._lock = threading.RLock()

    def get(self, key: str) -> Optional[Any]:
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            expires_at, value = entry
            if now >= expires_at:
                del self._store[key]
                return None
            self._store.move_to_end(key)
            return copy.deepcopy(value)

    def set(self, key: str, value: Any, ttl: Optional[float] = None) -> None:
        ttl_sec = self.default_ttl if ttl is None else ttl
        expires_at = time.monotonic() + ttl_sec
        with self._lock:
            self._store[key] = (expires_at, copy.deepcopy(value))
            self._store.move_to_end(key)
            while len(self._store) > self.max_entries:
                self._store.popitem(last=False)

    def delete(self, key: str) -> None:
        with self._lock:
            self._store.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


class MarketplaceCircuitBreaker:
    """
    Tracks transient failures, rate limits (429), and auth errors per marketplace
    adapter so unhealthy or quota-exhausted APIs fail fast instead of slowing searches.
    """

    def __init__(self):
        self._lock = threading.RLock()
        self._open_until: Dict[str, Tuple[float, str]] = {}
        self._consecutive_failures: Dict[str, int] = {}

    def is_open(self, source: str) -> Tuple[bool, Optional[str]]:
        now = time.monotonic()
        with self._lock:
            state = self._open_until.get(source)
            if state is None:
                return False, None
            until, reason = state
            if now >= until:
                del self._open_until[source]
                return False, None
            return True, reason

    def record_success(self, source: str) -> None:
        with self._lock:
            self._consecutive_failures[source] = 0
            self._open_until.pop(source, None)

    def record_rate_limit(self, source: str, cooldown_seconds: float = 180.0, reason: str = "rate_limited") -> None:
        with self._lock:
            self._open_until[source] = (time.monotonic() + cooldown_seconds, reason)

    def record_auth_error(self, source: str, cooldown_seconds: float = 300.0) -> None:
        with self._lock:
            self._open_until[source] = (time.monotonic() + cooldown_seconds, "auth_failed")

    def record_failure(self, source: str, threshold: int = 2, cooldown_seconds: float = 30.0) -> None:
        with self._lock:
            count = self._consecutive_failures.get(source, 0) + 1
            self._consecutive_failures[source] = count
            if count >= threshold:
                self._open_until[source] = (time.monotonic() + cooldown_seconds, "temporarily_unavailable")

    def reset(self, source: Optional[str] = None) -> None:
        with self._lock:
            if source is None:
                self._open_until.clear()
                self._consecutive_failures.clear()
            else:
                self._open_until.pop(source, None)
                self._consecutive_failures.pop(source, None)

    def get_open_reasons(self) -> Dict[str, str]:
        now = time.monotonic()
        with self._lock:
            return {
                src: reason
                for src, (until, reason) in self._open_until.items()
                if now < until
            }


class InFlightCoordinator:
    """
    Deduplicates concurrent identical synchronous search calls so only one upstream
    execution runs per normalized key while concurrent callers share the result.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._inflight: Dict[str, Dict[str, Any]] = {}

    def run_once(self, key: str, fn: Callable[[], Any]) -> Any:
        with self._lock:
            existing = self._inflight.get(key)
            if existing is None:
                existing = {
                    "event": threading.Event(),
                    "result": None,
                    "error": None,
                }
                self._inflight[key] = existing
                is_leader = True
            else:
                is_leader = False

        if not is_leader:
            existing["event"].wait(timeout=15.0)
            if existing["error"] is not None:
                raise existing["error"]
            return copy.deepcopy(existing["result"])

        try:
            result = fn()
            existing["result"] = result
            return copy.deepcopy(result)
        except Exception as exc:
            existing["error"] = exc
            raise
        finally:
            existing["event"].set()
            with self._lock:
                if self._inflight.get(key) is existing:
                    del self._inflight[key]


# Shared application instances
search_response_cache = TTLCache(max_entries=200, default_ttl=180.0)
adapter_result_cache = TTLCache(max_entries=400, default_ttl=300.0)
marketplace_circuit_breaker = MarketplaceCircuitBreaker()
search_inflight = InFlightCoordinator()
