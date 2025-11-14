#!/usr/bin/env python3
"""
Transportation Analytics Pipeline
Analyzes metro traffic data including trips, weather, and incidents.
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from sklearn.linear_model import LinearRegression
import warnings
warnings.filterwarnings('ignore')

# ============================================================================
# STEP 1: DATA LOADING AND CLEANING
# ============================================================================

print("="*80)
print("TRANSPORTATION ANALYTICS PIPELINE")
print("="*80)
print("\n[STEP 1] Loading and cleaning data...\n")

# Load CSV files
trips_raw = pd.read_csv('trips.csv')
weather_raw = pd.read_csv('weather.csv')
incidents_raw = pd.read_csv('incidents.csv')

print(f"Raw data loaded:")
print(f"  - trips.csv: {len(trips_raw)} records")
print(f"  - weather.csv: {len(weather_raw)} records")
print(f"  - incidents.csv: {len(incidents_raw)} records")

# Function to trim all string columns
def trim_strings(df):
    """Trim leading and trailing spaces from all string columns."""
    for col in df.columns:
        if df[col].dtype == 'object':
            df[col] = df[col].str.strip()
    return df

# Clean trips.csv
trips = trips_raw.copy()
trips = trim_strings(trips)

# Coerce numeric fields to numeric type
numeric_fields_trips = ['trip_id', 'delay_minutes']
for field in numeric_fields_trips:
    trips[field] = pd.to_numeric(trips[field], errors='coerce')

# Convert scheduled_departure_time to timezone-naive datetime
trips['scheduled_departure_time'] = pd.to_datetime(trips['scheduled_departure_time'], errors='coerce')

# Remove records with missing values in scheduled_departure_time or delay_minutes
initial_trips = len(trips)
trips = trips.dropna(subset=['scheduled_departure_time', 'delay_minutes'])
print(f"  - trips.csv: removed {initial_trips - len(trips)} records with missing values")

# Derive Date field
trips['Date'] = trips['scheduled_departure_time'].dt.date

# Clean weather.csv
weather = weather_raw.copy()
weather = trim_strings(weather)

# Coerce numeric fields to numeric type
numeric_fields_weather = ['temperature_c', 'precipitation_mm', 'wind_speed_kmh']
for field in numeric_fields_weather:
    weather[field] = pd.to_numeric(weather[field], errors='coerce')

# Convert timestamp to timezone-naive datetime
weather['timestamp'] = pd.to_datetime(weather['timestamp'], errors='coerce')

# Remove records with missing values in timestamp or temperature_c
initial_weather = len(weather)
weather = weather.dropna(subset=['timestamp', 'temperature_c'])
print(f"  - weather.csv: removed {initial_weather - len(weather)} records with missing values")

# Derive Date field
weather['Date'] = weather['timestamp'].dt.date

# Clean incidents.csv
incidents = incidents_raw.copy()
incidents = trim_strings(incidents)

# Coerce numeric fields to numeric type
numeric_fields_incidents = ['delay_impact_factor']
for field in numeric_fields_incidents:
    incidents[field] = pd.to_numeric(incidents[field], errors='coerce')

# Convert timestamp to timezone-naive datetime
incidents['timestamp'] = pd.to_datetime(incidents['timestamp'], errors='coerce')

# Remove records with missing values in timestamp or delay_impact_factor
initial_incidents = len(incidents)
incidents = incidents.dropna(subset=['timestamp', 'delay_impact_factor'])
print(f"  - incidents.csv: removed {initial_incidents - len(incidents)} records with missing values")

# Derive Date field
incidents['Date'] = incidents['timestamp'].dt.date

print(f"\nCleaned data:")
print(f"  - trips.csv: {len(trips)} records")
print(f"  - weather.csv: {len(weather)} records")
print(f"  - incidents.csv: {len(incidents)} records")

# ============================================================================
# STEP 2: PANEL CONSTRUCTION - STAGE 1 (Day and Line Level)
# ============================================================================

print("\n[STEP 2] Building day-line level panel...\n")

# Group trips by Date and line_id
trips_panel = trips.groupby(['Date', 'line_id']).agg(
    total_trips=('trip_id', 'count')
).reset_index()

print(f"Day-line panel from trips: {len(trips_panel)} Date-line_id pairs")

# Group incidents by Date and line_id
incidents_panel = incidents.groupby(['Date', 'line_id']).agg(
    total_incidents=('incident_id', 'count'),
    mean_delay_impact_factor=('delay_impact_factor', 'mean')
).reset_index()

print(f"Day-line panel from incidents: {len(incidents_panel)} Date-line_id pairs")

# Merge trips and incidents panels (left join to keep all Date-line_id pairs with trips)
panel = trips_panel.merge(incidents_panel, on=['Date', 'line_id'], how='left')

# Fill missing incident values with 0
panel['total_incidents'] = panel['total_incidents'].fillna(0)
panel['mean_delay_impact_factor'] = panel['mean_delay_impact_factor'].fillna(0)

print(f"Merged day-line panel: {len(panel)} Date-line_id pairs")

# ============================================================================
# STEP 3: PANEL CONSTRUCTION - STAGE 2 (Weather Aggregation and Join)
# ============================================================================

print("\n[STEP 3] Aggregating weather to day level and joining...\n")

# Aggregate weather to day level
weather_daily = weather.groupby('Date').agg(
    mean_temperature_c=('temperature_c', 'mean'),
    mean_precipitation_mm=('precipitation_mm', 'mean'),
    mean_wind_speed_kmh=('wind_speed_kmh', 'mean')
).reset_index()

print(f"Daily weather series: {len(weather_daily)} dates")

# Join weather to panel
panel = panel.merge(weather_daily, on='Date', how='inner')

print(f"Panel after weather join: {len(panel)} Date-line_id pairs")

# ============================================================================
# STEP 4: DEFINE JOINED PERIOD
# ============================================================================

print("\n[STEP 4] Defining joined period...\n")

# Get unique dates from each cleaned file
dates_trips = set(trips['Date'].unique())
dates_weather = set(weather['Date'].unique())
dates_incidents = set(incidents['Date'].unique())

# Joined period: dates appearing in all three files
joined_dates = dates_trips & dates_weather & dates_incidents

print(f"Dates in trips: {len(dates_trips)}")
print(f"Dates in weather: {len(dates_weather)}")
print(f"Dates in incidents: {len(dates_incidents)}")
print(f"Joined period dates: {len(joined_dates)}")

# Filter panel to joined period only
panel = panel[panel['Date'].isin(joined_dates)]

print(f"Panel restricted to joined period: {len(panel)} Date-line_id pairs")

# Filter source data to joined period
trips = trips[trips['Date'].isin(joined_dates)]
weather = weather[weather['Date'].isin(joined_dates)]
incidents = incidents[incidents['Date'].isin(joined_dates)]

# ============================================================================
# STEP 5: CALCULATE MEAN DAILY TRIP TOTALS
# ============================================================================

print("\n[STEP 5] Calculating mean daily trip totals...\n")

# Count distinct trip_id values for each Date
daily_trips = trips.groupby('Date')['trip_id'].nunique().reset_index()
daily_trips.columns = ['Date', 'total_trips']

mean_daily_trips = daily_trips['total_trips'].mean()

print(f"Mean of daily trip totals: {mean_daily_trips:.4f}")

# ============================================================================
# STEP 6: CALCULATE TRAFFIC PRESSURE RATIO
# ============================================================================

print("\n[STEP 6] Calculating traffic pressure ratio...\n")

# Calculate traffic pressure ratio for each Date-line_id pair
panel['traffic_pressure_ratio'] = 100 * panel['total_incidents'] / panel['total_trips']

# Calculate average across all Date-line_id combinations
avg_traffic_pressure = panel['traffic_pressure_ratio'].mean()

print(f"Average traffic pressure ratio: {avg_traffic_pressure:.4f}")

# ============================================================================
# STEP 7: ANOMALY DETECTION
# ============================================================================

print("\n[STEP 7] Performing anomaly detection...\n")

# Create daily trip counts using distinct trip_id values (consistent with Step 5)
# Note: Using nunique() to count distinct trip_id values per date, as trip_id should be unique per trip
daily_trips_full = trips.groupby('Date')['trip_id'].nunique().reset_index()
daily_trips_full.columns = ['Date', 'trip_count']

# Create daily mean temperature and precipitation
daily_weather = weather.groupby('Date').agg({
    'temperature_c': 'mean',
    'precipitation_mm': 'mean'
}).reset_index()

# Create incident type counts for each date
incident_types = incidents.groupby(['Date', 'incident_type']).size().unstack(fill_value=0).reset_index()

# Merge all predictors
anomaly_data = daily_trips_full.merge(daily_weather, on='Date', how='inner')
anomaly_data = anomaly_data.merge(incident_types, on='Date', how='left')

# Fill missing incident type counts with 0
for col in incident_types.columns:
    if col != 'Date':
        if col not in anomaly_data.columns:
            anomaly_data[col] = 0
        else:
            anomaly_data[col] = anomaly_data[col].fillna(0)

# Prepare X (predictors) and y (response)
predictor_cols = ['temperature_c', 'precipitation_mm'] + [col for col in incident_types.columns if col != 'Date']
X = anomaly_data[predictor_cols].values
y = anomaly_data['trip_count'].values

# Fit linear regression model
lr_model = LinearRegression()
lr_model.fit(X, y)

# Get predicted values
y_pred = lr_model.predict(X)

# Calculate residuals
residuals = y - y_pred

# Standardize residuals
residuals_mean = residuals.mean()
residuals_std = residuals.std()
standardized_residuals = (residuals - residuals_mean) / residuals_std

# Store standardized residuals in dataframe
anomaly_data['predicted_trip_count'] = y_pred
anomaly_data['residual'] = residuals
anomaly_data['standardized_residual'] = standardized_residuals

# Count anomalous dates (|standardized residual| > 3)
anomalous_dates = anomaly_data[np.abs(anomaly_data['standardized_residual']) > 3]
num_anomalous_dates = len(anomalous_dates)

print(f"Total number of anomalous dates: {num_anomalous_dates}")

# ============================================================================
# STEP 8: TIME SERIES REGRESSION MODEL
# ============================================================================

print("\n[STEP 8] Building time series regression model...\n")

# Create day level series with all required variables
ts_data = daily_trips_full.copy()
ts_data = ts_data.merge(daily_weather, on='Date', how='inner')

# Calculate daily total incidents
daily_incidents = incidents.groupby('Date').size().reset_index()
daily_incidents.columns = ['Date', 'total_incidents']

ts_data = ts_data.merge(daily_incidents, on='Date', how='left')
ts_data['total_incidents'] = ts_data['total_incidents'].fillna(0)

# Sort by date
ts_data = ts_data.sort_values('Date').reset_index(drop=True)

# Create lagged trip count
ts_data['lagged_trip_count'] = ts_data['trip_count'].shift(1)

# Remove first row (no lagged value)
ts_data_reg = ts_data.iloc[1:].copy()

# Prepare X (predictors) and y (response) for time series regression
X_ts = ts_data_reg[['lagged_trip_count', 'temperature_c', 'precipitation_mm', 'total_incidents']].values
y_ts = ts_data_reg['trip_count'].values

# Add constant term (intercept)
from sklearn.linear_model import LinearRegression
ts_model = LinearRegression()
ts_model.fit(X_ts, y_ts)

# Get coefficient on lagged trip count (first predictor)
lagged_trip_coefficient = ts_model.coef_[0]

print(f"Coefficient on lagged trip count: {lagged_trip_coefficient:.6f}")

# ============================================================================
# STEP 9: VISUALIZATION
# ============================================================================

print("\n[STEP 9] Creating visualization...\n")

# Sort anomaly_data by Date
anomaly_data = anomaly_data.sort_values('Date').reset_index(drop=True)

# Create line plot
plt.figure(figsize=(14, 6))
plt.plot(range(len(anomaly_data)), anomaly_data['standardized_residual'],
         color='steelblue', linewidth=1.5, marker='o', markersize=3)
plt.axhline(y=3, color='red', linestyle='--', linewidth=1, label='±3σ threshold')
plt.axhline(y=-3, color='red', linestyle='--', linewidth=1)
plt.axhline(y=0, color='gray', linestyle='-', linewidth=0.5, alpha=0.5)
plt.xlabel('Date (chronological order)', fontsize=11)
plt.ylabel('Standardized Residual', fontsize=11)
plt.title('Standardized Residuals from Anomaly Detection Model Over Time', fontsize=13, fontweight='bold')
plt.grid(True, alpha=0.3)
plt.legend()
plt.tight_layout()
plt.savefig('standardized_residuals_plot.png', dpi=300, bbox_inches='tight')
print("Visualization saved as 'standardized_residuals_plot.png'")

# Calculate max absolute standardized residual
max_abs_residual = np.abs(anomaly_data['standardized_residual']).max()

print(f"Maximum absolute standardized residual: {max_abs_residual:.4f}")

# ============================================================================
# STEP 10: FINAL REPORT
# ============================================================================

print("\n" + "="*80)
print("FINAL REPORT - REQUIRED OUTPUTS")
print("="*80)

print(f"\n1. Mean of daily trip totals: {mean_daily_trips:.4f}")
print(f"\n2. Average traffic pressure ratio: {avg_traffic_pressure:.4f}")
print(f"\n3. Total number of anomalous dates: {float(num_anomalous_dates):.4f}")
print(f"\n4. Coefficient on lagged trip count: {lagged_trip_coefficient:.4f}")
print(f"\n5. Maximum absolute standardized residual: {max_abs_residual:.4f}")

# ============================================================================
# STEP 11: DISCUSSION
# ============================================================================

print("\n" + "="*80)
print("DISCUSSION: OPERATIONAL RISKS AND PATTERNS")
print("="*80)

print("""
The analysis reveals several critical insights about operational risks within the
transportation system:

