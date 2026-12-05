def safe_ratio(numerator, denominator, scale=1):
    """Calculate a ratio without dividing by zero."""

    if denominator == 0:
        return None

    return round(numerator / denominator * scale, 4)


def calculate_kpis(metrics: dict) -> dict:

    impressions = metrics["impressions"]
    clicks = metrics["clicks"]
    conversions = metrics["conversions"]
    spend = metrics["spend_usd"]

    return {
        "ctr_percent": safe_ratio(
            clicks, impressions, 100
        ),
        "conversion_rate_percent": safe_ratio(
            conversions, clicks, 100
        ),
        "cpa_usd": safe_ratio(
            spend, conversions
        ),
        "cpc_usd": safe_ratio(
            spend, clicks
        )
    }


def compare_kpis(baseline: dict, current: dict) -> dict:

    return {
        "baseline": calculate_kpis(baseline),
        "current": calculate_kpis(current)
    }