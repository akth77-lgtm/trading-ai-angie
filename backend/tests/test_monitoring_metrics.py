def test_monitoring_metrics_endpoint_shape(client) -> None:
    response = client.get("/monitoring/metrics")
    assert response.status_code == 200

    payload = response.json()
    assert "generated_at" in payload
    assert "key_metrics" in payload
    assert "alerts" in payload
    assert "request_stats" in payload

    key_metrics = payload["key_metrics"]
    assert "autopilot_cycles_total" in key_metrics
    assert "autopilot_cycle_errors_total" in key_metrics
    assert "trade_blocked_total" in key_metrics
    assert "readiness_fail_total" in key_metrics
    assert "order_api_requests_total" in key_metrics
    assert "order_api_errors_total" in key_metrics
    assert "order_api_client_errors_total" in key_metrics
    assert "order_api_server_errors_total" in key_metrics
    assert "order_api_avg_latency_ms" in key_metrics
    assert "order_api_max_latency_ms" in key_metrics
    assert "order_request_stats" in payload
