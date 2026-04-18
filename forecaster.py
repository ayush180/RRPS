"""
forecaster.py — The Cover Prediction Engine.

This is where the actual forecasting happens. The approach is a weighted
multi-factor model — think of it as a set of multipliers that stack on
top of a base value:

    predicted_covers = base × day_of_week × weather × event × season × trend

Each factor is a coefficient that the system learns to adjust over time.
No neural networks, no gradient descent library — just transparent math
that a restaurant manager can actually understand when you explain it.

Why not use sklearn or TensorFlow?
Because a manager will never trust a black box. When they ask "why did you
predict 140 for Saturday?", we can say: "base of 120, ×1.35 for Saturday,
×0.78 for rain, ×1.0 no event = 126, rounded up a bit by seasonal trend."
That's the whole point.
"""

from datetime import datetime, timedelta
from utils import load_json, OPERATING_HOURS


def load_weights():
    """Load the current model weights from disk."""
    return load_json("model_weights.json")


def load_history():
    """Load historical cover data."""
    return load_json("historical_covers.json")


def predict_daily_covers(date_str, weather, event, weights=None):
    """
    Predict total covers for a given day.

    Parameters:
        date_str: "YYYY-MM-DD" format
        weather:  one of "sunny", "cloudy", "rainy", "stormy"
        event:    one of "none", "small_event", "large_event", "holiday"
        weights:  model weights dict (loaded from file if not provided)

    Returns:
        int — predicted total covers for the day
    """
    if weights is None:
        weights = load_weights()

    date_obj = datetime.strptime(date_str, "%Y-%m-%d")
    dow = str(date_obj.weekday())       # "0" through "6"
    month = str(date_obj.month)         # "1" through "12"

    # Pull out each factor's multiplier
    base = weights.get("base_cover", 120)
    dow_mult = weights.get("day_of_week", {}).get(dow, 1.0)
    weather_mult = weights.get("weather", {}).get(weather, 1.0)
    event_mult = weights.get("event", {}).get(event, 1.0)
    season_mult = weights.get("season", {}).get(month, 1.0)
    trend = weights.get("trend", 0.0)

    # Calculate days since start of history for trend component
    # We use a reference date so trend is relative
    ref_date = datetime(2025, 4, 18)
    days_offset = (date_obj - ref_date).days

    # Stack all the multipliers together
    predicted = (base
                 * dow_mult
                 * weather_mult
                 * event_mult
                 * season_mult
                 * (1 + trend * days_offset / 365))  # trend per year

    return max(0, int(round(predicted)))


def predict_hourly_covers(date_str, weather, event, weights=None):
    """
    Break down the daily prediction into per-hour numbers.

    Uses the hourly distribution shape from model weights.
    Returns a dict like {"11": 8, "12": 22, ..., "22": 10}
    """
    if weights is None:
        weights = load_weights()

    total = predict_daily_covers(date_str, weather, event, weights)
    hourly_dist = weights.get("hourly_distribution", {})

    hourly = {}
    assigned = 0
    hours = [str(h) for h in OPERATING_HOURS]

    for i, hour in enumerate(hours):
        if i == len(hours) - 1:
            # Last hour gets the remainder to ensure they sum correctly
            hourly[hour] = max(0, total - assigned)
        else:
            fraction = hourly_dist.get(hour, 1.0 / len(hours))
            count = int(round(total * fraction))
            hourly[hour] = count
            assigned += count

    return hourly


def get_prediction_breakdown(date_str, weather, event, weights=None):
    """
    Return a detailed breakdown showing how each factor contributed.
    This is the "explain your reasoning" view for the dashboard.
    
    Returns a dict with the multiplier for each factor, plus the
    final result, so managers can see exactly what's going on.
    """
    if weights is None:
        weights = load_weights()

    date_obj = datetime.strptime(date_str, "%Y-%m-%d")
    dow = str(date_obj.weekday())
    month = str(date_obj.month)

    base = weights.get("base_cover", 120)
    dow_mult = weights.get("day_of_week", {}).get(dow, 1.0)
    weather_mult = weights.get("weather", {}).get(weather, 1.0)
    event_mult = weights.get("event", {}).get(event, 1.0)
    season_mult = weights.get("season", {}).get(month, 1.0)
    trend = weights.get("trend", 0.0)

    ref_date = datetime(2025, 4, 18)
    days_offset = (date_obj - ref_date).days
    trend_mult = 1 + trend * days_offset / 365

    predicted = int(round(base * dow_mult * weather_mult * event_mult * season_mult * trend_mult))

    return {
        "base_cover": base,
        "day_of_week": {"value": dow_mult, "label": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][int(dow)]},
        "weather": {"value": weather_mult, "label": weather},
        "event": {"value": event_mult, "label": event},
        "season": {"value": season_mult, "label": f"Month {month}"},
        "trend": {"value": round(trend_mult, 4), "label": f"{days_offset} days from baseline"},
        "predicted_total": max(0, predicted),
    }


def compute_historical_accuracy(num_days=30):
    """
    Look at the last N days of history and compute how accurate
    our current model would have been if we'd used it.
    
    This gives us a "model accuracy" percentage for the dashboard.
    """
    weights = load_weights()
    history = load_history()

    if not history or len(history) == 0:
        return {"accuracy": 0, "avg_error": 0, "records": 0}

    # Take the last N records
    recent = history[-num_days:]

    total_error = 0
    total_actual = 0

    for record in recent:
        predicted = predict_daily_covers(
            record["date"], record["weather"], record["event"], weights
        )
        actual = record["total_covers"]
        total_error += abs(predicted - actual)
        total_actual += actual

    if total_actual == 0:
        return {"accuracy": 0, "avg_error": 0, "records": len(recent)}

    # Accuracy as: 1 - (mean absolute error / mean actual)
    avg_error = total_error / len(recent)
    avg_actual = total_actual / len(recent)
    accuracy = max(0, 1 - (avg_error / avg_actual))

    return {
        "accuracy": round(accuracy * 100, 1),
        "avg_error": round(avg_error, 1),
        "avg_actual": round(avg_actual, 1),
        "records": len(recent),
    }
