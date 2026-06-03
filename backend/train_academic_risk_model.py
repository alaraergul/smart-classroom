import pandas as pd
import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score

DATASET_PATH = "student_academic_risk_training.csv"
MODEL_PATH = "academic_risk_model.pkl"

df = pd.read_csv(DATASET_PATH)

feature_columns = [
    "selected_course_attendance",
    "selected_course_avg_grade",
    "other_courses_avg_attendance",
    "other_courses_avg_grade",
    "failed_courses_count",
    "courses_below_attendance_threshold",
]

X = df[feature_columns]
y = df["risk_level"]

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
    stratify=y,
)

model = RandomForestClassifier(
    n_estimators=150,
    max_depth=6,
    random_state=42,
)

model.fit(X_train, y_train)

y_pred = model.predict(X_test)

print("Accuracy:", round(accuracy_score(y_test, y_pred), 4))
print("\nClassification Report:\n")
print(classification_report(y_test, y_pred))

joblib.dump(model, MODEL_PATH)
print(f"Model saved to {MODEL_PATH}")