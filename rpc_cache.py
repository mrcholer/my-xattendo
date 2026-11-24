"""Bounded single-flight cache for local WebSocket read requests."""
from collections import OrderedDict
from concurrent.futures import Future
from threading import Lock
from time import monotonic

class Cache:
    def __init__(self, limit=64):
        self.limit = limit
        self.entries = OrderedDict()
        self.pending = {}
        self.lock = Lock()
        self.generation = 0
        self.hits = self.misses = 0

    def clear(self):
        with self.lock:
            self.entries.clear()
            self.generation += 1

    def get(self, key, ttl, loader, force=False):
        with self.lock:
            generation = self.generation
            item = self.entries.get(key)
            if not force and item and item[0] > monotonic():
                self.hits += 1
                self.entries.move_to_end(key)
                return item[1]
            pending_key = (generation, key)
            future = self.pending.get(pending_key)
            owner = future is None
            if owner:
                self.misses += 1
                future = self.pending[pending_key] = Future()
            else:
                self.hits += 1
        if not owner:
            return future.result()
        try:
            value = loader()
            with self.lock:
                if self.generation == generation:
                    self.entries[key] = (monotonic() + ttl, value)
                    self.entries.move_to_end(key)
                    while len(self.entries) > self.limit:
                        self.entries.popitem(last=False)
            future.set_result(value)
            return value
        except BaseException as error:
            future.set_exception(error)
            raise
        finally:
            with self.lock:
                self.pending.pop(pending_key, None)

    def stats(self):
        with self.lock:
            return {'hits': self.hits, 'misses': self.misses, 'entries': len(self.entries), 'inflight': len(self.pending)}
