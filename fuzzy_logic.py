import numpy as np
import skfuzzy as fuzz
from skfuzzy import control as ctrl


class AirQualityFuzzySystem:

    def __init__(self):
        # Input variables with full ranges
        self.co2 = ctrl.Antecedent(np.arange(400, 20001, 10), 'co2')  # 400-20000 ppm
        self.tvoc = ctrl.Antecedent(np.arange(0, 5001, 10), 'tvoc')   # 0-5000 ppb
        self.temp = ctrl.Antecedent(np.arange(5, 45, 0.1), 'temp')
        self.humidity = ctrl.Antecedent(np.arange(0, 101, 1), 'humidity')

        # Output variable
        self.air_quality = ctrl.Consequent(np.arange(0, 101, 1), 'air_quality')

        self._define_membership_functions()
        self._define_rules()

        # Build control system
        self.control_system = ctrl.ControlSystem(self.rules)
        self.simulator = ctrl.ControlSystemSimulation(self.control_system)

    def _define_membership_functions(self):
        # CO2 (ppm) - full range 400-20000
        self.co2['low'] = fuzz.trapmf(self.co2.universe, [400, 400, 800, 1100])
        self.co2['medium'] = fuzz.trimf(self.co2.universe, [900, 1200, 1500])
        self.co2['high'] = fuzz.trapmf(self.co2.universe, [1400, 1700, 20000, 20000])

        # TVOC (ppb) - full range 0-5000
        self.tvoc['low'] = fuzz.trapmf(self.tvoc.universe, [0, 0, 250, 400])
        self.tvoc['medium'] = fuzz.trimf(self.tvoc.universe, [350, 500, 650])
        self.tvoc['high'] = fuzz.trapmf(self.tvoc.universe, [600, 750, 5000, 5000])

        # Temperature (C) - 5-45, symmetric around 25
        self.temp['cold'] = fuzz.trapmf(self.temp.universe, [5, 5, 15, 20])
        self.temp['comfortable'] = fuzz.trimf(self.temp.universe, [18, 25, 32])
        self.temp['hot'] = fuzz.trapmf(self.temp.universe, [30, 35, 45, 45])

        # Humidity (%) - 0-100, symmetric around 50
        self.humidity['dry'] = fuzz.trapmf(self.humidity.universe, [0, 0, 30, 40])
        self.humidity['normal'] = fuzz.trimf(self.humidity.universe, [35, 50, 65])
        self.humidity['humid'] = fuzz.trapmf(self.humidity.universe, [60, 70, 100, 100])

        # Air Quality output (0-100)
        self.air_quality['very_poor'] = fuzz.trapmf(self.air_quality.universe, [0, 0, 20, 35])
        self.air_quality['poor'] = fuzz.trimf(self.air_quality.universe, [25, 40, 55])
        self.air_quality['moderate'] = fuzz.trimf(self.air_quality.universe, [45, 60, 75])
        self.air_quality['good'] = fuzz.trimf(self.air_quality.universe, [65, 80, 90])
        self.air_quality['excellent'] = fuzz.trapmf(self.air_quality.universe, [85, 95, 100, 100])

    def _define_rules(self):
        self.rules = [
            # EXCELLENT: both CO2 and TVOC low
            ctrl.Rule(self.co2['low'] & self.tvoc['low'],
                     self.air_quality['excellent']),

            # GOOD: one low, one medium
            ctrl.Rule(self.co2['low'] & self.tvoc['medium'],
                     self.air_quality['good']),
            ctrl.Rule(self.co2['medium'] & self.tvoc['low'],
                     self.air_quality['good']),

            # MODERATE: both medium, or one low + one high
            ctrl.Rule(self.co2['medium'] & self.tvoc['medium'],
                     self.air_quality['moderate']),
            ctrl.Rule(self.co2['low'] & self.tvoc['high'],
                     self.air_quality['moderate']),
            ctrl.Rule(self.co2['high'] & self.tvoc['low'],
                     self.air_quality['moderate']),
            # Extreme temperature/humidity
            ctrl.Rule(self.temp['cold'] & self.humidity['dry'],
                     self.air_quality['moderate']),
            ctrl.Rule(self.temp['hot'] & self.humidity['humid'],
                     self.air_quality['moderate']),

            # POOR: one medium + one high
            ctrl.Rule(self.co2['medium'] & self.tvoc['high'],
                     self.air_quality['poor']),
            ctrl.Rule(self.co2['high'] & self.tvoc['medium'],
                     self.air_quality['poor']),

            # VERY POOR: both high
            ctrl.Rule(self.co2['high'] & self.tvoc['high'],
                     self.air_quality['very_poor']),
        ]

    def compute(self, co2_val, tvoc_val, temp_val, humidity_val):
        try:
            self.simulator.input['co2'] = co2_val
            self.simulator.input['tvoc'] = tvoc_val
            self.simulator.input['temp'] = temp_val
            self.simulator.input['humidity'] = humidity_val

            self.simulator.compute()

            output_value = self.simulator.output['air_quality']

            membership_values = self._calculate_memberships(co2_val, tvoc_val, temp_val, humidity_val)
            active_rules = self._get_active_rules(membership_values)
            membership_plots = self._generate_membership_plots(co2_val, tvoc_val, temp_val, humidity_val)
            defuzz_plot = self._generate_defuzzification_plot()
            defuzz_plot['centroid'] = output_value

            return {
                'output_value': round(output_value, 2),
                'output_label': self._get_quality_label(output_value),
                'membership_values': membership_values,
                'active_rules': active_rules,
                'membership_plots': membership_plots,
                'defuzzification_plot': defuzz_plot,
                'inputs': {
                    'co2': co2_val,
                    'tvoc': tvoc_val,
                    'temp': temp_val,
                    'humidity': humidity_val
                }
            }
        except Exception as e:
            print(f"Fuzzy computation error: {e}")
            return None

    def _calculate_memberships(self, co2_val, tvoc_val, temp_val, humidity_val):
        return {
            'co2': {
                'low': float(fuzz.interp_membership(self.co2.universe, self.co2['low'].mf, co2_val)),
                'medium': float(fuzz.interp_membership(self.co2.universe, self.co2['medium'].mf, co2_val)),
                'high': float(fuzz.interp_membership(self.co2.universe, self.co2['high'].mf, co2_val))
            },
            'tvoc': {
                'low': float(fuzz.interp_membership(self.tvoc.universe, self.tvoc['low'].mf, tvoc_val)),
                'medium': float(fuzz.interp_membership(self.tvoc.universe, self.tvoc['medium'].mf, tvoc_val)),
                'high': float(fuzz.interp_membership(self.tvoc.universe, self.tvoc['high'].mf, tvoc_val))
            },
            'temp': {
                'cold': float(fuzz.interp_membership(self.temp.universe, self.temp['cold'].mf, temp_val)),
                'comfortable': float(fuzz.interp_membership(self.temp.universe, self.temp['comfortable'].mf, temp_val)),
                'hot': float(fuzz.interp_membership(self.temp.universe, self.temp['hot'].mf, temp_val))
            },
            'humidity': {
                'dry': float(fuzz.interp_membership(self.humidity.universe, self.humidity['dry'].mf, humidity_val)),
                'normal': float(fuzz.interp_membership(self.humidity.universe, self.humidity['normal'].mf, humidity_val)),
                'humid': float(fuzz.interp_membership(self.humidity.universe, self.humidity['humid'].mf, humidity_val))
            }
        }

    def _get_active_rules(self, memberships):
        active = []
        threshold = 0.01

        rules_definition = [
            {'id': 1, 'antecedent': 'CO2=Low AND TVOC=Low',
             'consequent': 'Quality=Excellent',
             'activation': min(memberships['co2']['low'], memberships['tvoc']['low'])},

            {'id': 2, 'antecedent': 'CO2=Low AND TVOC=Medium',
             'consequent': 'Quality=Good',
             'activation': min(memberships['co2']['low'], memberships['tvoc']['medium'])},
            {'id': 3, 'antecedent': 'CO2=Medium AND TVOC=Low',
             'consequent': 'Quality=Good',
             'activation': min(memberships['co2']['medium'], memberships['tvoc']['low'])},

            {'id': 4, 'antecedent': 'CO2=Medium AND TVOC=Medium',
             'consequent': 'Quality=Moderate',
             'activation': min(memberships['co2']['medium'], memberships['tvoc']['medium'])},
            {'id': 5, 'antecedent': 'CO2=Low AND TVOC=High',
             'consequent': 'Quality=Moderate',
             'activation': min(memberships['co2']['low'], memberships['tvoc']['high'])},
            {'id': 6, 'antecedent': 'CO2=High AND TVOC=Low',
             'consequent': 'Quality=Moderate',
             'activation': min(memberships['co2']['high'], memberships['tvoc']['low'])},
            {'id': 7, 'antecedent': 'Temp=Cold AND Humidity=Dry',
             'consequent': 'Quality=Moderate',
             'activation': min(memberships['temp']['cold'], memberships['humidity']['dry'])},
            {'id': 8, 'antecedent': 'Temp=Hot AND Humidity=Humid',
             'consequent': 'Quality=Moderate',
             'activation': min(memberships['temp']['hot'], memberships['humidity']['humid'])},

            {'id': 9, 'antecedent': 'CO2=Medium AND TVOC=High',
             'consequent': 'Quality=Poor',
             'activation': min(memberships['co2']['medium'], memberships['tvoc']['high'])},
            {'id': 10, 'antecedent': 'CO2=High AND TVOC=Medium',
             'consequent': 'Quality=Poor',
             'activation': min(memberships['co2']['high'], memberships['tvoc']['medium'])},

            {'id': 11, 'antecedent': 'CO2=High AND TVOC=High',
             'consequent': 'Quality=Very Poor',
             'activation': min(memberships['co2']['high'], memberships['tvoc']['high'])},
        ]

        for rule in rules_definition:
            if rule['activation'] > threshold:
                active.append({
                    'id': rule['id'],
                    'antecedent': rule['antecedent'],
                    'consequent': rule['consequent'],
                    'activation': round(rule['activation'], 3)
                })

        active.sort(key=lambda x: x['activation'], reverse=True)
        return active

    def _generate_membership_plots(self, co2_val, tvoc_val, temp_val, humidity_val):
        # Clip values for display only (vertical line), full range used for computation
        co2_display = np.clip(co2_val, 400, 2000)
        tvoc_display = np.clip(tvoc_val, 0, 1000)
        temp_display = np.clip(temp_val, 5, 45)
        humidity_display = np.clip(humidity_val, 0, 100)

        # Send only visual range for charts (400-2000, 0-1000)
        co2_mask = (self.co2.universe >= 400) & (self.co2.universe <= 2000)
        tvoc_mask = (self.tvoc.universe >= 0) & (self.tvoc.universe <= 1000)

        return {
            'co2': {
                'universe': self.co2.universe[co2_mask].tolist(),
                'low': self.co2['low'].mf[co2_mask].tolist(),
                'medium': self.co2['medium'].mf[co2_mask].tolist(),
                'high': self.co2['high'].mf[co2_mask].tolist(),
                'current_value': float(co2_display)
            },
            'tvoc': {
                'universe': self.tvoc.universe[tvoc_mask].tolist(),
                'low': self.tvoc['low'].mf[tvoc_mask].tolist(),
                'medium': self.tvoc['medium'].mf[tvoc_mask].tolist(),
                'high': self.tvoc['high'].mf[tvoc_mask].tolist(),
                'current_value': float(tvoc_display)
            },
            'temp': {
                'universe': self.temp.universe.tolist(),
                'cold': self.temp['cold'].mf.tolist(),
                'comfortable': self.temp['comfortable'].mf.tolist(),
                'hot': self.temp['hot'].mf.tolist(),
                'current_value': float(temp_display)
            },
            'humidity': {
                'universe': self.humidity.universe.tolist(),
                'dry': self.humidity['dry'].mf.tolist(),
                'normal': self.humidity['normal'].mf.tolist(),
                'humid': self.humidity['humid'].mf.tolist(),
                'current_value': float(humidity_display)
            }
        }

    def _generate_defuzzification_plot(self):
        return {
            'universe': self.air_quality.universe.tolist()[::1],
            'very_poor': self.air_quality['very_poor'].mf.tolist()[::1],
            'poor': self.air_quality['poor'].mf.tolist()[::1],
            'moderate': self.air_quality['moderate'].mf.tolist()[::1],
            'good': self.air_quality['good'].mf.tolist()[::1],
            'excellent': self.air_quality['excellent'].mf.tolist()[::1]
        }

    def _get_quality_label(self, value):
        if value >= 85:
            return 'Excellent'
        elif value >= 65:
            return 'Good'
        elif value >= 45:
            return 'Moderate'
        elif value >= 25:
            return 'Poor'
        else:
            return 'Very Poor'

fuzzy_system = AirQualityFuzzySystem()
