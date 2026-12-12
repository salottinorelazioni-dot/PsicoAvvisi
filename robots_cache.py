"""Ephemeral per-regional-run robots policy cache.

Same origin + user agent only, never persisted. Refusals remain refusals;
transient transport failures are not shared. A short TTL prevents a temporary
403 from becoming a multi-day exclusion. Single-flight per origin avoids a
thundering herd of workers on shared school portals.
"""
from collections import OrderedDict
from threading import Lock
from time import monotonic

class RobotsCache:
    def __init__(self,clock=monotonic,maximum=2048):
        self.clock=clock
        self.maximum=maximum
        self.entries=OrderedDict()
        self.lock=Lock()
        self.stripes=tuple(Lock() for _ in range(64))

    def resolve(self,origin,ua,loader):
        key=(origin,ua)
        with self.stripes[hash(key)%len(self.stripes)]:
            now=self.clock()
            with self.lock:
                cached=self.entries.get(key)
                if cached and cached[0]>now:
                    self.entries.move_to_end(key)
                    _,policy,requests,error=cached
                    return policy,0,error,requests
                self.entries.pop(key,None)
            policy,requests,error=loader()
            # load_robots has already failed closed for these two responses.
            # Do not share redirect errors, 5xx, timeout or transport failures.
            ttl=300 if not error else 30 if error in (
                "robots.txt HTTP 403","robots.txt HTTP 200") else 0
            if ttl:
                with self.lock:
                    self.entries[key]=(self.clock()+ttl,policy,requests,error)
                    while len(self.entries)>self.maximum:
                        self.entries.popitem(last=False)
            return policy,requests,error,0
