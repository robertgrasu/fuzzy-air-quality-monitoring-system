from flask import Flask, render_template, jsonify, request
from flask_socketio import SocketIO, emit
import paho.mqtt.client as mqtt
import json
from datetime import datetime
import os
from pathlib import Path
from fuzzy_logic import fuzzy_system
from database import db
from anfis_system import anfis_predictor
import threading
import time

app = Flask(__name__)
app.config['SECRET_KEY'] = 'secret!'
socketio = SocketIO(app, cors_allowed_origins="*")

current_data = {
    'esp32_1': None,
    'esp32_2': None
}

def on_connect(client, userdata, flags, rc):
    print("Connected to MQTT broker!")
    client.subscribe("esp32_meteo_1/data")
    client.subscribe("esp32_meteo_2/data")

def on_message(client, userdata, msg):
    try:
        if "data" in msg.topic:
            data = json.loads(msg.payload.decode())

            if "meteo_1" in msg.topic:
                device_id = 'esp32_1'
            elif "meteo_2" in msg.topic:
                device_id = 'esp32_2'
            else:
                return

            now = datetime.now()
            data['timestamp'] = now.strftime("%H:%M:%S")
            data['full_timestamp'] = now.strftime("%Y-%m-%d %H:%M:%S")

            current_data[device_id] = data

            if device_id == 'esp32_2':
                try:
                    co2_val = data.get('sgp30', {}).get('eco2', 400)
                    tvoc_val = data.get('sgp30', {}).get('tvoc', 0)
                    temp_val = data.get('avg_temp', 22)
                    humidity_val = data.get('aht20', {}).get('humidity', 50)

                    fuzzy_result = fuzzy_system.compute(co2_val, tvoc_val, temp_val, humidity_val)

                    db.save_measurement(
                        device_id=device_id,
                        co2=co2_val,
                        tvoc=tvoc_val,
                        temperature=temp_val,
                        humidity=humidity_val,
                        quality_mamdani=fuzzy_result['output_value'],
                        quality_label=fuzzy_result['output_label']
                    )
                except Exception as e:
                    print(f"DB save error: {e}")

            # Broadcast to all connected clients
            socketio.emit('mqtt_data', {
                'device': device_id,
                'data': data
            })

    except Exception as e:
        print(f"Error: {e}")

# MQTT Client setup
mqtt_client = mqtt.Client()
mqtt_client.on_connect = on_connect
mqtt_client.on_message = on_message
mqtt_client.connect("localhost", 1883, 60)
mqtt_client.loop_start()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/current')
def get_current():
    return jsonify(current_data)

@app.route('/api/fuzzy/<device>')
def get_fuzzy(device):
    if device == 'manual':
        # Manual mode - get values from query params
        try:
            co2_val = float(request.args.get('co2', 1000))
            tvoc_val = float(request.args.get('tvoc', 200))
            temp_val = float(request.args.get('temp', 22))
            humidity_val = float(request.args.get('humidity', 50))
        except (ValueError, TypeError):
            return jsonify({'error': 'Invalid parameter values'}), 400
    else:
        # Auto mode - data from device
        if device not in current_data or current_data[device] is None:
            return jsonify({'error': 'No data available'}), 404

        data = current_data[device]

        co2_val = data.get('sgp30', {}).get('eco2', 400)
        tvoc_val = data.get('sgp30', {}).get('tvoc', 0)
        temp_val = data.get('avg_temp', 22)
        humidity_val = data.get('aht20', {}).get('humidity', 50)

    fuzzy_result = fuzzy_system.compute(co2_val, tvoc_val, temp_val, humidity_val)

    if fuzzy_result is None:
        return jsonify({'error': 'Fuzzy computation failed'}), 500

    return jsonify(fuzzy_result)

@app.route('/api/anfis/predict')
def get_anfis_prediction():
    if current_data['esp32_2'] is None:
        return jsonify({'error': 'No data available'}), 404

    data = current_data['esp32_2']
    co2_val = data.get('sgp30', {}).get('eco2', 400)
    tvoc_val = data.get('sgp30', {}).get('tvoc', 0)
    temp_val = data.get('avg_temp', 22)
    humidity_val = data.get('aht20', {}).get('humidity', 50)

    anfis_result = anfis_predictor.predict(co2_val, tvoc_val, temp_val, humidity_val)

    return jsonify(anfis_result)

@app.route('/api/anfis/predict-future')
def get_anfis_future_prediction():
    minutes = int(request.args.get('minutes', 5))
    lookback = int(request.args.get('lookback', 20))

    future_result = anfis_predictor.predict_future(
        minutes_ahead=minutes,
        lookback=lookback
    )

    return jsonify(future_result)

@app.route('/api/anfis/train', methods=['POST'])
def train_anfis():
    min_samples = request.json.get('min_samples', 100) if request.json else 100

    success = anfis_predictor.train(min_samples=min_samples)

    if success:
        return jsonify({
            'status': 'success',
            'message': 'Model trained successfully',
            'training_size': anfis_predictor.training_size,
            'last_training': anfis_predictor.last_training.isoformat()
        })
    else:
        return jsonify({
            'status': 'error',
            'message': 'Insufficient data for training'
        }), 400

@app.route('/api/anfis/status')
def get_anfis_status():
    total = db.get_total_measurements('esp32_2')

    return jsonify({
        'trained': anfis_predictor.trained,
        'training_size': anfis_predictor.training_size,
        'last_training': anfis_predictor.last_training.isoformat() if anfis_predictor.last_training else None,
        'total_measurements': total,
        'ready': anfis_predictor.trained and total >= 100
    })

# Background ANFIS auto-trainer
def background_anfis_trainer():
    last_count = 0
    min_samples_for_training = 100  # Minimum 100 measurements 
    retrain_every = 100  # Retrain every 100 new measurements

    while True:
        try:
            time.sleep(30) 

            current_count = db.get_total_measurements('esp32_2')

            # First training when minimum is reached
            if not anfis_predictor.trained and current_count >= min_samples_for_training:
                print(f"\nFirst ANFIS training: {current_count} measurements")
                if anfis_predictor.train(min_samples=min_samples_for_training):
                    last_count = current_count
                    print(f"ANFIS trained for the first time!")

            # Subsequent retraining
            elif anfis_predictor.trained and current_count - last_count >= retrain_every:
                print(f"\nRetraining ANFIS: {current_count} measurements")
                if anfis_predictor.train(min_samples=min_samples_for_training):
                    last_count = current_count
                    print(f"ANFIS retrained!")

        except Exception as e:
            print(f"Background trainer error: {e}")
            time.sleep(30)

if __name__ == '__main__':
    trainer_thread = threading.Thread(target=background_anfis_trainer, daemon=True)
    trainer_thread.start()
    print("Background ANFIS trainer started")

    socketio.run(app, host='0.0.0.0', port=5000, debug=True)
