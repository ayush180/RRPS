"""
learner.py — The Self-Learning Engine (Feedback Loop).

This is the most interesting part of the system. When a manager submits
a correction ("you predicted 140, we actually got 95"), this module
figures out WHICH weights to adjust and by HOW MUCH.

The algorithm:
1. Compute the error ratio: actual/predicted (e.g., 95/140 = 0.679)
2. Figure out which factors were "active" for that prediction
3. If the manager gave a reason (e.g., "rain"), weight the corresponding
   factor more heavily in the update
4. Apply a decaying learning rate so early corrections are large but
   the model stabilizes over time
5. Clamp weights to sane bounds so one bad correction can't break everything

Think of it like this: the model starts with rough guesses for every
coefficient. Each correction is a nudge. After 10-20 corrections for
a given factor (say, "rainy weather"), the weight converges close to
the true value. After 50+, it barely moves anymore.

This is essentially online stochastic gradient descent, but implemented
in plain Python without any ML library, so you can read every line and
understand exactly what's happening.
"""

import math
from datetime import datetime
from utils import load_json, save_json, append_to_json_list


# How aggressively we update weights. Starts at BASE_LEARNING_RATE and
# decays as 1/sqrt(n) where n = number of corrections for that factor.
BASE_LEARNING_RATE = 0.15

# Absolute bounds — no weight can go below or above these. This prevents
# a single wildly wrong correction from breaking the model.
WEIGHT_FLOOR = 0.05
WEIGHT_CEILING = 3.0

# Reason-to-factor mapping: if the manager says "it was the weather",
# we know to primarily adjust the weather coefficient.
REASON_FACTOR_MAP = {
    "weather": "weather",
    "rain": "weather",
    "storm": "weather",
    "sunny": "weather",
    "event": "event",
    "holiday": "event",
    "concert": "event",
    "game": "event",
    "competition": "base_cover",       # competitor opened nearby
    "seasonal": "season",
    "day_of_week": "day_of_week",
    "weekend": "day_of_week",
    "staffing": None,                   # not a demand factor
    "menu_change": None,
    "other": None,
}


def compute_learning_rate(correction_count):
    """
    Decaying learning rate: large updates early, small updates later.
    
    At 0 corrections:  0.15 (base rate)
    At 10 corrections: 0.047
    At 50 corrections: 0.021
    At 100 corrections: 0.015
    
    The sqrt decay is a good balance — fast convergence early,
    but never fully stops learning (unlike exponential decay).
    """
    return BASE_LEARNING_RATE / math.sqrt(1 + correction_count)


def clamp(value, floor=WEIGHT_FLOOR, ceiling=WEIGHT_CEILING):
    """Keep a weight within sane bounds."""
    return max(floor, min(ceiling, value))