1. ANOMALY DETECTION PATTERNS:

   The standardized residuals from the anomaly detection model identify dates where
   actual trip volumes deviate significantly from predictions based on weather and
   incident patterns. These anomalies represent days when the system experienced
   unexpected demand fluctuations that cannot be explained by the measured environmental
   and operational factors.

   Days with large positive residuals (actual trips >> predicted trips) may indicate:
   - Special events or holidays driving unexpected ridership
   - Data quality issues in the incident or weather recording
   - External factors not captured in the model (e.g., fare promotions, competing
     transport disruptions, major city events)

   Days with large negative residuals (actual trips << predicted trips) signal:
   - Severe service disruptions not fully captured by incident records
   - System-wide issues affecting multiple lines simultaneously
   - External factors reducing demand (e.g., public holidays, alternate transport
     availability, pandemic-related restrictions)

2. PREDICTED vs OBSERVED TRIP PATTERNS:

   The relationship between predicted and observed trip counts reveals the system's
   baseline operational capacity versus realized performance. Key risk insights:

   - Systematic underestimation (model consistently predicts lower than actual):
     Suggests the system is operating above normal capacity, potentially indicating
     insufficient resource planning or growing demand trends not captured by the
     historical incident and weather relationships.

   - Systematic overestimation (model consistently predicts higher than actual):
     Indicates operational headwinds such as declining service quality, competition,
     or persistent unreported disruptions eroding ridership confidence.

   - High variance in prediction errors: Reflects system instability and unpredictable
     operational conditions, making capacity planning and resource allocation difficult.

