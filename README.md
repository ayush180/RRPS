# Restaurant Resource Planning System (RRPS)

A self-learning forecaster that helps restaurants optimize their operations by predicting covers (customers), scheduling staff, and generating ingredient orders.

## Features

- **Cover Forecasting**: Predicts hourly covers based on day of the week, weather, events, and seasonal trends.
- **Staff Scheduling**: Automatically calculates the required number of servers, cooks, bartenders, and hosts for each hour.
- **Ingredient Ordering**: Generates shopping lists with urgency levels based on recipes, predicted covers, current stock, and shelf life.
- **Self-Learning Engine**: The system learns from manager corrections (e.g., "You predicted 140 covers, we got 95 because of rain") and adjusts its model weights using a decaying learning rate to improve future accuracy.
- **Interactive Dashboard**: Built with Streamlit, providing real-time visualizations and "what-if" scenario planning.

## Installation & Setup

1. **Install Dependencies**
   Ensure you have Python 3.8+ installed, then run:
   ```bash
   pip install -r requirements.txt
   ```

2. **Generate Initial Data**
   The system needs synthetic historical data to start learning. Run the data generator (use `-X utf8` on Windows if you encounter emoji encoding issues):
   ```bash
   python -X utf8 generate_data.py
   ```
   This creates a `data/` directory with 12 months of simulated covers, menu definitions, and initial (intentionally inaccurate) model weights.

3. **Start the Dashboard**
   Launch the Streamlit app:
   ```bash
   python -m streamlit run app.py
   ```
   The dashboard will be available at `http://localhost:8501`.

## How It Learns

The `learner.py` module uses a transparent, explainable algorithm rather than a black-box neural network:
- It uses a weighted multi-factor model: `Base Covers × Day Weight × Weather Weight × Event Weight × Season Weight`.
- When a correction is submitted via the **Feedback** tab, the system calculates the error.
- It attributes the error to the specific factors involved (e.g., if it rained, it targets the weather weight).
- It updates those weights using a decaying learning rate (`0.15 / √n`). Early corrections cause larger shifts; later corrections fine-tune the model.

## File Structure

- `app.py`: The main Streamlit dashboard UI.
- `forecaster.py`: The engine that predicts daily and hourly covers.
- `staff_planner.py`: Calculates staffing needs based on cover predictions.
- `ingredient_calculator.py`: Determines what ingredients need to be ordered and how urgently.
- `learner.py`: The feedback loop that adjusts model weights based on actual results.
- `generate_data.py`: Creates the synthetic history and configuration files.
- `utils.py`: Shared utilities for JSON I/O, dates, and color palettes.
- `data/`: The directory where all JSON configuration and state files are stored.