def process_correction(date_str, predicted_covers, actual_covers,
                        weather, event, reasons=None, notes=""):
    """
    The main entry point. A manager tells us: on this date, with this
    weather and event, you predicted X but we got Y.
    
    Parameters:
        date_str:         "YYYY-MM-DD"
        predicted_covers: int — what the model said
        actual_covers:    int — what actually happened
        weather:          str — the actual weather that day
        event:            str — the actual event status
        reasons:          list of str — manager's explanation (e.g., ["weather", "holiday"])
        notes:            str — free-text notes from the manager

    Returns:
        dict with before/after weights and what changed
    """
    if reasons is None:
        reasons = []

    weights = load_json("model_weights.json")
    if not weights:
        return {"error": "Model weights not found. Run generate_data.py first."}

    # ---- Step 1: Compute the error ----
    if predicted_covers == 0:
        predicted_covers = 1  # avoid division by zero

    error = actual_covers - predicted_covers       # positive = underpredicted
    error_ratio = actual_covers / predicted_covers  # >1 = underpredicted, <1 = overpredicted
    error_pct = (error / predicted_covers) * 100

    # ---- Step 2: Figure out which factors to adjust ----
    date_obj = datetime.strptime(date_str, "%Y-%m-%d")
    dow = str(date_obj.weekday())
    month = str(date_obj.month)

    # Map reasons to factors
    target_factors = set()
    for reason in reasons:
        factor = REASON_FACTOR_MAP.get(reason.lower())
        if factor:
            target_factors.add(factor)

    # If no specific reasons given, adjust all demand factors proportionally
    if not target_factors:
        target_factors = {"day_of_week", "weather", "event", "season", "base_cover"}

    # ---- Step 3: Calculate how much each factor contributed ----
    # The "contribution" is the current weight value — factors with larger
    # weights contributed more to the prediction, so they should absorb
    # more of the correction.
    factor_weights = {}
    if "day_of_week" in target_factors:
        factor_weights["day_of_week"] = weights["day_of_week"].get(dow, 1.0)
    if "weather" in target_factors:
        factor_weights["weather"] = weights["weather"].get(weather, 1.0)
    if "event" in target_factors:
        factor_weights["event"] = weights["event"].get(event, 1.0)
    if "season" in target_factors:
        factor_weights["season"] = weights["season"].get(month, 1.0)
    if "base_cover" in target_factors:
        factor_weights["base_cover"] = weights.get("base_cover", 120)

    # ---- Step 4: Apply corrections ----
    changes = {}
    correction_counts = weights.get("correction_counts", {})
    confidence = weights.get("confidence", {})

    for factor_name, current_value in factor_weights.items():
        # Get the correction count for this factor category
        count = correction_counts.get(factor_name, 0)
        lr = compute_learning_rate(count)

        # The adjustment: nudge the weight toward what it "should" have been
        # to produce the correct prediction.
        #
        # If we have N target factors, split the correction among them.
        # If only 1 factor is targeted (manager said "it was the rain"),
        # that factor absorbs the full correction.
        split = len(factor_weights)

        if factor_name == "base_cover":
            # Base cover is an absolute number, not a multiplier
            # Adjustment: move base toward actual/other_multipliers
            adjustment = error * lr / split
            new_value = current_value + adjustment
            new_value = max(50, min(300, new_value))  # base between 50-300
        else:
            # For multiplier weights: adjust proportionally
            # If error_ratio is 0.85 (overpredicted by 15%), reduce weight
            adjustment = (error_ratio - 1.0) * lr / split
            new_value = current_value + adjustment
            new_value = clamp(new_value)

        # Record the change
        old_value = current_value
        changes[factor_name] = {
            "old": round(old_value, 4),
            "new": round(new_value, 4),
            "delta": round(new_value - old_value, 4),
            "learning_rate": round(lr, 4),
        }

        # Write the new weight back
        if factor_name == "base_cover":
            weights["base_cover"] = round(new_value, 2)
        elif factor_name == "day_of_week":
            weights["day_of_week"][dow] = round(new_value, 4)
        elif factor_name == "weather":
            weights["weather"][weather] = round(new_value, 4)
        elif factor_name == "event":
            weights["event"][event] = round(new_value, 4)
        elif factor_name == "season":
            weights["season"][month] = round(new_value, 4)

        # Update correction count and confidence
        correction_counts[factor_name] = count + 1
        # Confidence grows with corrections but is reduced by large errors
        new_confidence = min(0.95, 1 - 1 / (2 + count))
        if abs(error_pct) > 30:
            # Large error — reduce confidence a bit
            new_confidence *= 0.9
        confidence[factor_name] = round(new_confidence, 3)

    # Update total correction count
    correction_counts["total"] = correction_counts.get("total", 0) + 1
    weights["correction_counts"] = correction_counts
    weights["confidence"] = confidence

    # ---- Step 5: Save updated weights ----
    save_json("model_weights.json", weights)

    # ---- Step 6: Log the correction ----
    log_entry = {
        "timestamp": datetime.now().isoformat(),
        "date": date_str,
        "predicted": predicted_covers,
        "actual": actual_covers,
        "error": error,
        "error_pct": round(error_pct, 1),
        "weather": weather,
        "event": event,
        "reasons": reasons,
        "notes": notes,
        "changes": changes,
    }
    append_to_json_list("feedback_log.json", log_entry)

    return {
        "status": "ok",
        "error": error,
        "error_pct": round(error_pct, 1),
        "changes": changes,
        "total_corrections": correction_counts["total"],
    }


def get_learning_history():
    """
    Load the feedback log and return it for visualization.
    Shows how the model has evolved over time.
    """
    log = load_json("feedback_log.json")
    if not log or not isinstance(log, list):
        return []
    return log


def get_model_state():
    """
    Return the full current model state: weights, confidence, and
    correction counts. Used by the Model Health dashboard page.
    """
    weights = load_json("model_weights.json")
    return weights
