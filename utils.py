"""
utils.py — Shared helper functions for the RRPS system.

Handles all the boring-but-essential plumbing: reading/writing JSON files,
formatting dates, and defining color palettes for the dashboard charts.
We centralize this stuff here so every other module can stay focused on
its actual job instead of re-implementing file I/O everywhere.
"""

import json
import os
from datetime import datetime, timedelta

# ---------------------------------------------------------------------------
# Paths — everything lives relative to a 'data/' folder next to this script
# ---------------------------------------------------------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")


def data_path(filename):
    """Return the full path to a file inside the data/ directory."""
    return os.path.join(DATA_DIR, filename)


# ---------------------------------------------------------------------------
# JSON I/O helpers
# ---------------------------------------------------------------------------

def load_json(filename):
    """
    Read a JSON file from the data/ folder and return its contents.
    If the file doesn't exist, return an empty dict — this lets the app
    start up cleanly even before data generation has run.
    """
    path = data_path(filename)
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(filename, data):
    """
    Write data to a JSON file in the data/ folder.
    Creates the data/ directory if it doesn't exist yet.
    We use indent=2 so the files are human-readable when you open them
    in a text editor — helpful for debugging.
    """
    os.makedirs(DATA_DIR, exist_ok=True)
    path = data_path(filename)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)


def append_to_json_list(filename, entry):
    """
    Append a single entry to a JSON file that contains a list.
    If the file doesn't exist, start a new list.
    Used for the feedback log — we never overwrite, only append.
    """
    path = data_path(filename)
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = []

    data.append(entry)
    save_json(filename, data)


# ---------------------------------------------------------------------------
# Date helpers
# ---------------------------------------------------------------------------

DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday",
             "Friday", "Saturday", "Sunday"]

MONTH_NAMES = ["January", "February", "March", "April", "May", "June",
               "July", "August", "September", "October", "November", "December"]


def format_date(dt):
    """Turn a datetime or date object into a nice 'Friday, April 18' string."""
    if isinstance(dt, str):
        dt = datetime.strptime(dt, "%Y-%m-%d")
    return f"{DAY_NAMES[dt.weekday()]}, {MONTH_NAMES[dt.month - 1]} {dt.day}"


def date_range(start_str, end_str):
    """
    Generate a list of date strings (YYYY-MM-DD) from start to end, inclusive.
    Handy for iterating over historical data.
    """
    start = datetime.strptime(start_str, "%Y-%m-%d")
    end = datetime.strptime(end_str, "%Y-%m-%d")
    dates = []
    current = start
    while current <= end:
        dates.append(current.strftime("%Y-%m-%d"))
        current += timedelta(days=1)
    return dates


# ---------------------------------------------------------------------------
# Operating hours — the restaurant is open from 11 AM to 10 PM
# ---------------------------------------------------------------------------

OPERATING_HOURS = list(range(11, 23))  # 11, 12, 13, ..., 22 (i.e. 11am-10pm)


def hour_label(hour):
    """Convert 24-hour integer to a friendly label like '11 AM' or '7 PM'."""
    if hour == 0:
        return "12 AM"
    elif hour < 12:
        return f"{hour} AM"
    elif hour == 12:
        return "12 PM"
    else:
        return f"{hour - 12} PM"


# ---------------------------------------------------------------------------
# Color palette — warm restaurant vibes (orange → purple gradient)
# ---------------------------------------------------------------------------

COLORS = {
    "primary": "#FF6B35",       # warm orange
    "secondary": "#9B5DE5",     # purple
    "accent": "#F15BB5",        # pink
    "success": "#00C49A",       # teal green
    "warning": "#FFB800",       # amber
    "danger": "#FF3B3B",        # red
    "info": "#00BBF9",          # sky blue
    "bg_dark": "#0F0F1A",       # near-black background
    "bg_card": "#1A1A2E",       # card background
    "text_primary": "#EAEAEA",  # light text
    "text_muted": "#8888AA",    # dimmed text
}

# A gradient list for stacked charts (one color per staff role, etc.)
CHART_COLORS = [
    "#FF6B35", "#9B5DE5", "#F15BB5", "#00C49A",
    "#FFB800", "#00BBF9", "#FF3B3B", "#45D09E",
    "#FF8C61", "#B47AEA", "#F584C7", "#33D4B0",
]


# ---------------------------------------------------------------------------
# Weather and event labels
# ---------------------------------------------------------------------------

WEATHER_OPTIONS = ["sunny", "cloudy", "rainy", "stormy"]
EVENT_OPTIONS = ["none", "small_event", "large_event", "holiday"]

WEATHER_LABELS = {
    "sunny": "☀️ Sunny",
    "cloudy": "⛅ Cloudy",
    "rainy": "🌧️ Rainy",
    "stormy": "⛈️ Stormy",
}

EVENT_LABELS = {
    "none": "No Event",
    "small_event": "🎵 Small Event",
    "large_event": "🎉 Large Event",
    "holiday": "🎄 Holiday",
}
