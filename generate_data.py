"""
generate_data.py — Synthetic Data Generator for the RRPS.

Creates 12 months of realistic restaurant data that mimics the patterns
you'd see in a real mid-range restaurant:
  - Weekends are busier than weekdays
  - Rain kills foot traffic, holidays boost it
  - There's a lunch rush and a dinner rush
  - Summer months are slightly busier than winter
  - Random noise keeps things from being too predictable

Run this once to populate the data/ folder, then the forecaster
learns from this history.
"""

import random
import math
import os
import json
from datetime import datetime, timedelta

# Seed for reproducibility — same dataset every time you regenerate
random.seed(42)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)


def save(filename, data):
    with open(os.path.join(DATA_DIR, filename), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)


# -----------------------------------------------------------------------
# 1. HOURLY SHAPE — how covers distribute across operating hours (11-22)
# -----------------------------------------------------------------------
# Two peaks: lunch (12-13) and dinner (19-20). The shape is normalised
# so the values sum to 1.0. We'll multiply total daily covers by these
# fractions to get per-hour numbers.

HOURLY_SHAPE = {
    "11": 0.04, "12": 0.12, "13": 0.11, "14": 0.06, "15": 0.03,
    "16": 0.04, "17": 0.06, "18": 0.10, "19": 0.16, "20": 0.14,
    "21": 0.09, "22": 0.05,
}

# -----------------------------------------------------------------------
# 2. FACTOR WEIGHTS — the "true" parameters that govern the simulation
# -----------------------------------------------------------------------
# The forecaster will try to *discover* these through learning.

BASE_DAILY_COVERS = 130  # average day without any modifiers

DAY_OF_WEEK_MULT = {
    0: 0.72,  # Monday — quietest
    1: 0.78,  # Tuesday
    2: 0.85,  # Wednesday
    3: 0.90,  # Thursday
    4: 1.30,  # Friday — big jump
    5: 1.40,  # Saturday — peak
    6: 1.05,  # Sunday — decent brunch crowd
}

WEATHER_MULT = {"sunny": 1.05, "cloudy": 0.95, "rainy": 0.72, "stormy": 0.48}

EVENT_MULT = {"none": 1.0, "small_event": 1.18, "large_event": 1.42, "holiday": 1.55}

# Seasonal curve — peaks in June-August, dips in Jan-Feb
SEASON_MULT = {
    1: 0.82, 2: 0.85, 3: 0.92, 4: 1.00, 5: 1.08, 6: 1.15,
    7: 1.18, 8: 1.14, 9: 1.05, 10: 0.98, 11: 0.90, 12: 0.88,
}


def pick_weather(month):
    """Pick weather with seasonal probability. More rain in winter, more sun in summer."""
    if month in (6, 7, 8):
        weights = [0.55, 0.25, 0.15, 0.05]
    elif month in (12, 1, 2):
        weights = [0.20, 0.30, 0.35, 0.15]
    else:
        weights = [0.35, 0.30, 0.25, 0.10]
    return random.choices(["sunny", "cloudy", "rainy", "stormy"], weights=weights)[0]


def pick_event(date_obj):
    """Assign events. Holidays on known dates, random small/large events otherwise."""
    # Mark some well-known holidays
    md = (date_obj.month, date_obj.day)
    if md in [(1, 1), (7, 4), (12, 25), (12, 31), (11, 25), (2, 14), (10, 31)]:
        return "holiday"
    # Weekends have higher chance of local events
    if date_obj.weekday() >= 5:
        r = random.random()
        if r < 0.08:
            return "large_event"
        elif r < 0.22:
            return "small_event"
    else:
        r = random.random()
        if r < 0.03:
            return "large_event"
        elif r < 0.10:
            return "small_event"
    return "none"


