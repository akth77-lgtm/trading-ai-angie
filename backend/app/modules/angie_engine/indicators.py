from __future__ import annotations

from collections.abc import Sequence


def _as_float_series(values: Sequence[float | int]) -> list[float]:
    series: list[float] = []
    for value in values:
        try:
            f = float(value)
        except (TypeError, ValueError):
            continue
        if f <= 0:
            continue
        series.append(f)
    return series


def compute_rsi(closes: Sequence[float | int], period: int = 14) -> float | None:
    """Compute a simple RSI from a close-price series.

    Expects closes ordered from oldest to newest.

    If the requested ``period`` is longer than the available price history,
    the effective period is reduced so that it fits into the series, as long
    as there are at least two valid points. This avoids always returning
    ``None`` when callers work with short lookback windows (مثل إعدادات Angie
    الحالية في التشغيل الآلي).
    """
    series = _as_float_series(closes)
    # Need at least two prices to measure a change.
    if len(series) < 2:
        return None

    # Clamp period into a valid range based on available data.
    if period <= 0 or period >= len(series):
        period = len(series) - 1

    gains: list[float] = []
    losses: list[float] = []
    for prev, curr in zip(series[:-1], series[1:]):
        change = curr - prev
        if change > 0:
            gains.append(change)
            losses.append(0.0)
        else:
            gains.append(0.0)
            losses.append(-change)

    if len(gains) < period:
        return None

    avg_gain = sum(gains[-period:]) / period
    avg_loss = sum(losses[-period:]) / period
    if avg_loss == 0:
        if avg_gain == 0:
            return None
        return 100.0

    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def compute_atr_pct(closes: Sequence[float | int], *, last_price: float, period: int = 14) -> float | None:
    """Approximate ATR as average close-to-close range, returned as pct of price.

    Expects closes ordered from oldest to newest.

    Like :func:`compute_rsi`, the effective period is automatically reduced
    when callers provide a short history window, as long as there are at
    least two valid prices and ``last_price`` is positive.
    """
    series = _as_float_series(closes)
    if last_price <= 0 or len(series) < 2:
        return None

    # Clamp period into a valid range based on available data.
    if period <= 0 or period >= len(series):
        period = len(series) - 1

    ranges: list[float] = []
    for prev, curr in zip(series[:-1], series[1:]):
        ranges.append(abs(curr - prev))

    if len(ranges) < period:
        return None

    atr = sum(ranges[-period:]) / period
    return atr / last_price


def compute_bollinger_bands(
    closes: Sequence[float | int],
    *,
    period: int = 20,
    num_std: float = 2.0,
) -> tuple[float, float, float] | None:
    """Compute simple Bollinger Bands (middle, upper, lower).

    Expects closes ordered from oldest to newest.
    Returns (middle, upper, lower) or None if insufficient data.
    """
    series = _as_float_series(closes)
    if period <= 1 or len(series) < period:
        return None

    window = series[-period:]
    middle = sum(window) / float(len(window))
    if middle <= 0:
        return None

    mean = middle
    variance = sum((value - mean) ** 2 for value in window) / float(len(window))
    std_dev = variance ** 0.5
    upper = middle + num_std * std_dev
    lower = middle - num_std * std_dev
    return middle, upper, lower
