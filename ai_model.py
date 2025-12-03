# ai_model.py
import pandas as pd
import json
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_squared_error, r2_score
import joblib

# ---------------- Load JSON Data ----------------
with open("trichy_hunger_data.json") as f:
    data = json.load(f)

rows = []
for area in data['areas']:
    # Count number of high_hunger reports
    volunteer_reports = area.get('volunteer_reports', [])
    high_hunger_count = sum(1 for r in volunteer_reports if r.get('report_type') == 'high_hunger')
    more_people_count = sum(1 for r in volunteer_reports if r.get('report_type') == 'more_people')
    
    pop_data = area.get('population_data', {})
    rows.append({
        "area": area['area'],
        "lat": float(area.get('lat', 0)),
        "lng": float(area.get('lng', 0)),
        "deliveries_count": float(area.get('historical_deliveries', 0)),
        "high_hunger_reports": high_hunger_count,
        "more_people_reports": more_people_count,
        "population_density": float(pop_data.get('population_density', 0)),
        "low_income_score": float(pop_data.get('low_income_score', 0)),
        "donor_frequency": float(area.get('donor_frequency', 0)),
        # Dummy target hunger score (for training) – you can adjust later
        "hunger_score": float(area.get('historical_deliveries', 0) * 0.2 + high_hunger_count * 2 + more_people_count)
    })

df = pd.DataFrame(rows)

# ---------------- Features and Target ----------------
X = df[['deliveries_count', 'high_hunger_reports', 'more_people_reports', 'population_density', 'low_income_score', 'donor_frequency']]
y = df['hunger_score']

# ---------------- Train-Test Split ----------------
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

# ---------------- Train Model ----------------
model = RandomForestRegressor(n_estimators=100, random_state=42)
model.fit(X_train, y_train)

# ---------------- Evaluate Model ----------------
y_pred = model.predict(X_test)
mse = mean_squared_error(y_test, y_pred)
r2 = r2_score(y_test, y_pred)
print(f"Mean Squared Error: {mse:.2f}")
print(f"R2 Score: {r2:.2f}")

# ---------------- Save Model ----------------
joblib.dump(model, "trichy_hunger_model.pkl")
print("✅ Model saved as 'trichy_hunger_model.pkl'")
