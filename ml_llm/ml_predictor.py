import os
import joblib
import pandas as pd
from sklearn.preprocessing import LabelEncoder
from sklearn.model_selection import train_test_split
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

MODEL_DIR = "models"
MODEL_PATH = os.path.join(MODEL_DIR, "xgb_model.pkl")
LE_MACHINE_PATH = os.path.join(MODEL_DIR, "le_machine.pkl")
LE_TARGET_PATH = os.path.join(MODEL_DIR, "le_target.pkl")

class MLPredictor:
    def __init__(self, dataset_path="updated_machine_dataset.csv"):
        os.makedirs(MODEL_DIR, exist_ok=True)
        self.dataset_path = dataset_path

        if os.path.exists(MODEL_PATH) and os.path.exists(LE_MACHINE_PATH) and os.path.exists(LE_TARGET_PATH):
            self.model = joblib.load(MODEL_PATH)
            self.le_machine = joblib.load(LE_MACHINE_PATH)
            self.le_target = joblib.load(LE_TARGET_PATH)
            print("✅ Loaded ML model and encoders from disk")
        else:
            print("⚡ Training new model...")
            self.train_model()

    def train_model(self):
        df = pd.read_csv(self.dataset_path)

        # Encode categorical
        self.le_machine = LabelEncoder()
        df['machine_type'] = self.le_machine.fit_transform(df['machine_type'])

        self.le_target = LabelEncoder()
        df['failure_type'] = self.le_target.fit_transform(df['failure_type'])

        # Features
        X = df.drop(columns=['failure_type', 'machine_id', 'timestamp'])
        y = df['failure_type']

        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

        sample_weights = compute_sample_weight(class_weight='balanced', y=y_train)

        self.model = XGBClassifier(eval_metric='mlogloss')
        self.model.fit(X_train, y_train, sample_weight=sample_weights)

        # Save model
        joblib.dump(self.model, MODEL_PATH)
        joblib.dump(self.le_machine, LE_MACHINE_PATH)
        joblib.dump(self.le_target, LE_TARGET_PATH)
        print("✅ Model trained and saved")

    def predict(self, input_data):
        df_input = pd.DataFrame([input_data])

        # Drop non-numeric columns
        df_input = df_input.drop(columns=['machine_id', 'timestamp'], errors='ignore')

        # Encode machine_type
        df_input['machine_type'] = self.le_machine.transform(df_input['machine_type'])

        pred = self.model.predict(df_input)
        return self.le_target.inverse_transform(pred)[0]