def generate_historical_covers():
    """
    Generate 365 days of cover data. For each day we compute the 'true'
    covers using our hidden multipliers, then add ±10% random noise
    because real restaurants are never perfectly predictable.
    """
    records = []
    start = datetime(2025, 4, 18)  # one year of history ending today

    for day_offset in range(365):
        date_obj = start + timedelta(days=day_offset)
        date_str = date_obj.strftime("%Y-%m-%d")
        dow = date_obj.weekday()
        month = date_obj.month
        weather = pick_weather(month)
        event = pick_event(date_obj)

        # Calculate true daily covers with all multipliers
        daily_covers = (BASE_DAILY_COVERS
                        * DAY_OF_WEEK_MULT[dow]
                        * WEATHER_MULT[weather]
                        * EVENT_MULT[event]
                        * SEASON_MULT[month])

        # Add noise: ±10% random variation (real-world messiness)
        noise = random.uniform(0.90, 1.10)
        daily_covers = int(round(daily_covers * noise))

        # Distribute across hours
        hourly = {}
        remaining = daily_covers
        hours = list(HOURLY_SHAPE.keys())
        for i, hour in enumerate(hours):
            if i == len(hours) - 1:
                # Last hour gets whatever is left to avoid rounding drift
                hourly[hour] = max(0, remaining)
            else:
                h_covers = int(round(daily_covers * HOURLY_SHAPE[hour]))
                # Add per-hour noise (±2 covers)
                h_covers = max(0, h_covers + random.randint(-2, 2))
                hourly[hour] = h_covers
                remaining -= h_covers

        record = {
            "date": date_str,
            "day_of_week": dow,
            "day_name": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][dow],
            "month": month,
            "weather": weather,
            "event": event,
            "total_covers": sum(hourly.values()),
            "hourly_covers": hourly,
        }
        records.append(record)

    return records


# -----------------------------------------------------------------------
# 3. MENU & INGREDIENTS
# -----------------------------------------------------------------------

