# price_model.py

import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_squared_error, r2_score
import joblib

# -----------------------------
# 1. Load Dataset
# -----------------------------
df = pd.read_csv("surplus_food_price_dataset_1000rows.csv")

# -----------------------------
# 2. Encode Categorical Columns
# -----------------------------
label_cols = ["FoodType", "DemandLevel", "DayType", "Category"]

encoders = {}

for col in label_cols:
    le = LabelEncoder()
    df[col] = le.fit_transform(df[col])
    encoders[col] = le

# Save encoders for Flask prediction use later
joblib.dump(encoders, "price_encoders.joblib")

# -----------------------------
# 3. Split Inputs & Target
# -----------------------------
X = df.drop("RecommendedPrice", axis=1)
y = df["RecommendedPrice"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# -----------------------------
# 4. Train Model
# -----------------------------
model = RandomForestRegressor(
    n_estimators=300,
    max_depth=12,
    random_state=42
)

model.fit(X_train, y_train)

# -----------------------------
# 5. Evaluate
# -----------------------------
pred = model.predict(X_test)

mse = mean_squared_error(y_test, pred)
r2 = r2_score(y_test, pred)

print("Model Performance")
print("------------------")
print(f"Mean Squared Error: {mse:.2f}")
print(f"R² Score: {r2:.3f}")

# -----------------------------
# 6. Save the Model
# -----------------------------
joblib.dump(model, "price_model.joblib")

print("\nModel saved as price_model.joblib")
print("Encoders saved as price_encoders.joblib")
