import sqlite3
from datetime import datetime
from pathlib import Path
import pandas as pd

DB_PATH = Path('data/measurements.db')

class Database:
    def __init__(self):
        DB_PATH.parent.mkdir(exist_ok=True)
        self.conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
        self._create_tables()

    def _create_tables(self):
        cursor = self.conn.cursor()

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS measurements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME NOT NULL,
                device_id TEXT NOT NULL,
                co2 REAL NOT NULL,
                tvoc REAL NOT NULL,
                temperature REAL NOT NULL,
                humidity REAL NOT NULL,
                quality_mamdani REAL,
                quality_label TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_timestamp
            ON measurements(timestamp DESC)
        ''')

        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_device
            ON measurements(device_id, timestamp DESC)
        ''')

        self.conn.commit()
        print("Database initialized successfully")

    def save_measurement(self, device_id, co2, tvoc, temperature, humidity,
                        quality_mamdani=None, quality_label=None):
        cursor = self.conn.cursor()

        cursor.execute('''
            INSERT INTO measurements
            (timestamp, device_id, co2, tvoc, temperature, humidity,
             quality_mamdani, quality_label)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            datetime.now(),
            device_id,
            co2,
            tvoc,
            temperature,
            humidity,
            quality_mamdani,
            quality_label
        ))

        self.conn.commit()
        return cursor.lastrowid

    def get_recent_measurements(self, device_id='esp32_2', limit=100):
        cursor = self.conn.cursor()

        cursor.execute('''
            SELECT timestamp, co2, tvoc, temperature, humidity,
                   quality_mamdani, quality_label
            FROM measurements
            WHERE device_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
        ''', (device_id, limit))

        return cursor.fetchall()

    def get_measurements_dataframe(self, device_id='esp32_2', limit=2000):
        query = '''
            SELECT co2, tvoc, temperature, humidity, quality_mamdani
            FROM measurements
            WHERE device_id = ? AND quality_mamdani IS NOT NULL
            ORDER BY timestamp DESC
            LIMIT ?
        '''

        df = pd.read_sql_query(query, self.conn, params=(device_id, limit))
        return df

    def get_total_measurements(self, device_id='esp32_2'):
        cursor = self.conn.cursor()
        cursor.execute(
            'SELECT COUNT(*) FROM measurements WHERE device_id = ?',
            (device_id,)
        )
        return cursor.fetchone()[0]

    def get_statistics(self, device_id='esp32_2'):
        cursor = self.conn.cursor()

        cursor.execute('''
            SELECT
                COUNT(*) as total,
                MIN(timestamp) as first_measurement,
                MAX(timestamp) as last_measurement,
                AVG(co2) as avg_co2,
                AVG(tvoc) as avg_tvoc,
                AVG(temperature) as avg_temp,
                AVG(humidity) as avg_humidity
            FROM measurements
            WHERE device_id = ?
        ''', (device_id,))

        return cursor.fetchone()

    def cleanup_old_data(self, days_to_keep=30):
        cursor = self.conn.cursor()

        cursor.execute('''
            DELETE FROM measurements
            WHERE timestamp < datetime('now', '-' || ? || ' days')
        ''', (days_to_keep,))

        deleted = cursor.rowcount
        self.conn.commit()

        cursor.execute('VACUUM')

        return deleted

    def close(self):
        self.conn.close()

db = Database()