def generate_menu():
    """
    Create a realistic menu with 20 dishes. Each dish has a popularity
    score (probability of being ordered) and a recipe listing how much
    of each ingredient one serving requires.
    """
    menu = [
        {"id": "grilled_salmon", "name": "Grilled Salmon", "category": "mains", "price": 24.00, "popularity": 0.12,
         "recipe": {"salmon_fillet": 200, "lemon": 30, "olive_oil": 15, "asparagus": 80, "butter": 20}},
        {"id": "chicken_parm", "name": "Chicken Parmesan", "category": "mains", "price": 18.00, "popularity": 0.10,
         "recipe": {"chicken_breast": 220, "mozzarella": 60, "tomato_sauce": 100, "breadcrumbs": 40, "pasta": 150}},
        {"id": "ribeye_steak", "name": "Ribeye Steak", "category": "mains", "price": 32.00, "popularity": 0.08,
         "recipe": {"ribeye": 300, "butter": 30, "garlic": 10, "rosemary": 5, "potato": 200}},
        {"id": "mushroom_risotto", "name": "Mushroom Risotto", "category": "mains", "price": 16.00, "popularity": 0.07,
         "recipe": {"arborio_rice": 100, "mushrooms": 120, "parmesan": 40, "onion": 50, "white_wine": 50, "butter": 25}},
        {"id": "fish_tacos", "name": "Fish Tacos", "category": "mains", "price": 15.00, "popularity": 0.08,
         "recipe": {"white_fish": 180, "tortillas": 90, "cabbage": 60, "lime": 20, "sour_cream": 30, "avocado": 50}},
        {"id": "caesar_salad", "name": "Caesar Salad", "category": "starters", "price": 12.00, "popularity": 0.09,
         "recipe": {"romaine_lettuce": 150, "parmesan": 25, "croutons": 30, "caesar_dressing": 40, "lemon": 10}},
        {"id": "tomato_soup", "name": "Tomato Basil Soup", "category": "starters", "price": 9.00, "popularity": 0.06,
         "recipe": {"tomatoes": 250, "basil": 10, "cream": 50, "onion": 40, "garlic": 8}},
        {"id": "bruschetta", "name": "Bruschetta", "category": "starters", "price": 10.00, "popularity": 0.05,
         "recipe": {"bread": 120, "tomatoes": 100, "basil": 8, "olive_oil": 15, "garlic": 5}},
        {"id": "calamari", "name": "Fried Calamari", "category": "starters", "price": 13.00, "popularity": 0.06,
         "recipe": {"calamari": 200, "flour": 50, "lemon": 20, "marinara_sauce": 60}},
        {"id": "wings", "name": "Buffalo Wings", "category": "starters", "price": 14.00, "popularity": 0.05,
         "recipe": {"chicken_wings": 300, "hot_sauce": 50, "butter": 25, "celery": 40, "blue_cheese_dressing": 30}},
        {"id": "margherita_pizza", "name": "Margherita Pizza", "category": "mains", "price": 14.00, "popularity": 0.06,
         "recipe": {"pizza_dough": 250, "mozzarella": 100, "tomato_sauce": 80, "basil": 5, "olive_oil": 10}},
        {"id": "pasta_carbonara", "name": "Pasta Carbonara", "category": "mains", "price": 16.00, "popularity": 0.05,
         "recipe": {"pasta": 180, "pancetta": 80, "egg": 60, "parmesan": 35, "black_pepper": 3}},
        {"id": "veggie_burger", "name": "Veggie Burger", "category": "mains", "price": 14.00, "popularity": 0.04,
         "recipe": {"veggie_patty": 150, "burger_bun": 80, "lettuce": 30, "tomatoes": 40, "onion": 20, "pickles": 15}},
        {"id": "shrimp_scampi", "name": "Shrimp Scampi", "category": "mains", "price": 22.00, "popularity": 0.04,
         "recipe": {"shrimp": 200, "pasta": 150, "garlic": 12, "white_wine": 60, "butter": 30, "lemon": 15}},
        {"id": "chocolate_cake", "name": "Chocolate Lava Cake", "category": "desserts", "price": 10.00, "popularity": 0.05,
         "recipe": {"dark_chocolate": 80, "butter": 40, "egg": 50, "flour": 30, "sugar": 40}},
        {"id": "tiramisu", "name": "Tiramisu", "category": "desserts", "price": 11.00, "popularity": 0.04,
         "recipe": {"mascarpone": 80, "espresso": 40, "ladyfingers": 60, "cocoa_powder": 10, "egg": 40, "sugar": 25}},
        {"id": "cheesecake", "name": "New York Cheesecake", "category": "desserts", "price": 10.00, "popularity": 0.03,
         "recipe": {"cream_cheese": 100, "sugar": 35, "egg": 45, "graham_crackers": 40, "butter": 20, "vanilla": 5}},
        {"id": "garlic_bread", "name": "Garlic Bread", "category": "sides", "price": 6.00, "popularity": 0.04,
         "recipe": {"bread": 150, "garlic": 15, "butter": 30, "parsley": 5}},
        {"id": "french_fries", "name": "Truffle Fries", "category": "sides", "price": 8.00, "popularity": 0.05,
         "recipe": {"potato": 250, "truffle_oil": 10, "parmesan": 15, "parsley": 3}},
        {"id": "side_salad", "name": "House Salad", "category": "sides", "price": 7.00, "popularity": 0.04,
         "recipe": {"mixed_greens": 120, "tomatoes": 40, "cucumber": 40, "vinaigrette": 30}},
    ]
    return menu


