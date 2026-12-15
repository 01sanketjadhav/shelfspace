from collections import OrderedDict


class LRUCache:
    def __init__(self, max_size: int = 32):
        if max_size <= 0:
            raise ValueError("max_size must be positive")
        self.max_size = max_size
        self._store: OrderedDict = OrderedDict()
        self.hits = 0
        self.misses = 0

    def get(self, key):
        if key not in self._store:
            self.misses += 1
            return None
        self.hits += 1
        self._store.move_to_end(key)
        return self._store[key]

    def put(self, key, value):
        if key in self._store:
            self._store.move_to_end(key)
        self._store[key] = value
        if len(self._store) > self.max_size:
            self._store.popitem(last=False)

    def invalidate(self):
        self._store.clear()

    def stats(self) -> dict:
        total = self.hits + self.misses
        hit_rate = round((self.hits / total) * 100, 2) if total > 0 else 0.0
        return {
            "max_size": self.max_size,
            "current_size": len(self._store),
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate_percent": hit_rate,
        }
