from __future__ import annotations

from datetime import datetime, timezone
from threading import Lock


class MonitoringService:
    def __init__(self) -> None:
        self._lock = Lock()
        self._counters: dict[str, int] = {}
        self._request_stats: dict[str, dict[str, float]] = {}

    def increment(self, key: str, amount: int = 1) -> None:
        if amount == 0:
            return
        with self._lock:
            self._counters[key] = int(self._counters.get(key, 0)) + int(amount)

    def observe_request(self, method: str, path: str, status_code: int, latency_ms: float) -> None:
        route_key = f"{method.upper()} {path}"
        safe_latency_ms = max(float(latency_ms or 0.0), 0.0)
        safe_status_code = int(status_code)
        with self._lock:
            bucket = self._request_stats.setdefault(
                route_key,
                {
                    "count": 0.0,
                    "error_count": 0.0,
                    "client_error_count": 0.0,
                    "server_error_count": 0.0,
                    "total_latency_ms": 0.0,
                    "max_latency_ms": 0.0,
                },
            )
            bucket["count"] += 1.0
            if safe_status_code >= 400:
                bucket["error_count"] += 1.0
            if 400 <= safe_status_code < 500:
                bucket["client_error_count"] += 1.0
            if safe_status_code >= 500:
                bucket["server_error_count"] += 1.0
            bucket["total_latency_ms"] += safe_latency_ms
            if safe_latency_ms > bucket["max_latency_ms"]:
                bucket["max_latency_ms"] = safe_latency_ms

    def snapshot(self) -> dict:
        with self._lock:
            counters = {key: int(value) for key, value in self._counters.items()}
            request_stats = {
                key: {
                    "count": int(values["count"]),
                    "error_count": int(values["error_count"]),
                    "client_error_count": int(values.get("client_error_count", 0)),
                    "server_error_count": int(values.get("server_error_count", 0)),
                    "avg_latency_ms": round(
                        (values["total_latency_ms"] / values["count"]) if values["count"] > 0 else 0.0,
                        2,
                    ),
                    "max_latency_ms": round(float(values["max_latency_ms"]), 2),
                }
                for key, values in self._request_stats.items()
            }

        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "counters": counters,
            "request_stats": request_stats,
        }


monitoring_service = MonitoringService()