def generate_ingredients(menu):
    """
    Build a master ingredient list by scanning all recipes.
    Assign realistic shelf lives, unit costs, and supplier lead times.
    """
    # Defaults for ingredient properties — we'll override specific ones
    ingredient_defaults = {
        "unit": "grams", "shelf_life_days": 7, "lead_time_days": 2,
        "unit_cost": 0.01, "min_order": 500, "current_stock": 0,
    }

    # Specific overrides for realism
    overrides = {
        "salmon_fillet": {"shelf_life_days": 3, "unit_cost": 0.035, "lead_time_days": 1, "min_order": 1000},
        "chicken_breast": {"shelf_life_days": 4, "unit_cost": 0.012, "min_order": 2000},
        "ribeye": {"shelf_life_days": 5, "unit_cost": 0.045, "lead_time_days": 2, "min_order": 1500},
        "shrimp": {"shelf_life_days": 3, "unit_cost": 0.030, "lead_time_days": 1, "min_order": 1000},
        "white_fish": {"shelf_life_days": 3, "unit_cost": 0.025, "lead_time_days": 1, "min_order": 1000},
        "calamari": {"shelf_life_days": 3, "unit_cost": 0.028, "lead_time_days": 1, "min_order": 1000},
        "chicken_wings": {"shelf_life_days": 4, "unit_cost": 0.010, "min_order": 2000},
        "mozzarella": {"shelf_life_days": 10, "unit_cost": 0.015, "min_order": 1000},
        "parmesan": {"shelf_life_days": 30, "unit_cost": 0.025, "min_order": 500},
        "cream_cheese": {"shelf_life_days": 14, "unit_cost": 0.012},
        "mascarpone": {"shelf_life_days": 10, "unit_cost": 0.018},
        "butter": {"shelf_life_days": 21, "unit_cost": 0.008, "min_order": 1000},
        "cream": {"shelf_life_days": 7, "unit_cost": 0.006},
        "egg": {"shelf_life_days": 21, "unit_cost": 0.004, "unit": "grams"},
        "milk": {"shelf_life_days": 7, "unit_cost": 0.003},
        "pasta": {"shelf_life_days": 180, "unit_cost": 0.004, "min_order": 2000},
        "arborio_rice": {"shelf_life_days": 365, "unit_cost": 0.006, "min_order": 1000},
        "flour": {"shelf_life_days": 180, "unit_cost": 0.002, "min_order": 2000},
        "sugar": {"shelf_life_days": 365, "unit_cost": 0.002, "min_order": 1000},
        "bread": {"shelf_life_days": 3, "unit_cost": 0.005, "min_order": 1000},
        "pizza_dough": {"shelf_life_days": 3, "unit_cost": 0.004, "min_order": 1500},
        "burger_bun": {"shelf_life_days": 4, "unit_cost": 0.006, "min_order": 500},
        "tortillas": {"shelf_life_days": 14, "unit_cost": 0.005, "min_order": 500},
        "tomatoes": {"shelf_life_days": 5, "unit_cost": 0.005, "min_order": 1000},
        "romaine_lettuce": {"shelf_life_days": 5, "unit_cost": 0.006, "min_order": 500},
        "mixed_greens": {"shelf_life_days": 4, "unit_cost": 0.008, "min_order": 500},
        "mushrooms": {"shelf_life_days": 5, "unit_cost": 0.010, "min_order": 500},
        "onion": {"shelf_life_days": 30, "unit_cost": 0.003, "min_order": 1000},
        "garlic": {"shelf_life_days": 21, "unit_cost": 0.015, "min_order": 300},
        "potato": {"shelf_life_days": 21, "unit_cost": 0.003, "min_order": 2000},
        "avocado": {"shelf_life_days": 4, "unit_cost": 0.020, "min_order": 500},
        "lemon": {"shelf_life_days": 14, "unit_cost": 0.008, "min_order": 500},
        "lime": {"shelf_life_days": 14, "unit_cost": 0.008, "min_order": 300},
        "basil": {"shelf_life_days": 5, "unit_cost": 0.030, "min_order": 200},
        "parsley": {"shelf_life_days": 5, "unit_cost": 0.025, "min_order": 200},
        "rosemary": {"shelf_life_days": 7, "unit_cost": 0.035, "min_order": 100},
        "celery": {"shelf_life_days": 7, "unit_cost": 0.004, "min_order": 300},
        "cabbage": {"shelf_life_days": 10, "unit_cost": 0.003, "min_order": 500},
        "cucumber": {"shelf_life_days": 7, "unit_cost": 0.004, "min_order": 500},
        "asparagus": {"shelf_life_days": 4, "unit_cost": 0.018, "min_order": 500},
        "lettuce": {"shelf_life_days": 5, "unit_cost": 0.006, "min_order": 300},
        "pickles": {"shelf_life_days": 60, "unit_cost": 0.006, "min_order": 500},
        "olive_oil": {"shelf_life_days": 365, "unit_cost": 0.012, "unit": "ml", "min_order": 1000},
        "truffle_oil": {"shelf_life_days": 180, "unit_cost": 0.080, "unit": "ml", "min_order": 200},
        "white_wine": {"shelf_life_days": 30, "unit_cost": 0.010, "unit": "ml", "min_order": 750},
        "tomato_sauce": {"shelf_life_days": 30, "unit_cost": 0.005, "min_order": 1000},
        "marinara_sauce": {"shelf_life_days": 30, "unit_cost": 0.005, "min_order": 1000},
        "hot_sauce": {"shelf_life_days": 180, "unit_cost": 0.008, "unit": "ml", "min_order": 500},
        "caesar_dressing": {"shelf_life_days": 30, "unit_cost": 0.010, "unit": "ml", "min_order": 500},
        "blue_cheese_dressing": {"shelf_life_days": 21, "unit_cost": 0.012, "unit": "ml", "min_order": 500},
        "vinaigrette": {"shelf_life_days": 30, "unit_cost": 0.008, "unit": "ml", "min_order": 500},
        "sour_cream": {"shelf_life_days": 14, "unit_cost": 0.007, "min_order": 500},
        "dark_chocolate": {"shelf_life_days": 180, "unit_cost": 0.020, "min_order": 500},
        "cocoa_powder": {"shelf_life_days": 365, "unit_cost": 0.015, "min_order": 300},
        "espresso": {"shelf_life_days": 90, "unit_cost": 0.025, "unit": "ml", "min_order": 500},
        "ladyfingers": {"shelf_life_days": 60, "unit_cost": 0.012, "min_order": 500},
        "graham_crackers": {"shelf_life_days": 90, "unit_cost": 0.008, "min_order": 500},
        "vanilla": {"shelf_life_days": 365, "unit_cost": 0.100, "unit": "ml", "min_order": 100},
        "breadcrumbs": {"shelf_life_days": 90, "unit_cost": 0.004, "min_order": 500},
        "pancetta": {"shelf_life_days": 14, "unit_cost": 0.030, "min_order": 500},
        "croutons": {"shelf_life_days": 30, "unit_cost": 0.008, "min_order": 500},
        "black_pepper": {"shelf_life_days": 365, "unit_cost": 0.040, "min_order": 100},
        "veggie_patty": {"shelf_life_days": 14, "unit_cost": 0.015, "min_order": 500},
    }

    # Collect all unique ingredients from all recipes
    all_ingredients = {}
    for dish in menu:
        for ingredient_name in dish["recipe"]:
            if ingredient_name not in all_ingredients:
                props = dict(ingredient_defaults)
                if ingredient_name in overrides:
                    props.update(overrides[ingredient_name])

                # Set starting stock deliberately LOW so the ordering system
                # has real work to do. Perishables start very low (often not
                # enough for tomorrow), shelf-stable items a bit higher.
                avg_daily_usage = sum(
                    d["recipe"].get(ingredient_name, 0) * d["popularity"] * BASE_DAILY_COVERS
                    for d in menu
                )
                shelf_life = props.get("shelf_life_days", 7)
                if shelf_life <= 5:
                    # Perishables: barely any stock (0.3-0.8 days' worth)
                    stock_days = random.uniform(0.3, 0.8)
                elif shelf_life <= 30:
                    # Medium shelf life: low stock (0.5-1.2 days)
                    stock_days = random.uniform(0.5, 1.2)
                else:
                    # Shelf-stable: moderate stock (0.8-1.5 days)
                    stock_days = random.uniform(0.8, 1.5)
                props["current_stock"] = int(avg_daily_usage * stock_days)

                all_ingredients[ingredient_name] = {
                    "name": ingredient_name.replace("_", " ").title(),
                    "id": ingredient_name,
                    **props,
                }

    return all_ingredients


