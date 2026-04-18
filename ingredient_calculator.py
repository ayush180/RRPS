"""
ingredient_calculator.py — Ingredient Order Calculator.

Turns "we expect X covers tomorrow" into a concrete shopping list.

The pipeline:
1. Estimate how many of each dish will be ordered (covers × dish popularity)
2. Multiply by each dish's recipe to get raw ingredient needs
3. Subtract what we already have in stock
4. Add a safety buffer (perishables get less buffer, shelf-stable items get more)
5. Round up to supplier minimum order quantities
6. Flag anything where the supplier lead time means "order NOW or it won't arrive"

The safety buffer logic is intentionally conservative for expensive/perishable
items and more generous for cheap/shelf-stable items. A restaurant would rather
run out of parsley than throw away $200 of salmon.
"""

import math
from datetime import datetime, timedelta
from utils import load_json, save_json


def load_menu():
    return load_json("menu.json")


def load_ingredients():
    return load_json("ingredients.json")


def calculate_ingredient_needs(total_covers, menu=None, ingredients=None):
    """
    Given a predicted cover count, figure out how much of each ingredient
    we need to have on hand.

    Parameters:
        total_covers:  int — predicted number of customers
        menu:          list of dish objects (loaded if not provided)
        ingredients:   dict of ingredient objects (loaded if not provided)

    Returns a list of dicts, one per ingredient, sorted by urgency:
        [{
            "id": "salmon_fillet",
            "name": "Salmon Fillet",
            "needed": 4800,        # grams needed for this forecast
            "in_stock": 2000,      # current stock
            "to_order": 3500,      # what to actually order (with buffer, min order)
            "cost": 122.50,        # estimated cost of the order
            "urgency": "high",     # how urgently we need to order
            "shelf_life_days": 3,
            "lead_time_days": 1,
            "reason": "Perishable, low stock, order today"
        }, ...]
    """
    if menu is None:
        menu = load_menu()
    if ingredients is None:
        ingredients = load_ingredients()

    if not menu or not ingredients:
        return []

    # Step 1: Estimate dish orders based on popularity
    # Each dish has a "popularity" fraction — the probability that any
    # given customer orders it. Most customers order 1 main + maybe
    # a starter or dessert, so popularities sum to roughly 1.1-1.3.
    dish_orders = {}
    for dish in menu:
        expected_orders = total_covers * dish["popularity"]
        dish_orders[dish["id"]] = expected_orders

    # Step 2: Calculate raw ingredient needs from recipes
    raw_needs = {}
    for dish in menu:
        orders = dish_orders[dish["id"]]
        for ingredient_id, grams_per_serving in dish["recipe"].items():
            if ingredient_id not in raw_needs:
                raw_needs[ingredient_id] = 0
            raw_needs[ingredient_id] += orders * grams_per_serving

    # Step 3: Compare against stock and determine orders
    order_list = []
    for ingredient_id, needed_grams in raw_needs.items():
        if ingredient_id not in ingredients:
            continue

        ing = ingredients[ingredient_id]
        current_stock = ing.get("current_stock", 0)
        shelf_life = ing.get("shelf_life_days", 7)
        lead_time = ing.get("lead_time_days", 2)
        unit_cost = ing.get("unit_cost", 0.01)
        min_order = ing.get("min_order", 500)

        # Step 3a: Safety buffer — depends on perishability
        # Perishable items (shelf_life < 5): 10% buffer (don't over-order)
        # Medium shelf life (5-30 days): 15% buffer
        # Shelf-stable (30+ days): 20% buffer (cheap to hold)
        if shelf_life < 5:
            buffer_pct = 0.10
        elif shelf_life < 30:
            buffer_pct = 0.15
        else:
            buffer_pct = 0.20

        needed_with_buffer = needed_grams * (1 + buffer_pct)

        # Step 3b: How much do we actually need to order?
        shortfall = needed_with_buffer - current_stock
        if shortfall <= 0:
            # We have enough — but still report it so the dashboard can show stock levels
            to_order = 0
        else:
            # Round up to minimum order quantity
            to_order = max(min_order, math.ceil(shortfall / min_order) * min_order)

        # Step 3c: Determine urgency
        days_of_stock = current_stock / max(needed_grams, 1) if needed_grams > 0 else 99
        if to_order > 0 and days_of_stock < 1:
            urgency = "critical"
            reason = f"Stock covers <1 day. Lead time: {lead_time}d — order immediately!"
        elif to_order > 0 and days_of_stock < lead_time:
            urgency = "high"
            reason = f"Stock runs out before delivery (need {lead_time}d lead time)"
        elif to_order > 0:
            urgency = "medium"
            reason = f"Order needed. {days_of_stock:.1f} days of stock remaining"
        else:
            urgency = "low"
            reason = f"Sufficient stock ({days_of_stock:.1f} days' worth)"

        # Add shelf life warning for perishables
        if shelf_life <= 3 and to_order > 0:
            reason += f" ⚠️ Perishable ({shelf_life}d shelf life)"

        order_list.append({
            "id": ingredient_id,
            "name": ing.get("name", ingredient_id),
            "needed": round(needed_with_buffer),
            "raw_needed": round(needed_grams),
            "in_stock": current_stock,
            "to_order": to_order,
            "cost": round(to_order * unit_cost, 2),
            "unit_cost": unit_cost,
            "unit": ing.get("unit", "grams"),
            "urgency": urgency,
            "shelf_life_days": shelf_life,
            "lead_time_days": lead_time,
            "min_order": min_order,
            "reason": reason,
        })

    # Sort by urgency: critical > high > medium > low
    urgency_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    order_list.sort(key=lambda x: (urgency_order.get(x["urgency"], 4), -x["cost"]))

    return order_list


def get_order_summary(order_list):
    """
    Aggregate the order list into high-level summary numbers
    for the dashboard KPI cards.
    """
    total_cost = sum(item["cost"] for item in order_list)
    items_to_order = sum(1 for item in order_list if item["to_order"] > 0)
    critical_items = sum(1 for item in order_list if item["urgency"] == "critical")
    high_items = sum(1 for item in order_list if item["urgency"] == "high")

    return {
        "total_cost": round(total_cost, 2),
        "items_to_order": items_to_order,
        "critical_count": critical_items,
        "high_count": high_items,
        "total_items": len(order_list),
    }
