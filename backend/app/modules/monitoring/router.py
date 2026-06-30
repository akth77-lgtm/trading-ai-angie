from __future__ import annotations

from fastapi import APIRouter

from app.modules.angie_engine.autopilot import autopilot_service
from app.modules.monitoring.service import monitoring_service

router = APIRouter()


@router.get("/metrics")
def get_metrics() -> dict:
    snapshot = monitoring_service.snapshot()
    counters = snapshot.get("counters", {})
    request_stats = snapshot.get("request_stats", {})
    autopilot_status = autopilot_service.status()
    autopilot_last_error = str(autopilot_status.last_error or "").strip() or None

    order_requests = [
        {
            "route": key,
            **stats,
        }
        for key, stats in request_stats.items()
        if " /order-executor/" in key
    ]
    order_errors_total = sum(int(row.get("error_count", 0)) for row in order_requests)
    order_client_errors_total = sum(int(row.get("client_error_count", 0)) for row in order_requests)
    order_server_errors_total = sum(int(row.get("server_error_count", 0)) for row in order_requests)
    order_requests_total = sum(int(row.get("count", 0)) for row in order_requests)
    order_avg_latency_ms = 0.0
    order_max_latency_ms = 0.0
    if order_requests_total > 0:
        weighted_sum = sum(float(row.get("avg_latency_ms", 0.0)) * int(row.get("count", 0)) for row in order_requests)
        order_avg_latency_ms = round(weighted_sum / order_requests_total, 2)
        order_max_latency_ms = round(
            max(float(row.get("max_latency_ms", 0.0)) for row in order_requests),
            2,
        )

    order_request_stats = sorted(order_requests, key=lambda row: (-int(row.get("count", 0)), row.get("route", "")))
    slowest_order_route = None
    if order_request_stats:
        slowest_order_route = max(order_request_stats, key=lambda row: float(row.get("max_latency_ms", 0.0)))

    key_metrics = {
        "autopilot_cycles_total": int(counters.get("autopilot.cycles_total", 0)),
        "autopilot_cycle_errors_total": int(counters.get("autopilot.cycles_error_total", 0)),
        "trade_blocked_total": int(counters.get("autopilot.trade_blocked_total", 0)),
        "readiness_fail_total": int(counters.get("autopilot.readiness_fail_total", 0)),
        "order_api_requests_total": int(order_requests_total),
        "order_api_errors_total": int(order_errors_total),
        "order_api_client_errors_total": int(order_client_errors_total),
        "order_api_server_errors_total": int(order_server_errors_total),
        "order_api_avg_latency_ms": float(order_avg_latency_ms),
        "order_api_max_latency_ms": float(order_max_latency_ms),
    }

    alerts: list[dict] = []
    if key_metrics["readiness_fail_total"] > 0:
        alerts.append(
            {
                "id": "readiness-fails",
                "severity": "warning",
                "message": "Autopilot readiness failures detected",
                "value": key_metrics["readiness_fail_total"],
                "threshold": 1,
            }
        )
    if autopilot_last_error:
        alerts.append(
            {
                "id": "autopilot-cycle-errors",
                "severity": "danger",
                "message": "Autopilot cycle errors detected",
                "value": key_metrics["autopilot_cycle_errors_total"],
                "threshold": 1,
                "error": autopilot_last_error,
            }
        )
    if key_metrics["order_api_server_errors_total"] > 0:
        alerts.append(
            {
                "id": "order-api-server-errors",
                "severity": "danger",
                "message": "Order API server errors detected",
                "value": key_metrics["order_api_server_errors_total"],
                "threshold": 1,
            }
        )
    if key_metrics["order_api_client_errors_total"] > 0:
        alerts.append(
            {
                "id": "order-api-client-errors",
                "severity": "warning",
                "message": "Order API client errors detected",
                "value": key_metrics["order_api_client_errors_total"],
                "threshold": 1,
            }
        )
    if key_metrics["order_api_avg_latency_ms"] >= 1500:
        alerts.append(
            {
                "id": "order-api-latency",
                "severity": "warning",
                "message": "Order API average latency is high",
                "value": key_metrics["order_api_avg_latency_ms"],
                "threshold": 1500,
            }
        )
    if slowest_order_route and float(slowest_order_route.get("max_latency_ms", 0.0)) >= 2000:
        alerts.append(
            {
                "id": "order-api-slowest-route",
                "severity": "warning",
                "message": "A slow Order API route was detected",
                "value": round(float(slowest_order_route.get("max_latency_ms", 0.0)), 2),
                "threshold": 2000,
                "route": slowest_order_route.get("route"),
            }
        )

    return {
        "generated_at": snapshot.get("generated_at"),
        "key_metrics": key_metrics,
        "alerts": alerts,
        "request_stats": request_stats,
        "order_request_stats": order_request_stats,
    }