def generate_staff_config():
    """
    Define staffing rules. Each role has a covers-per-staff ratio
    (how many customers one person of that role can handle), plus
    minimum and maximum counts per shift.
    """
    # NOTE: These ratios are per-HOUR, not per-day. With hourly covers
    # typically ranging from 5 to 25, the ratios need to be small enough
    # that staffing actually scales up during peak hours and down during
    # slow ones. If ratios are too high, every hour just hits the minimum.
    return {
        "roles": {
            "server": {
                "covers_per_staff": 5,     # 1 server per 5 guests/hour
                "min_per_shift": 1,
                "max_per_shift": 10,
                "station": "front_of_house",
                "hourly_wage": 12.00,
            },
            "bartender": {
                "covers_per_staff": 10,    # 1 bartender per 10 guests/hour
                "min_per_shift": 1,
                "max_per_shift": 4,
                "station": "bar",
                "hourly_wage": 14.00,
            },
            "host": {
                "covers_per_staff": 15,    # 1 host per 15 guests/hour
                "min_per_shift": 1,
                "max_per_shift": 3,
                "station": "front_of_house",
                "hourly_wage": 11.00,
            },
            "line_cook": {
                "covers_per_staff": 7,     # 1 line cook per 7 guests/hour
                "min_per_shift": 1,
                "max_per_shift": 8,
                "station": "kitchen",
                "hourly_wage": 16.00,
            },
            "prep_cook": {
                "covers_per_staff": 12,    # 1 prep cook per 12 guests/hour
                "min_per_shift": 1,
                "max_per_shift": 4,
                "station": "kitchen",
                "hourly_wage": 13.00,
            },
            "dishwasher": {
                "covers_per_staff": 12,    # 1 dishwasher per 12 guests/hour
                "min_per_shift": 1,
                "max_per_shift": 3,
                "station": "kitchen",
                "hourly_wage": 11.00,
            },
        }
    }


