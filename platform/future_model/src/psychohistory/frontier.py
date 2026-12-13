"""Session-local authenticated chart cells. No authority or result cache."""

import hmac
from secrets import token_bytes

from .contracts import canonical


class Frontier:
    def __init__(self):
        self._key = token_bytes(32)
        self.cells = {}
        self.hits = self.misses = 0

    def begin(self, sources):
        self.live = {canonical(t.describe()) for t in sources}
        if not isinstance(self.cells, dict):
            self.cells = {}
        self.cells = {
            k: v
            for k, v in self.cells.items()
            if isinstance(k, tuple) and len(k) == 3 and k[1] in self.live
        }

    def read(self, source, args, compute):
        key = ("chart/1", canonical(source.describe()), args)

        def seal(value):
            return hmac.digest(self._key, canonical((key, value)).encode(), "sha256")

        try:
            raw, tag = self.cells[key]
            if (
                isinstance(raw, tuple)
                and isinstance(tag, bytes)
                and hmac.compare_digest(tag, seal(raw))
            ):
                self.hits += 1
                return list(raw)
        except (KeyError, ValueError, TypeError, RecursionError):
            pass
        self.misses += 1
        value = tuple(compute(*args))
        if len(self.cells) < 512 and key[1] in self.live:
            self.cells[key] = (value, seal(value))
        return list(value)
