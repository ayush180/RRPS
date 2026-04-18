"""
staff_planner.py — Staff Scheduling Calculator.

Takes the hourly cover predictions and figures out how many people
you need in each role for every hour the restaurant is open.

The logic is straightforward:
    staff_needed = ceil(covers_this_hour / covers_per_staff_ratio)

...but clamped between a minimum and maximum. You can't run a kitchen
with zero cooks even if you only expect 3 covers at 3 PM, and you
can't fit more than 10 servers in a small dining room even if 200
people show up.

This also calculates estimated labor cost so the manager can see
the dollar impact of the staffing plan.
"""

import math
from utils import load_json, OPERATING_HOURS, hour_label


def load_staff_config():
    """Load the staffing rules (covers_per_staff ratios, mins, maxes)."""
    return load_json("staff_config.json")


def plan_staff_for_hour(covers_this_hour, staff_config):
    """
    Given a cover count for one hour, figure out how many of each role
    to schedule.

    Returns a dict like:
        {"server": 4, "bartender": 2, "line_cook": 3, ...}
    """
    roles = staff_config.get("roles", {})
    schedule = {}

    for role_name, role_info in roles.items():
        covers_per = role_info["covers_per_staff"]
        min_staff = role_info["min_per_shift"]
        max_staff = role_info["max_per_shift"]

        # Core calculation: how many do we need based on covers?
        if covers_this_hour <= 0:
            needed = min_staff
        else:
            needed = math.ceil(covers_this_hour / covers_per)

        # Clamp between min and max
        needed = max(min_staff, min(needed, max_staff))
        schedule[role_name] = needed

    return schedule


def plan_full_day(hourly_covers, staff_config=None):
    """
    Generate a staffing plan for every operating hour.

    Parameters:
        hourly_covers: dict like {"11": 8, "12": 22, ..., "22": 10}
        staff_config:  loaded config (or None to load from file)

    Returns a dict with:
        - schedule: {hour -> {role -> count}}
        - summary: {role -> {total_hours, peak_count, avg_count}}
        - total_labor_cost: estimated daily labor cost in dollars
    """
    if staff_config is None:
        staff_config = load_staff_config()

    roles = staff_config.get("roles", {})
    schedule = {}
    role_totals = {role: [] for role in roles}

    for hour in OPERATING_HOURS:
        hour_str = str(hour)
        covers = hourly_covers.get(hour_str, 0)
        hour_schedule = plan_staff_for_hour(covers, staff_config)
        schedule[hour_str] = hour_schedule

        # Track per-role counts across the day
        for role, count in hour_schedule.items():
            role_totals[role].append(count)

    # Build summary stats for each role
    summary = {}
    total_labor_cost = 0.0

    for role_name, counts in role_totals.items():
        total_staff_hours = sum(counts)  # each count is 1 hour of work
        peak = max(counts) if counts else 0
        avg = sum(counts) / len(counts) if counts else 0
        hourly_wage = roles[role_name].get("hourly_wage", 12.00)
        cost = total_staff_hours * hourly_wage

        summary[role_name] = {
            "total_staff_hours": total_staff_hours,
            "peak_count": peak,
            "avg_count": round(avg, 1),
            "hourly_wage": hourly_wage,
            "daily_cost": round(cost, 2),
            "station": roles[role_name].get("station", "unknown"),
        }
        total_labor_cost += cost

    return {
        "schedule": schedule,
        "summary": summary,
        "total_labor_cost": round(total_labor_cost, 2),
        "total_staff_hours": sum(s["total_staff_hours"] for s in summary.values()),
    }
