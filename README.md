# Neuro-Fuzzy Air Quality Monitoring System

An IoT indoor air quality monitoring system that combines an ESP32 sensor station with a Raspberry Pi 5 server. The ESP32 reads CO2, TVOC, temperature, and humidity every 6 seconds, then sends the data over WiFi/MQTT to a Flask backend. The backend evaluates air quality through two fuzzy inference methods: a Mamdani system with fixed expert rules and an ANFIS model that learns from collected data. Results are displayed live in the browser via WebSocket and stored in SQLite.

## Hardware

- **MCU:** ESP32
- **Sensors:** SGP30 (eCO2 + TVOC), AHT20 (temperature + humidity), BMP280 (pressure)
- **Communication:** I2C for sensors, WiFi/MQTT for data transmission
- **Status LED:** CJMCU RGB LED module for connection state feedback
- **Server:** Raspberry Pi 5 running Mosquitto MQTT broker

![Hardware Assembly](docs/images/ansamblu.jpg)

### Wiring Diagram

![Wiring Diagram](docs/images/electric_schema.png)

## Fuzzy System (Mamdani)

The Mamdani system converts crisp sensor values into fuzzy degrees of membership using trapezoidal and triangular functions. Each input can partially belong to multiple categories at the same time. For example, a CO2 reading of 1000 ppm might be 30% "Low" and 70% "Medium" simultaneously. This is the fuzzification step.

Trapezoidal functions define edge categories (Low, High) with a flat plateau of full membership. Triangular functions define middle categories (Medium) with a single peak.

### Input Variables

| Variable | Range | Membership Functions |
|----------|-------|---------------------|
| CO2 | 400 - 20,000 ppm | Low, Medium, High |
| TVOC | 0 - 5,000 ppb | Low, Medium, High |
| Temperature | 5 - 45 °C | Cold, Comfortable, Hot |
| Humidity | 0 - 100 % | Dry, Normal, Humid |

### Output Variable

Air Quality score from 0 to 100 with 5 categories: Very Poor, Poor, Moderate, Good, Excellent.

### Rule Base

11 IF-THEN rules using AND (min) operator. Examples:
- `IF CO2=Low AND TVOC=Low THEN Quality=Excellent`
- `IF CO2=High AND TVOC=High THEN Quality=Very Poor`
- `IF Temp=Hot AND Humidity=Humid THEN Quality=Moderate`

After all rules fire, their outputs are aggregated and defuzzified using the centroid method, which computes the center of gravity of the combined fuzzy output area to produce the final crisp score.

## ANFIS

While Mamdani relies on fixed rules written by an expert, ANFIS (Adaptive Neuro-Fuzzy Inference System) learns its parameters directly from collected sensor data. It implements a Takagi-Sugeno-Kang (TSK) model where each rule output is a linear function of the inputs rather than a fuzzy set.

The system uses Gaussian membership functions whose mean and standard deviation are derived from the statistical distribution of stored measurements. The linear consequent coefficients are computed via Ridge regression, trained separately for different quality regions (good, medium, poor).

Training happens automatically in a background thread. The first training runs after 100 measurements are collected, then the model retrains every 100 new samples to adapt to changing conditions. ANFIS also provides a future prediction by extrapolating linear trends from recent data.

## Web Interface

### Dashboard (Auto Mode)

The main dashboard displays live sensor readings (CO2, TVOC, Temperature, Humidity) from the ESP32, the Mamdani fuzzy quality score with its label, and the ANFIS prediction with training sample count. The right panel shows membership function charts for all four inputs, with dashed vertical lines marking the current sensor values.

![Dashboard Auto Mode](docs/images/photo_1.png)

### Manual Testing Mode

Manual mode replaces live sensor data with adjustable sliders for each input, allowing exploration of the fuzzy system across different scenarios without physical sensors.

![Manual Mode](docs/images/photo_2.png)

### Membership Functions

Each chart plots the membership functions for one input variable. The dashed vertical line marks the current value, and colored badges below show the computed degree for each category (e.g. Low: 1.00, Medium: 0.00, High: 0.00).

![Membership Functions](docs/images/photo_3.png)

### Active Rules & Defuzzification

The active rules section lists which fuzzy rules are currently firing and their activation strength (alpha). The defuzzification chart shows all five output membership functions with the centroid line marking the final crisp score. A progress bar below displays the score visually on a 0 to 100 scale.

![Rules and Defuzzification](docs/images/photo_4.png)

## Setup

### Prerequisites

- Python 3.11+
- Mosquitto MQTT broker running on `localhost:1883`
- ESP32 station with sensors (or use Manual mode in the web UI)

### Installation

```bash
pip install -r requirements.txt
```

### Running

```bash
python app.py
```

Open `http://localhost:5000` in the browser.