def generate_initial_weights():
    """
    Create the initial model weights. These are deliberately WRONG —
    they're rough guesses that the learning engine will refine over time.
    The gap between these and the 'true' simulation weights is what
    makes the self-learning interesting to watch.
    """
    return {
        "base_cover": 120,  # True is 130 — intentionally off
        "day_of_week": {
            "0": 0.75, "1": 0.80, "2": 0.88, "3": 0.92,
            "4": 1.25, "5": 1.35, "6": 1.10,
        },
        "weather": {
            "sunny": 1.00, "cloudy": 0.92, "rainy": 0.78, "stormy": 0.55,
        },
        "event": {
            "none": 1.00, "small_event": 1.12, "large_event": 1.35, "holiday": 1.50,
        },
        "season": {
            "1": 0.85, "2": 0.87, "3": 0.93, "4": 1.00, "5": 1.05, "6": 1.12,
            "7": 1.15, "8": 1.10, "9": 1.02, "10": 0.96, "11": 0.88, "12": 0.85,
        },
        "hourly_distribution": {
            "11": 0.05, "12": 0.11, "13": 0.10, "14": 0.07, "15": 0.04,
            "16": 0.05, "17": 0.07, "18": 0.09, "19": 0.15, "20": 0.13,
            "21": 0.08, "22": 0.06,
        },
        "trend": 0.0,  # No trend assumed initially
        "confidence": {
            "day_of_week": 0.3, "weather": 0.3, "event": 0.3,
            "season": 0.3, "hourly_distribution": 0.3, "base_cover": 0.3,
        },
        "correction_counts": {
            "day_of_week": 0, "weather": 0, "event": 0,
            "season": 0, "hourly_distribution": 0, "total": 0,
        },
    }


# -----------------------------------------------------------------------
# MAIN — run everything
# -----------------------------------------------------------------------

def main():
    print("🍽️  Generating synthetic restaurant data...")

    # Historical covers
    covers = generate_historical_covers()
    save("historical_covers.json", covers)
    total = sum(r["total_covers"] for r in covers)
    print(f"   ✅ historical_covers.json — {len(covers)} days, {total:,} total covers")

    # Menu
    menu = generate_menu()
    save("menu.json", menu)
    print(f"   ✅ menu.json — {len(menu)} dishes")

    # Ingredients
    ingredients = generate_ingredients(menu)
    save("ingredients.json", ingredients)
    print(f"   ✅ ingredients.json — {len(ingredients)} ingredients")

    # Staff config
    staff = generate_staff_config()
    save("staff_config.json", staff)
    print(f"   ✅ staff_config.json — {len(staff['roles'])} roles")

    # Initial model weights (deliberately imprecise)
    weights = generate_initial_weights()
    save("model_weights.json", weights)
    print(f"   ✅ model_weights.json — initial coefficients (intentionally approximate)")

    # Empty feedback log
    save("feedback_log.json", [])
    print(f"   ✅ feedback_log.json — empty, ready for corrections")

    print("\n🎉 Data generation complete! All files saved to data/")


if __name__ == "__main__":
    main()
