"""Per-IP rate limits for running InterviewAssist as a public preview.

One middleware, so the routes stay untouched. Applies only when PREVIEW_LIMITS=1, which the container sets.
The daily cap on model calls is separate and lives in llm_factory.py.
"""
import re
import threading
import time
from collections import defaultdict, deque

from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

# (method, path, per IP per minute, per IP per day)
RULES = [
    ("POST", r"/api/profile/resume", 3, 15),
    ("POST", r"/api/jobs/draft-criteria", 4, 20),
    ("POST", r"/api/(jobs|applications)/[^/]+/screen", 6, 40),
    ("POST", r"/api/openings/[^/]+/apply", 6, 30),
    ("POST", r"/api/demo", 3, 15),
    ("POST", r"/api/register", 5, 20),
    ("POST", r"/api/login", 10, None),
    ("POST", r"/api/jobs", 6, 40),
]
DEFAULT_PER_MINUTE = 120


class _Windows:
    def __init__(self):
        self.lock = threading.Lock()
        self.hits: dict[tuple, deque] = defaultdict(deque)

    def allow(self, key: tuple, limit: int, window: float) -> bool:
        now = time.monotonic()
        with self.lock:
            q = self.hits[key]
            while q and now - q[0] > window:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            return True


class PreviewLimits(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.windows = _Windows()

    async def dispatch(self, request, call_next):
        path, method = request.url.path, request.method
        if not path.startswith("/api/"):
            return await call_next(request)
        ip = request.client.host if request.client else "unknown"

        if not self.windows.allow((ip, "*"), DEFAULT_PER_MINUTE, 60):
            return _too_many()
        for m, pattern, per_min, per_day in RULES:
            if method == m and re.fullmatch(pattern, path):
                if not self.windows.allow((ip, pattern, "min"), per_min, 60):
                    return _too_many()
                if per_day and not self.windows.allow((ip, pattern, "day"), per_day, 86400):
                    return _too_many("You've hit today's limit for that on this demo. Try again tomorrow.")
                break
        return await call_next(request)


def _too_many(msg="Too many requests from you just now. Give it a minute."):
    return JSONResponse({"detail": msg}, status_code=429)
