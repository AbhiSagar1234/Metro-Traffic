"""
Transportation Analytics Pipeline
Analyzes metro traffic data including trips, weather, and incidents
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from sklearn.linear_model import LinearRegression
import warnings
warnings.filterwarnings('ignore')

print("=" * 80)
print("TRANSPORTATION ANALYTICS PIPELINE")
print("=" * 80)

# ============================================================================
# STEP 1: DATA LOADING AND CLEANING
# ============================================================================
print("\n[STEP 1] Loading and cleaning data...")

# Load trips.csv
print("\nLoading trips.csv...")
trips = pd.read_csv('trips.csv')
print(f"Initial trips records: {len(trips)}")

# Trim string fields in trips
string_cols_trips = ['line_id', 'start_station_id', 'end_station_id']
for col in string_cols_trips:
    if col in trips.columns:
        trips[col] = trips[col].astype(str).str.strip()

# Coerce numeric fields in trips
numeric_cols_trips = ['trip_id', 'is_peak_hour', 'is_delayed', 'delay_minutes', 'is_cancelled']
for col in numeric_cols_trips:
    if col in trips.columns:
        trips[col] = pd.to_numeric(trips[col], errors='coerce')

# Remove records with missing scheduled_departure_time or delay_minutes
trips = trips.dropna(subset=['scheduled_departure_time', 'delay_minutes'])
print(f"After removing missing values: {len(trips)} records")

# Convert scheduled_departure_time to datetime (timezone-naive) and derive Date
trips['scheduled_departure_time'] = pd.to_datetime(trips['scheduled_departure_time'], errors='coerce')
trips = trips.dropna(subset=['scheduled_departure_time'])
trips['Date'] = trips['scheduled_departure_time'].dt.date
print(f"After datetime conversion: {len(trips)} records")

# Load weather.csv
print("\nLoading weather.csv...")
weather = pd.read_csv('weather.csv')
print(f"Initial weather records: {len(weather)}")

# Trim string fields in weather
string_cols_weather = ['weather_condition']
for col in string_cols_weather:
    if col in weather.columns:
        weather[col] = weather[col].astype(str).str.strip()

# Coerce numeric fields in weather
numeric_cols_weather = ['temperature_c', 'precipitation_mm', 'wind_speed_kmh']
for col in numeric_cols_weather:
    if col in weather.columns:
        weather[col] = pd.to_numeric(weather[col], errors='coerce')

# Remove records with missing timestamp or temperature_c
weather = weather.dropna(subset=['timestamp', 'temperature_c'])
print(f"After removing missing values: {len(weather)} records")

# Convert timestamp to datetime (timezone-naive) and derive Date
weather['timestamp'] = pd.to_datetime(weather['timestamp'], errors='coerce')
weather = weather.dropna(subset=['timestamp'])
weather['Date'] = weather['timestamp'].dt.date
print(f"After datetime conversion: {len(weather)} records")

# Load incidents.csv
print("\nLoading incidents.csv...")
incidents = pd.read_csv('incidents.csv')
print(f"Initial incidents records: {len(incidents)}")

# Trim string fields in incidents
string_cols_incidents = ['incident_type', 'line_id']
for col in string_cols_incidents:
    if col in incidents.columns:
        incidents[col] = incidents[col].astype(str).str.strip()

# Coerce numeric fields in incidents
numeric_cols_incidents = ['incident_id', 'delay_impact_factor']
for col in numeric_cols_incidents:
    if col in incidents.columns:
        incidents[col] = pd.to_numeric(incidents[col], errors='coerce')

# Remove records with missing timestamp or delay_impact_factor
incidents = incidents.dropna(subset=['timestamp', 'delay_impact_factor'])
print(f"After removing missing values: {len(incidents)} records")

# Convert timestamp to datetime (timezone-naive) and derive Date
incidents['timestamp'] = pd.to_datetime(incidents['timestamp'], errors='coerce')
incidents = incidents.dropna(subset=['timestamp'])
incidents['Date'] = incidents['timestamp'].dt.date
print(f"After datetime conversion: {len(incidents)} records")

# ============================================================================
# STEP 2: CREATE ANALYTICAL PANEL - STAGE 1 (Day-Line Level)
# ============================================================================
print("\n[STEP 2] Creating day-line level panel...")

# Get all Date-line_id pairs that have at least one trip
trips_grouped = trips.groupby(['Date', 'line_id']).agg(
    num_trips=('trip_id', 'count')
).reset_index()

# Aggregate incidents by Date and line_id
incidents_grouped = incidents.groupby(['Date', 'line_id']).agg(
    num_incidents=('incident_id', 'count'),
    mean_delay_impact=('delay_impact_factor', 'mean')
).reset_index()

# Merge trips and incidents
panel = trips_grouped.merge(incidents_grouped, on=['Date', 'line_id'], how='left')

# Fill missing incident values with zero
panel['num_incidents'] = panel['num_incidents'].fillna(0)
panel['mean_delay_impact'] = panel['mean_delay_impact'].fillna(0)

print(f"Day-line panel records: {len(panel)}")

# ============================================================================
# STEP 3: CREATE ANALYTICAL PANEL - STAGE 2 (Add Weather Data)
# ============================================================================
print("\n[STEP 3] Creating day-level weather series and joining...")

# Aggregate weather by Date
weather_grouped = weather.groupby('Date').agg(
    daily_mean_temp=('temperature_c', 'mean'),
    daily_mean_precip=('precipitation_mm', 'mean'),
    daily_mean_wind=('wind_speed_kmh', 'mean')
).reset_index()

# Join weather to panel
panel = panel.merge(weather_grouped, on='Date', how='inner')

# Find dates that appear in all three cleaned files (joined period)
dates_trips = set(trips['Date'].unique())
dates_weather = set(weather['Date'].unique())
dates_incidents = set(incidents['Date'].unique())
joined_dates = dates_trips & dates_weather & dates_incidents

print(f"Dates in trips: {len(dates_trips)}")
print(f"Dates in weather: {len(dates_weather)}")
print(f"Dates in incidents: {len(dates_incidents)}")
print(f"Dates in joined period: {len(joined_dates)}")

# Filter panel to only include joined dates
panel = panel[panel['Date'].isin(joined_dates)]
print(f"Panel records in joined period: {len(panel)}")

# ============================================================================
# STEP 4: CALCULATE MEAN DAILY TRIP TOTALS
# ============================================================================
print("\n[STEP 4] Calculating mean daily trip totals...")

# Filter trips to joined period
trips_joined = trips[trips['Date'].isin(joined_dates)]

# Count distinct trip_id per Date
daily_trip_counts = trips_joined.groupby('Date')['trip_id'].nunique().reset_index()
daily_trip_counts.columns = ['Date', 'total_trips']

# Calculate mean
mean_daily_trips = daily_trip_counts['total_trips'].mean()
print(f"\nMEAN DAILY TRIP TOTALS: {mean_daily_trips:.4f}")

# ============================================================================
# STEP 5: CALCULATE TRAFFIC PRESSURE RATIO
# ============================================================================
print("\n[STEP 5] Calculating traffic pressure ratio...")

# Calculate traffic pressure ratio for each Date-line_id
panel['traffic_pressure_ratio'] = (panel['num_incidents'] / panel['num_trips']) * 100

# Calculate average
avg_traffic_pressure = panel['traffic_pressure_ratio'].mean()
print(f"\nAVERAGE TRAFFIC PRESSURE RATIO: {avg_traffic_pressure:.4f}")

# ============================================================================
# STEP 6: ANOMALY DETECTION
# ============================================================================
print("\n[STEP 6] Performing anomaly detection...")

# Create day-level dataset for anomaly detection
anomaly_data = daily_trip_counts.copy()

# Add weather predictors
anomaly_data = anomaly_data.merge(weather_grouped, on='Date', how='left')

# Add incident type counts per Date
incidents_joined = incidents[incidents['Date'].isin(joined_dates)]
incident_type_counts = incidents_joined.groupby(['Date', 'incident_type']).size().unstack(fill_value=0)
incident_type_counts = incident_type_counts.reset_index()

# Merge incident type counts
anomaly_data = anomaly_data.merge(incident_type_counts, on='Date', how='left')

# Fill missing incident type counts with zero
for col in incident_type_counts.columns:
    if col != 'Date':
        if col in anomaly_data.columns:
            anomaly_data[col] = anomaly_data[col].fillna(0)

# Prepare predictor variables
predictor_cols = ['daily_mean_temp', 'daily_mean_precip']
for col in incident_type_counts.columns:
    if col != 'Date':
        predictor_cols.append(col)

# Remove any rows with missing predictors
anomaly_data = anomaly_data.dropna(subset=predictor_cols)

print(f"Anomaly detection dataset size: {len(anomaly_data)}")

# Fit linear regression
X = anomaly_data[predictor_cols].values
y = anomaly_data['total_trips'].values

model = LinearRegression()
model.fit(X, y)

# Get predictions
y_pred = model.predict(X)
anomaly_data['predicted_trips'] = y_pred

# Calculate residuals
anomaly_data['residual'] = anomaly_data['total_trips'] - anomaly_data['predicted_trips']

# Standardize residuals
mean_residual = anomaly_data['residual'].mean()
std_residual = anomaly_data['residual'].std()
anomaly_data['standardized_residual'] = (anomaly_data['residual'] - mean_residual) / std_residual

# Identify anomalies (|standardized_residual| > 3)
anomaly_data['is_anomalous'] = anomaly_data['standardized_residual'].abs() > 3
num_anomalous = anomaly_data['is_anomalous'].sum()

print(f"\nNUMBER OF ANOMALOUS DATES: {num_anomalous:.4f}")

# ============================================================================
# STEP 7: TIME SERIES REGRESSION
# ============================================================================
print("\n[STEP 7] Building time series regression model...")

# Create day-level time series dataset
ts_data = daily_trip_counts.copy()
ts_data = ts_data.merge(weather_grouped, on='Date', how='left')

# Add total incidents per Date
total_incidents_per_date = incidents_joined.groupby('Date').size().reset_index()
total_incidents_per_date.columns = ['Date', 'total_incidents']
ts_data = ts_data.merge(total_incidents_per_date, on='Date', how='left')
ts_data['total_incidents'] = ts_data['total_incidents'].fillna(0)

# Sort by Date
ts_data = ts_data.sort_values('Date').reset_index(drop=True)

# Create lagged trip count (previous day's trips)
ts_data['lagged_trips'] = ts_data['total_trips'].shift(1)

# Remove first row (no lagged value)
ts_data_reg = ts_data.iloc[1:].copy()
ts_data_reg = ts_data_reg.dropna()

print(f"Time series regression dataset size: {len(ts_data_reg)}")

# Fit regression: trips_t = b0 + b1*trips_{t-1} + b2*temp_t + b3*precip_t + b4*incidents_t
X_ts = ts_data_reg[['lagged_trips', 'daily_mean_temp', 'daily_mean_precip', 'total_incidents']].values
y_ts = ts_data_reg['total_trips'].values

ts_model = LinearRegression()
ts_model.fit(X_ts, y_ts)

lagged_coefficient = ts_model.coef_[0]  # Coefficient on lagged_trips
print(f"\nLAGGED TRIP COUNT COEFFICIENT: {lagged_coefficient:.4f}")

# ============================================================================
# STEP 8: VISUALIZATION
# ============================================================================
print("\n[STEP 8] Creating visualization...")

# Sort anomaly data by Date
anomaly_data = anomaly_data.sort_values('Date')

# Create line graph
plt.figure(figsize=(12, 6))
plt.plot(range(len(anomaly_data)), anomaly_data['standardized_residual'].values,
         marker='o', markersize=3, linewidth=1.5)
plt.axhline(y=0, color='black', linestyle='--', alpha=0.5)
plt.axhline(y=3, color='red', linestyle='--', alpha=0.5, label='±3 threshold')
plt.axhline(y=-3, color='red', linestyle='--', alpha=0.5)
plt.xlabel('Date Index (Chronological Order)')
plt.ylabel('Standardized Residuals')
plt.title('Anomaly Detection: Standardized Residuals Over Time')
plt.grid(True, alpha=0.3)
plt.legend()
plt.tight_layout()
plt.savefig('standardized_residuals_plot.png', dpi=300)
print("Visualization saved as 'standardized_residuals_plot.png'")

# Calculate maximum absolute standardized residual
max_abs_residual = anomaly_data['standardized_residual'].abs().max()
print(f"\nMAXIMUM ABSOLUTE STANDARDIZED RESIDUAL: {max_abs_residual:.4f}")

# ============================================================================
# STEP 9: DISCUSSION
# ============================================================================
print("\n" + "=" * 80)
print("DISCUSSION: PATTERNS AND OPERATIONAL RISKS")
print("=" * 80)

print("\n1. STANDARDIZED RESIDUALS ANALYSIS:")
print(f"   - Maximum absolute residual: {max_abs_residual:.4f}")
print(f"   - Number of anomalous dates: {num_anomalous}")
print(f"   - Percentage of anomalous dates: {(num_anomalous/len(anomaly_data)*100):.2f}%")

# Analyze residuals distribution
print(f"\n2. RESIDUALS DISTRIBUTION:")
print(f"   - Mean standardized residual: {anomaly_data['standardized_residual'].mean():.4f}")
print(f"   - Std of standardized residuals: {anomaly_data['standardized_residual'].std():.4f}")
print(f"   - Min standardized residual: {anomaly_data['standardized_residual'].min():.4f}")
print(f"   - Max standardized residual: {anomaly_data['standardized_residual'].max():.4f}")

# Analyze predicted vs observed
mean_observed = anomaly_data['total_trips'].mean()
mean_predicted = anomaly_data['predicted_trips'].mean()
r_squared = 1 - (np.sum((anomaly_data['total_trips'] - anomaly_data['predicted_trips'])**2) /
                 np.sum((anomaly_data['total_trips'] - mean_observed)**2))

print(f"\n3. MODEL PERFORMANCE:")
print(f"   - Mean observed trips: {mean_observed:.2f}")
print(f"   - Mean predicted trips: {mean_predicted:.2f}")
print(f"   - R-squared: {r_squared:.4f}")

print(f"\n4. TIME SERIES DYNAMICS:")
print(f"   - Lagged trip coefficient: {lagged_coefficient:.4f}")
if lagged_coefficient > 0.5:
    print(f"   - Strong persistence in trip volumes (high autocorrelation)")
elif lagged_coefficient > 0.3:
    print(f"   - Moderate persistence in trip volumes")
else:
    print(f"   - Weak persistence in trip volumes")

print(f"\n5. OPERATIONAL RISK INSIGHTS:")

if num_anomalous > 0:
    print(f"   - ALERT: {num_anomalous} anomalous dates detected")
    print(f"   - These dates show trip volumes significantly deviating from predictions")
    print(f"   - Possible causes:")
    print(f"     • Unexpected incidents not captured in standard incident types")
    print(f"     • Service disruptions or capacity changes")
    print(f"     • Special events affecting ridership patterns")
    print(f"     • Data quality issues")
else:
    print(f"   - No extreme anomalies detected (all dates within ±3 standard deviations)")

print(f"\n   - Traffic Pressure Analysis:")
print(f"     • Average traffic pressure ratio: {avg_traffic_pressure:.4f} incidents per 100 trips")
if avg_traffic_pressure > 1.0:
    print(f"     • HIGH RISK: More than 1 incident per 100 trips on average")
elif avg_traffic_pressure > 0.5:
    print(f"     • MODERATE RISK: System experiencing moderate incident frequency")
else:
    print(f"     • LOW RISK: Incident rate is relatively low")

print(f"\n   - Weather Impact:")
temp_coef_idx = predictor_cols.index('daily_mean_temp')
precip_coef_idx = predictor_cols.index('daily_mean_precip')
print(f"     • Temperature coefficient: {model.coef_[temp_coef_idx]:.4f}")
print(f"     • Precipitation coefficient: {model.coef_[precip_coef_idx]:.4f}")

if model.coef_[precip_coef_idx] < -50:
    print(f"     • WEATHER RISK: High precipitation significantly reduces trip volumes")
elif model.coef_[precip_coef_idx] < 0:
    print(f"     • Precipitation has negative impact on ridership")

print(f"\n6. STRATEGIC RECOMMENDATIONS:")
print(f"   - Monitor anomalous dates for pattern identification")
print(f"   - Implement early warning system based on weather forecasts")
print(f"   - Analyze incident types to prioritize prevention strategies")
print(f"   - Consider capacity adjustments on high-risk weather days")
print(f"   - Investigate dates with large positive residuals for best practices")

print("\n" + "=" * 80)
print("SUMMARY OF REQUIRED OUTPUTS")
print("=" * 80)
print(f"\n1. Mean Daily Trip Totals: {mean_daily_trips:.4f}")
print(f"2. Average Traffic Pressure Ratio: {avg_traffic_pressure:.4f}")
print(f"3. Number of Anomalous Dates: {num_anomalous:.4f}")
print(f"4. Lagged Trip Count Coefficient: {lagged_coefficient:.4f}")
print(f"5. Maximum Absolute Standardized Residual: {max_abs_residual:.4f}")
print("\n" + "=" * 80)
