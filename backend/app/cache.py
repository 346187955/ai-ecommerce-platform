"""缓存层：优先 Redis，不可用时自动降级为进程内 TTL 缓存。"""
from __future__ import annotations

import json
import threading
import time
from typing import Any

from .config import settings

try:
    import redis as _redis_lib
except ImportError:
    _redis_lib = None


class MemoryCache:
    def __init__(self) -> None:
        self._data: dict[str, tuple[float, Any]] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> Any:
        with self._lock:
            item = self._data.get(key)
            if not item:
                return None
            expires, value = item
            if expires < time.time():
                self._data.pop(key, None)
                return None
            return value

    def set(self, key: str, value: Any, ttl: int | None = None) -> bool:
        with self._lock:
            self._data[key] = (time.time() + (ttl or settings.CACHE_TTL), value)
            return True

    def delete(self, key: str) -> int:
        with self._lock:
            return 1 if self._data.pop(key, None) is not None else 0

    def incr(self, key: str) -> int:
        with self._lock:
            val = self.get(key) or 0
            val = int(val) + 1
            self.set(key, val)
            return val

    def clear_prefix(self, prefix: str) -> int:
        with self._lock:
            keys = [k for k in self._data if k.startswith(prefix)]
            for k in keys:
                self._data.pop(k, None)
            return len(keys)


class RedisCache:
    def __init__(self, url: str) -> None:
        self.client = _redis_lib.Redis.from_url(url, socket_connect_timeout=0.5, socket_timeout=0.5)

    def get(self, key: str) -> Any:
        raw = self.client.get(key)
        return json.loads(raw) if raw else None

    def set(self, key: str, value: Any, ttl: int | None = None) -> bool:
        return bool(self.client.setex(key, ttl or settings.CACHE_TTL, json.dumps(value, ensure_ascii=False)))

    def delete(self, key: str) -> int:
        return int(self.client.delete(key))

    def incr(self, key: str) -> int:
        return int(self.client.incr(key))

    def clear_prefix(self, prefix: str) -> int:
        keys = list(self.client.scan_iter(f"{prefix}*"))
        return int(self.client.delete(*keys)) if keys else 0


def _create_cache():
    if _redis_lib is not None and settings.REDIS_URL:
        try:
            client = RedisCache(settings.REDIS_URL)
            client.client.ping()
            return client, "redis"
        except Exception:
            pass
    return MemoryCache(), "memory"


cache, CACHE_BACKEND = _create_cache()
