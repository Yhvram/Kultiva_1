"""Bound public writes on the single-process Render service."""
from collections import OrderedDict, deque
from threading import Lock
from time import monotonic

LIMITS = {
    "/api/v1/developer/controls": 10,
    "/api/v1/developer/farms": 10,
    "/api/v1/developer/assign": 10,
    "/api/v1/developer/crop": 10,
    "/api/v1/auth/signup": 10,
    "/api/v1/auth/login": 30,
    "/api/v1/auth/external": 30,
    "/api/v1/auth/resend-code": 10,
    "/api/v1/auth/request-link": 10,
    "/api/v1/auth/verify-email": 20,
    "/api/v1/auth/complete-link": 10,
    "/api/v1/auth/mfa/enable": 10,
    "/api/v1/auth/password/change": 10,
    "/api/v1/terrasense/proposals": 10,
    "/api/v1/inquiries": 10,
}


class WriteLimiter:
    def __init__(self):
        self.sources = OrderedDict()
        self.total = deque()
        self.lock = Lock()

    def allow(self, path, source):
        limit = LIMITS.get(path)
        if not limit:
            return True
        with self.lock:
            now = monotonic()
            key = (path, source)
            recent = self.sources.setdefault(key, deque())
            self.sources.move_to_end(key)
            if len(self.sources) > 4096:
                self.sources.popitem(last=False)
            for queue in (recent, self.total):
                while queue and queue[0] <= now - 60:
                    queue.popleft()
            if len(recent) >= limit or len(self.total) >= 300:
                return False
            recent.append(now)
            self.total.append(now)
            return True
