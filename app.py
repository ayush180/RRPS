"""
app.py — Streamlit Dashboard for the Restaurant Resource Planning System.
Run with: streamlit run app.py
"""

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
from datetime import datetime, timedelta, date
import os, json

# Make sure we can import our modules
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from forecaster import (predict_daily_covers, predict_hourly_covers,
                         get_prediction_breakdown, compute_historical_accuracy)
from staff_planner import plan_full_day, load_staff_config
from ingredient_calculator import calculate_ingredient_needs, get_order_summary
from learner import process_correction, get_learning_history, get_model_state
from utils import (load_json, save_json, hour_label, OPERATING_HOURS,
                   WEATHER_OPTIONS, EVENT_OPTIONS, WEATHER_LABELS, EVENT_LABELS,
                   COLORS, CHART_COLORS, format_date)

# ── Page config ──────────────────────────────────────────────────────────
st.set_page_config(page_title="RRPS — Restaurant Forecaster", page_icon="🍽️",
                   layout="wide", initial_sidebar_state="expanded")

# ── Check data exists ────────────────────────────────────────────────────
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
if not os.path.exists(os.path.join(DATA_DIR, "historical_covers.json")):
    st.error("⚠️ Data not found! Run `python generate_data.py` first.")
    st.stop()

# ── Custom CSS ───────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=Outfit:wght@400;500;600;700;800&display=swap');
:root {
    --primary: #FF6B35; --secondary: #9B5DE5; --accent: #F15BB5;
    --success: #00C49A; --warning: #FFB800; --danger: #FF3B3B;
}
.stApp { font-family: 'Inter', sans-serif; }
h1, h2, h3 { font-family: 'Outfit', sans-serif !important; }
div[data-testid="stMetric"] {
    background: linear-gradient(135deg, rgba(255,107,53,0.08), rgba(155,93,229,0.08));
    border: 1px solid rgba(255,107,53,0.15); border-radius: 12px; padding: 16px;
}
div[data-testid="stMetric"] label { font-size: 0.85rem !important; opacity: 0.8; }
div[data-testid="stMetric"] div[data-testid="stMetricValue"] {
    font-family: 'Outfit', sans-serif !important; font-size: 1.8rem !important; font-weight: 700 !important;
}
.stTabs [data-baseweb="tab-list"] { gap: 8px; }
.stTabs [data-baseweb="tab"] {
    border-radius: 8px 8px 0 0; padding: 10px 24px; font-weight: 600;
}
div[data-testid="stExpander"] { border: 1px solid rgba(255,107,53,0.12); border-radius: 10px; }
.urgency-critical { color: #FF3B3B; font-weight: 700; }
.urgency-high { color: #FFB800; font-weight: 600; }
.urgency-medium { color: #00BBF9; }
.urgency-low { color: #00C49A; }
</style>
""", unsafe_allow_html=True)

# ── Sidebar navigation ──────────────────────────────────────────────────
st.sidebar.markdown("## 🍽️ RRPS")
st.sidebar.markdown("*Restaurant Resource Planning System*")
st.sidebar.markdown("---")
page = st.sidebar.radio("Navigate", ["📊 Dashboard", "🔮 Forecast", "📝 Feedback", "🧠 Model Health"],
                        label_visibility="collapsed")

# ════════════════════════════════════════════════════════════════════════
# PAGE 1: DASHBOARD
# ════════════════════════════════════════════════════════════════════════
if page == "📊 Dashboard":
    st.markdown("# 📊 Today's Dashboard")
    st.markdown(f"**{format_date(datetime.now())}** — Here's what the model predicts for today.")

    today_str = datetime.now().strftime("%Y-%m-%d")
    history = load_json("historical_covers.json")
    # Use recent historical weather/event as proxy for today
    last_record = history[-1] if history else {}
    today_weather = last_record.get("weather", "sunny")
    today_event = last_record.get("event", "none")

    # KPI row
    total_covers = predict_daily_covers(today_str, today_weather, today_event)
    hourly = predict_hourly_covers(today_str, today_weather, today_event)
    staff_plan = plan_full_day(hourly)
    ingredients = calculate_ingredient_needs(total_covers)
    order_summary = get_order_summary(ingredients)
    accuracy = compute_historical_accuracy()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("🍽️ Predicted Covers", f"{total_covers}", help="Total customers expected today")
    c2.metric("👥 Staff Hours", f"{staff_plan['total_staff_hours']}h",
              f"${staff_plan['total_labor_cost']:,.0f} labor")
    c3.metric("🛒 Items to Order", f"{order_summary['items_to_order']}",
              f"${order_summary['total_cost']:,.0f} cost")
    c4.metric("🎯 Model Accuracy", f"{accuracy['accuracy']}%",
              f"±{accuracy['avg_error']:.0f} covers avg error")

    st.markdown("---")

    # Hourly covers chart
    col_chart, col_staff = st.columns([3, 2])
    with col_chart:
        st.markdown("### Hourly Cover Forecast")
        hours = [hour_label(int(h)) for h in sorted(hourly.keys(), key=int)]
        values = [hourly[str(h)] for h in sorted(hourly.keys(), key=int)]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=hours, y=values, mode='lines+markers',
            fill='tozeroy', line=dict(color=COLORS["primary"], width=3),
            marker=dict(size=8, color=COLORS["primary"]),
            fillcolor='rgba(255,107,53,0.15)'))
        fig.update_layout(template="plotly_dark", height=350,
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            margin=dict(l=20, r=20, t=10, b=40),
            xaxis=dict(gridcolor='rgba(255,255,255,0.05)'),
            yaxis=dict(gridcolor='rgba(255,255,255,0.05)', title="Covers"))
        st.plotly_chart(fig, use_container_width=True)

    with col_staff:
        st.markdown("### Staff Summary")
        staff_data = []
        for role, info in staff_plan["summary"].items():
            staff_data.append({
                "Role": role.replace("_", " ").title(),
                "Peak": info["peak_count"],
                "Avg": info["avg_count"],
                "Hours": info["total_staff_hours"],
                "Cost": f"${info['daily_cost']:,.0f}",
                "Station": info["station"].replace("_", " ").title(),
            })
        st.dataframe(pd.DataFrame(staff_data), use_container_width=True, hide_index=True)

    # Urgent ingredients
    st.markdown("### 🚨 Urgent Ingredient Orders")
    urgent = [i for i in ingredients if i["urgency"] in ("critical", "high")]
    if urgent:
        urg_data = []
        for item in urgent[:10]:
            urg_data.append({
                "Ingredient": item["name"],
                "Urgency": item["urgency"].upper(),
                "In Stock": f"{item['in_stock']:,} {item['unit']}",
                "Needed": f"{item['needed']:,} {item['unit']}",
                "Order": f"{item['to_order']:,} {item['unit']}",
                "Cost": f"${item['cost']:,.2f}",
                "Lead Time": f"{item['lead_time_days']}d",
            })
        st.dataframe(pd.DataFrame(urg_data), use_container_width=True, hide_index=True)
    else:
        st.success("✅ No urgent orders — stock levels are healthy!")

# ════════════════════════════════════════════════════════════════════════
# PAGE 2: FORECAST
# ════════════════════════════════════════════════════════════════════════
elif page == "🔮 Forecast":
    st.markdown("# 🔮 Forecast Explorer")
    st.markdown("Pick a date and conditions to see the predicted covers, staffing, and ingredient needs.")

    col_date, col_weather, col_event = st.columns(3)
    with col_date:
        forecast_date = st.date_input("📅 Date", value=date.today() + timedelta(days=1),
                                       min_value=date.today(), max_value=date.today() + timedelta(days=90))
    with col_weather:
        weather_sel = st.selectbox("🌤️ Weather", WEATHER_OPTIONS,
                                    format_func=lambda w: WEATHER_LABELS.get(w, w))
    with col_event:
        event_sel = st.selectbox("🎉 Event", EVENT_OPTIONS,
                                  format_func=lambda e: EVENT_LABELS.get(e, e))

    date_str = forecast_date.strftime("%Y-%m-%d")
    total = predict_daily_covers(date_str, weather_sel, event_sel)
    hourly = predict_hourly_covers(date_str, weather_sel, event_sel)
    breakdown = get_prediction_breakdown(date_str, weather_sel, event_sel)

    st.markdown("---")
    st.markdown(f"### Forecast for {format_date(forecast_date)}")

    # Metrics
    mc1, mc2, mc3 = st.columns(3)
    mc1.metric("Total Covers", total)
    staff_plan = plan_full_day(hourly)
    mc2.metric("Total Staff Hours", f"{staff_plan['total_staff_hours']}h")
    mc3.metric("Labor Cost", f"${staff_plan['total_labor_cost']:,.0f}")

    # Prediction breakdown
    with st.expander("🔍 How was this calculated? (Factor Breakdown)", expanded=True):
        bd = []
        for factor in ["day_of_week", "weather", "event", "season", "trend"]:
            info = breakdown[factor]
            bd.append({"Factor": factor.replace("_", " ").title(),
                       "Value": info["label"], "Multiplier": f"×{info['value']:.3f}"})
        bd.insert(0, {"Factor": "Base Cover", "Value": str(breakdown["base_cover"]),
                       "Multiplier": "—"})
        st.dataframe(pd.DataFrame(bd), use_container_width=True, hide_index=True)
        st.info(f"**Result**: {breakdown['base_cover']} × all multipliers = **{breakdown['predicted_total']} covers**")

    # Hourly chart
    st.markdown("### Hourly Breakdown")
    hours_lbl = [hour_label(int(h)) for h in sorted(hourly.keys(), key=int)]
    values = [hourly[str(h)] for h in sorted(hourly.keys(), key=int)]
    fig = go.Figure(go.Bar(x=hours_lbl, y=values,
        marker=dict(color=values, colorscale=[[0, COLORS["secondary"]], [1, COLORS["primary"]]]),
        text=values, textposition='outside'))
    fig.update_layout(template="plotly_dark", height=350,
        paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
        margin=dict(l=20, r=20, t=10, b=40),
        yaxis=dict(gridcolor='rgba(255,255,255,0.05)', title="Covers"),
        xaxis=dict(gridcolor='rgba(255,255,255,0.05)'))
    st.plotly_chart(fig, use_container_width=True)

    # Staff schedule
    with st.expander("👥 Detailed Staff Schedule"):
        sched = staff_plan["schedule"]
        roles = list(next(iter(sched.values())).keys())
        sched_rows = []
        for h in OPERATING_HOURS:
            row = {"Hour": hour_label(h), "Covers": hourly.get(str(h), 0)}
            for role in roles:
                row[role.replace("_"," ").title()] = sched[str(h)][role]
            sched_rows.append(row)
        st.dataframe(pd.DataFrame(sched_rows), use_container_width=True, hide_index=True)

    # Ingredients
    with st.expander("🛒 Full Ingredient Order List"):
        ingredients = calculate_ingredient_needs(total)
        items_to_show = [i for i in ingredients if i["to_order"] > 0]
        if items_to_show:
            ing_rows = [{"Ingredient": i["name"], "Urgency": i["urgency"].upper(),
                         "Needed": f"{i['needed']:,}", "Stock": f"{i['in_stock']:,}",
                         "Order": f"{i['to_order']:,}", "Cost": f"${i['cost']:.2f}",
                         "Shelf Life": f"{i['shelf_life_days']}d",
                         "Lead Time": f"{i['lead_time_days']}d"} for i in items_to_show]
            st.dataframe(pd.DataFrame(ing_rows), use_container_width=True, hide_index=True)
        else:
            st.success("No orders needed — stock covers this forecast.")

# ════════════════════════════════════════════════════════════════════════
# PAGE 3: FEEDBACK
# ════════════════════════════════════════════════════════════════════════
elif page == "📝 Feedback":
    st.markdown("# 📝 Submit a Correction")
    st.markdown("Tell the system what actually happened so it can learn and improve.")

    history = load_json("historical_covers.json")
    available_dates = [r["date"] for r in history[-30:]] if history else []

    with st.form("feedback_form"):
        fc1, fc2 = st.columns(2)
        with fc1:
            if available_dates:
                fb_date = st.selectbox("📅 Date to correct", available_dates[::-1])
            else:
                fb_date = st.text_input("📅 Date (YYYY-MM-DD)", datetime.now().strftime("%Y-%m-%d"))

            # Find historical record for this date
            hist_record = next((r for r in history if r["date"] == fb_date), None)
            actual_weather = hist_record["weather"] if hist_record else "sunny"
            actual_event = hist_record["event"] if hist_record else "none"
            actual_total = hist_record["total_covers"] if hist_record else 0

            weather_fb = st.selectbox("Actual Weather", WEATHER_OPTIONS,
                index=WEATHER_OPTIONS.index(actual_weather) if actual_weather in WEATHER_OPTIONS else 0,
                format_func=lambda w: WEATHER_LABELS.get(w, w))
            event_fb = st.selectbox("Actual Event", EVENT_OPTIONS,
                index=EVENT_OPTIONS.index(actual_event) if actual_event in EVENT_OPTIONS else 0,
                format_func=lambda e: EVENT_LABELS.get(e, e))

        with fc2:
            predicted = predict_daily_covers(fb_date, weather_fb, event_fb)
            st.metric("🤖 Model Predicted", f"{predicted} covers")
            actual_input = st.number_input("✏️ Actual Covers", min_value=0, max_value=500,
                                            value=actual_total, step=1)
            reasons = st.multiselect("📋 Reason for difference",
                ["weather", "event", "competition", "seasonal", "day_of_week", "staffing", "menu_change", "other"])
            notes = st.text_area("📝 Notes (optional)", placeholder="E.g., Heavy rain all evening, lost power for 1hr...")

        submitted = st.form_submit_button("🚀 Submit Correction", use_container_width=True)

        if submitted:
            result = process_correction(fb_date, predicted, actual_input,
                                         weather_fb, event_fb, reasons, notes)
            if "error" in result and result.get("status") != "ok":
                st.error(result["error"])
            else:
                error_val = result["error"]
                direction = "underpredicted" if error_val > 0 else "overpredicted"
                st.success(f"✅ Correction recorded! Model {direction} by {abs(error_val)} covers ({result['error_pct']:+.1f}%)")

                st.markdown("#### Weight Changes")
                changes_data = []
                for factor, change in result["changes"].items():
                    changes_data.append({
                        "Factor": factor.replace("_", " ").title(),
                        "Before": f"{change['old']:.4f}",
                        "After": f"{change['new']:.4f}",
                        "Δ": f"{change['delta']:+.4f}",
                        "Learning Rate": f"{change['learning_rate']:.4f}",
                    })
                st.dataframe(pd.DataFrame(changes_data), use_container_width=True, hide_index=True)

    # Show recent feedback history
    st.markdown("---")
    st.markdown("### Recent Corrections")
    fb_log = get_learning_history()
    if fb_log:
        recent = fb_log[-10:][::-1]
        log_rows = [{"Date": e["date"], "Predicted": e["predicted"], "Actual": e["actual"],
                     "Error": f"{e['error']:+d} ({e['error_pct']:+.1f}%)",
                     "Reasons": ", ".join(e.get("reasons", [])) or "—",
                     "When": e["timestamp"][:16]} for e in recent]
        st.dataframe(pd.DataFrame(log_rows), use_container_width=True, hide_index=True)
    else:
        st.info("No corrections submitted yet. Use the form above to start teaching the model!")

# ════════════════════════════════════════════════════════════════════════
# PAGE 4: MODEL HEALTH
# ════════════════════════════════════════════════════════════════════════
elif page == "🧠 Model Health":
    st.markdown("# 🧠 Model Health & Weights")
    st.markdown("See exactly what the model believes and how confident it is in each factor.")

    weights = get_model_state()
    if not weights:
        st.error("No model weights found. Run `python generate_data.py` first.")
        st.stop()

    confidence = weights.get("confidence", {})
    counts = weights.get("correction_counts", {})

    # KPIs
    mc1, mc2, mc3, mc4 = st.columns(4)
    avg_conf = sum(confidence.values()) / max(len(confidence), 1) * 100
    mc1.metric("📊 Avg Confidence", f"{avg_conf:.0f}%")
    mc2.metric("🔧 Total Corrections", counts.get("total", 0))
    mc3.metric("📐 Base Cover", weights.get("base_cover", "—"))
    accuracy = compute_historical_accuracy()
    mc4.metric("🎯 30-Day Accuracy", f"{accuracy['accuracy']}%")

    st.markdown("---")

    # Weight visualization
    col_w1, col_w2 = st.columns(2)

    with col_w1:
        st.markdown("### Day-of-Week Weights")
        dow_data = weights.get("day_of_week", {})
        days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        dow_vals = [dow_data.get(str(i), 1.0) for i in range(7)]
        fig = go.Figure(go.Bar(x=days, y=dow_vals,
            marker=dict(color=dow_vals, colorscale=[[0, COLORS["secondary"]], [1, COLORS["primary"]]]),
            text=[f"{v:.2f}" for v in dow_vals], textposition='outside'))
        fig.add_hline(y=1.0, line_dash="dash", line_color="rgba(255,255,255,0.3)")
        fig.update_layout(template="plotly_dark", height=300,
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            margin=dict(l=20, r=20, t=10, b=40),
            yaxis=dict(gridcolor='rgba(255,255,255,0.05)', title="Multiplier"))
        st.plotly_chart(fig, use_container_width=True)

    with col_w2:
        st.markdown("### Weather Weights")
        w_data = weights.get("weather", {})
        w_labels = [WEATHER_LABELS.get(w, w) for w in WEATHER_OPTIONS]
        w_vals = [w_data.get(w, 1.0) for w in WEATHER_OPTIONS]
        fig = go.Figure(go.Bar(x=w_labels, y=w_vals,
            marker=dict(color=[COLORS["warning"], COLORS["info"], COLORS["secondary"], COLORS["danger"]]),
            text=[f"{v:.2f}" for v in w_vals], textposition='outside'))
        fig.add_hline(y=1.0, line_dash="dash", line_color="rgba(255,255,255,0.3)")
        fig.update_layout(template="plotly_dark", height=300,
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            margin=dict(l=20, r=20, t=10, b=40),
            yaxis=dict(gridcolor='rgba(255,255,255,0.05)', title="Multiplier"))
        st.plotly_chart(fig, use_container_width=True)

    col_w3, col_w4 = st.columns(2)

    with col_w3:
        st.markdown("### Seasonal Weights")
        s_data = weights.get("season", {})
        months = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
        s_vals = [s_data.get(str(i+1), 1.0) for i in range(12)]
        fig = go.Figure(go.Scatter(x=months, y=s_vals, mode='lines+markers',
            line=dict(color=COLORS["accent"], width=3),
            marker=dict(size=8), fill='tozeroy', fillcolor='rgba(241,91,181,0.1)'))
        fig.add_hline(y=1.0, line_dash="dash", line_color="rgba(255,255,255,0.3)")
        fig.update_layout(template="plotly_dark", height=300,
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            margin=dict(l=20, r=20, t=10, b=40),
            yaxis=dict(gridcolor='rgba(255,255,255,0.05)', title="Multiplier"))
        st.plotly_chart(fig, use_container_width=True)

    with col_w4:
        st.markdown("### Confidence Scores")
        conf_labels = [k.replace("_", " ").title() for k in confidence.keys()]
        conf_vals = [v * 100 for v in confidence.values()]
        colors = [COLORS["success"] if v >= 60 else COLORS["warning"] if v >= 40 else COLORS["danger"] for v in conf_vals]
        fig = go.Figure(go.Bar(x=conf_vals, y=conf_labels, orientation='h',
            marker=dict(color=colors),
            text=[f"{v:.0f}%" for v in conf_vals], textposition='outside'))
        fig.update_layout(template="plotly_dark", height=300,
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            margin=dict(l=20, r=20, t=10, b=40),
            xaxis=dict(gridcolor='rgba(255,255,255,0.05)', title="Confidence %", range=[0, 110]))
        st.plotly_chart(fig, use_container_width=True)

    # Learning history
    st.markdown("### 📈 Learning History")
    fb_log = get_learning_history()
    if fb_log:
        dates = [e["timestamp"][:10] for e in fb_log]
        errors = [e["error_pct"] for e in fb_log]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=dates, y=errors, mode='lines+markers',
            line=dict(color=COLORS["accent"], width=2),
            marker=dict(size=6, color=[COLORS["success"] if abs(e) < 10 else COLORS["warning"] if abs(e) < 20 else COLORS["danger"] for e in errors]),
            name="Error %"))
        fig.add_hline(y=0, line_dash="dash", line_color="rgba(255,255,255,0.3)")
        fig.add_hrect(y0=-10, y1=10, fillcolor="rgba(0,196,154,0.08)", line_width=0)
        fig.update_layout(template="plotly_dark", height=300,
            paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
            margin=dict(l=20, r=20, t=10, b=40),
            yaxis=dict(gridcolor='rgba(255,255,255,0.05)', title="Error %"),
            xaxis=dict(gridcolor='rgba(255,255,255,0.05)'))
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No corrections yet. Submit feedback to see the learning curve!")

    # Reset button
    st.markdown("---")
    with st.expander("⚠️ Danger Zone"):
        st.warning("Reset the model to its initial weights. All learning will be lost.")
        if st.button("🔄 Reset Model Weights", type="secondary"):
            from generate_data import generate_initial_weights
            save_json("model_weights.json", generate_initial_weights())
            save_json("feedback_log.json", [])
            st.success("Model reset to initial weights. Feedback log cleared.")
            st.rerun()