3. OPERATIONAL RISK IMPLICATIONS:

   a) SERVICE RELIABILITY RISK:
      Anomalies and large residuals indicate periods when the system failed to meet
      expected service levels. Frequent anomalies suggest systemic issues with
      service consistency, which erodes passenger trust and long-term ridership.

   b) CAPACITY PLANNING RISK:
      If the model's predictive accuracy is low (high residual variance), planners
      cannot reliably forecast demand based on observable factors. This creates
      risks of over-staffing (cost inefficiency) or under-staffing (service quality
      degradation).

   c) INCIDENT RESPONSE INADEQUACY:
      If incidents show weak correlation with trip reductions, either:
      - Incident impact is not being measured accurately
      - The system has effective incident response that minimizes passenger impact
      - Incidents are concentrated on low-traffic lines or times

      The first scenario represents a monitoring gap; the third indicates
      potential vulnerability concentration.

   d) WEATHER VULNERABILITY:
      The extent to which weather variables predict trip volumes indicates climate
      resilience. Strong negative correlation with precipitation or extreme
      temperatures suggests infrastructure vulnerabilities that should be addressed
      through hardening investments.

   e) TEMPORAL STABILITY RISK:
      The time series model's lagged trip count coefficient indicates system memory
      and momentum. A coefficient near 1 suggests strong day-to-day persistence
      (trip levels are sticky), while values far from 1 indicate high volatility.
      High volatility makes revenue forecasting difficult and indicates operational
      instability.

4. STRATEGIC RECOMMENDATIONS:

   - Investigate anomalous dates individually to identify root causes
   - Enhance incident recording to capture full operational impact
   - Develop early warning systems for anomaly detection in real-time
   - Build redundancy and resilience for high-impact incident types
   - Improve weather preparedness for vulnerable conditions
   - Establish baseline performance metrics to detect systematic drift
   - Implement continuous monitoring of prediction errors as a KPI

The patterns observed are not merely statistical curiosities but operational signals
that, when properly interpreted, enable proactive risk management and system
optimization.
""")

print("="*80)
print("ANALYSIS COMPLETE")
print("="*80)
