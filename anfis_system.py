import numpy as np
import skfuzzy as fuzz
from skfuzzy import control as ctrl
import pickle
from pathlib import Path
from datetime import datetime, timedelta
from database import db

MODEL_PATH = Path('data/anfis_model.pkl')

class ANFISPredictor:

    def __init__(self):
        self.model = None
        self.trained = False
        self.training_size = 0
        self.last_training = None
        self.load_model()

    def train(self, min_samples=100):
        print(f"\nStarting ANFIS training...")

        # Get data from DB
        df = db.get_measurements_dataframe(limit=2000)

        if len(df) < min_samples:
            print(f"Insufficient data: {len(df)}/{min_samples}")
            return False

        X = df[['co2', 'tvoc', 'temperature', 'humidity']].values
        y = df['quality_mamdani'].values

        print(f"Training data: {len(df)} measurements")

        # Compute adaptive membership function parameters from data
        self.model = {
            'type': 'anfis_tsk',
            'trained_at': datetime.now().isoformat(),
            'samples': len(df),

            # Learned CO2 parameters
            'co2_params': {
                'low_mean': np.percentile(X[:, 0], 25),
                'low_std': np.std(X[X[:, 0] < np.percentile(X[:, 0], 33), 0]),
                'medium_mean': np.percentile(X[:, 0], 50),
                'medium_std': np.std(X[(X[:, 0] >= np.percentile(X[:, 0], 33)) &
                                       (X[:, 0] <= np.percentile(X[:, 0], 67)), 0]),
                'high_mean': np.percentile(X[:, 0], 75),
                'high_std': np.std(X[X[:, 0] > np.percentile(X[:, 0], 67), 0]),
            },

            # Learned TVOC parameters
            'tvoc_params': {
                'low_mean': np.percentile(X[:, 1], 25),
                'low_std': np.std(X[X[:, 1] < np.percentile(X[:, 1], 33), 1]),
                'medium_mean': np.percentile(X[:, 1], 50),
                'medium_std': np.std(X[(X[:, 1] >= np.percentile(X[:, 1], 33)) &
                                       (X[:, 1] <= np.percentile(X[:, 1], 67)), 1]),
                'high_mean': np.percentile(X[:, 1], 75),
                'high_std': np.std(X[X[:, 1] > np.percentile(X[:, 1], 67), 1]),
            },

            # TSK coefficients learned via linear regression
            'tsk_coefficients': self._learn_tsk_coefficients(X, y),

            # Statistics
            'stats': {
                'co2_range': [float(X[:, 0].min()), float(X[:, 0].max())],
                'tvoc_range': [float(X[:, 1].min()), float(X[:, 1].max())],
                'temp_range': [float(X[:, 2].min()), float(X[:, 2].max())],
                'humidity_range': [float(X[:, 3].min()), float(X[:, 3].max())],
                'quality_mean': float(y.mean()),
                'quality_std': float(y.std()),
            }
        }

        self.trained = True
        self.training_size = len(df)
        self.last_training = datetime.now()

        self.save_model()

        print(f"ANFIS trained successfully!")
        print(f"  Samples: {len(df)}")
        print(f"  Model saved to {MODEL_PATH}")

        return True

    def _learn_tsk_coefficients(self, X, y):
        from sklearn.linear_model import Ridge

        coefficients = {}

        # Good quality region
        low_mask = y >= 80
        if np.sum(low_mask) > 10:
            model_low = Ridge(alpha=0.1)
            model_low.fit(X[low_mask], y[low_mask])
            coefficients['low'] = {
                'intercept': float(model_low.intercept_),
                'coef': model_low.coef_.tolist()
            }

        # Medium quality region
        medium_mask = (y >= 50) & (y < 80)
        if np.sum(medium_mask) > 10:
            model_medium = Ridge(alpha=0.1)
            model_medium.fit(X[medium_mask], y[medium_mask])
            coefficients['medium'] = {
                'intercept': float(model_medium.intercept_),
                'coef': model_medium.coef_.tolist()
            }

        # Poor quality region
        high_mask = y < 50
        if np.sum(high_mask) > 10:
            model_high = Ridge(alpha=0.1)
            model_high.fit(X[high_mask], y[high_mask])
            coefficients['high'] = {
                'intercept': float(model_high.intercept_),
                'coef': model_high.coef_.tolist()
            }

        return coefficients

    def _gaussian_membership(self, x, mean, std):
        return np.exp(-0.5 * ((x - mean) / std) ** 2)

    def predict(self, co2, tvoc, temperature, humidity):
        if not self.trained or self.model is None:
            return {
                'prediction': None,
                'label': 'Untrained',
                'error': 'Model not trained yet'
            }

        # Compute membership degrees using learned gaussian functions
        co2_low = self._gaussian_membership(co2, self.model['co2_params']['low_mean'], self.model['co2_params']['low_std'])
        co2_medium = self._gaussian_membership(co2, self.model['co2_params']['medium_mean'], self.model['co2_params']['medium_std'])
        co2_high = self._gaussian_membership(co2, self.model['co2_params']['high_mean'], self.model['co2_params']['high_std'])

        tvoc_low = self._gaussian_membership(tvoc, self.model['tvoc_params']['low_mean'], self.model['tvoc_params']['low_std'])
        tvoc_medium = self._gaussian_membership(tvoc, self.model['tvoc_params']['medium_mean'], self.model['tvoc_params']['medium_std'])
        tvoc_high = self._gaussian_membership(tvoc, self.model['tvoc_params']['high_mean'], self.model['tvoc_params']['high_std'])

        # Apply fuzzy rules with learned TSK coefficients
        x = np.array([co2, tvoc, temperature, humidity])
        outputs = []
        weights = []

        tsk = self.model['tsk_coefficients']

        # Rule: CO2 Low AND TVOC Low -> use LOW coefficients
        if 'low' in tsk:
            w = min(co2_low, tvoc_low)
            if w > 0.01:
                output = tsk['low']['intercept'] + np.dot(tsk['low']['coef'], x)
                outputs.append(output)
                weights.append(w)

        # Rule: CO2 Medium OR TVOC Medium -> use MEDIUM coefficients
        if 'medium' in tsk:
            w = max(min(co2_medium, tvoc_low), min(co2_low, tvoc_medium),
                   min(co2_medium, tvoc_medium))
            if w > 0.01:
                output = tsk['medium']['intercept'] + np.dot(tsk['medium']['coef'], x)
                outputs.append(output)
                weights.append(w)

        # Rule: CO2 High OR TVOC High -> use HIGH coefficients
        if 'high' in tsk:
            w = max(min(co2_high, tvoc_medium), min(co2_medium, tvoc_high),
                   min(co2_high, tvoc_high))
            if w > 0.01:
                output = tsk['high']['intercept'] + np.dot(tsk['high']['coef'], x)
                outputs.append(output)
                weights.append(w)

        # Weighted defuzzification
        if len(weights) == 0:
            prediction = self.model['stats']['quality_mean']
        else:
            weights = np.array(weights)
            outputs = np.array(outputs)
            prediction = np.sum(weights * outputs) / np.sum(weights)

        prediction = np.clip(prediction, 0, 100)

        if prediction >= 85:
            label = 'Excellent'
        elif prediction >= 65:
            label = 'Good'
        elif prediction >= 45:
            label = 'Moderate'
        elif prediction >= 25:
            label = 'Poor'
        else:
            label = 'Very Poor'

        return {
            'prediction': float(prediction),
            'label': label,
            'memberships': {
                'co2': {'low': float(co2_low), 'medium': float(co2_medium), 'high': float(co2_high)},
                'tvoc': {'low': float(tvoc_low), 'medium': float(tvoc_medium), 'high': float(tvoc_high)}
            },
            'model_info': {
                'trained_samples': self.training_size,
                'last_training': self.last_training.isoformat() if self.last_training else None
            }
        }

    def save_model(self):
        MODEL_PATH.parent.mkdir(exist_ok=True)
        with open(MODEL_PATH, 'wb') as f:
            pickle.dump(self.model, f)

    def load_model(self):
        if MODEL_PATH.exists():
            try:
                with open(MODEL_PATH, 'rb') as f:
                    self.model = pickle.load(f)
                self.trained = True
                self.training_size = self.model.get('samples', 0)
                self.last_training = datetime.fromisoformat(self.model.get('trained_at'))
                print(f"ANFIS model loaded ({self.training_size} samples)")
                return True
            except Exception as e:
                print(f"Error loading model: {e}")
                return False
        return False

    def predict_future(self, minutes_ahead=5, lookback=20):
        if not self.trained:
            return {
                'prediction': None,
                'label': 'Untrained',
                'error': 'Model not trained yet',
                'time_ahead': minutes_ahead
            }

        # Get last N measurements
        recent = db.get_recent_measurements(device_id='esp32_2', limit=lookback)

        if len(recent) < 10:
            return {
                'prediction': None,
                'label': 'Insufficient data',
                'error': f'Need at least 10 measurements, got {len(recent)}',
                'time_ahead': minutes_ahead
            }

        # Reverse to chronological order (oldest -> newest)
        recent = list(reversed(recent))

        timestamps = np.arange(len(recent))
        co2_values = np.array([r[1] for r in recent])
        tvoc_values = np.array([r[2] for r in recent])
        temp_values = np.array([r[3] for r in recent])
        humidity_values = np.array([r[4] for r in recent])

        # Linear trend extrapolation
        future_index = len(recent) + (minutes_ahead * 60 / 6)  # 6 sec per measurement

        co2_coef = np.polyfit(timestamps, co2_values, 1)
        co2_future = np.polyval(co2_coef, future_index)

        tvoc_coef = np.polyfit(timestamps, tvoc_values, 1)
        tvoc_future = np.polyval(tvoc_coef, future_index)

        temp_coef = np.polyfit(timestamps, temp_values, 1)
        temp_future = np.polyval(temp_coef, future_index)

        humidity_coef = np.polyfit(timestamps, humidity_values, 1)
        humidity_future = np.polyval(humidity_coef, future_index)

        # Clamp to realistic ranges
        co2_future = np.clip(co2_future, 400, 20000)
        tvoc_future = np.clip(tvoc_future, 0, 5000)
        temp_future = np.clip(temp_future, 5, 45)
        humidity_future = np.clip(humidity_future, 0, 100)

        # Run ANFIS on predicted values
        prediction_result = self.predict(
            co2=co2_future,
            tvoc=tvoc_future,
            temperature=temp_future,
            humidity=humidity_future
        )

        co2_trend = "↑" if co2_coef[0] > 0.5 else "↓" if co2_coef[0] < -0.5 else "→"
        tvoc_trend = "↑" if tvoc_coef[0] > 0.5 else "↓" if tvoc_coef[0] < -0.5 else "→"

        current_quality = recent[-1][5] if recent[-1][5] else 50
        quality_change = prediction_result['prediction'] - current_quality

        return {
            'prediction': prediction_result['prediction'],
            'label': prediction_result['label'],
            'time_ahead_minutes': minutes_ahead,
            'predicted_values': {
                'co2': float(co2_future),
                'tvoc': float(tvoc_future),
                'temperature': float(temp_future),
                'humidity': float(humidity_future)
            },
            'trends': {
                'co2': co2_trend,
                'tvoc': tvoc_trend,
                'co2_rate': float(co2_coef[0]),
                'tvoc_rate': float(tvoc_coef[0])
            },
            'quality_change': float(quality_change),
            'quality_direction': '↑' if quality_change > 2 else '↓' if quality_change < -2 else '→',
            'lookback_samples': len(recent),
            'model_info': {
                'trained_samples': self.training_size,
                'last_training': self.last_training.isoformat() if self.last_training else None
            }
        }

anfis_predictor = ANFISPredictor()
