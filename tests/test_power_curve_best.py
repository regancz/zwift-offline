import os
import sys
import time
import unittest

# zwift_offline resolves protobuf/ via sys.path[0]; make that the repo root
# so the module imports the same way under unittest discover and pytest.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))

import zwift_offline as zo
import profile_pb2


PLAYER_ID = 1


def call_power_curve_best(option, **params):
    with zo.app.test_request_context('/api/power-curve/best/%s' % option, query_string=params):
        data, status = zo.api_power_curve_best(option)
    return data, status


class PowerCurveBestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Mirror the login wiring run_standalone() does at server start.
        from flask_login import LoginManager
        zo.login_manager = LoginManager()
        zo.login_manager.session_protection = None
        zo.login_manager.anonymous_user = zo.AnonUser
        zo.AnonUser.player_id = PLAYER_ID

        @zo.login_manager.user_loader
        def load_user(uid):
            return zo.db.session.get(zo.User, int(uid))

        zo.login_manager.init_app(zo.app)

    def setUp(self):
        with zo.app.app_context():
            zo.PowerCurve.query.filter_by(player_id=PLAYER_ID).delete()
            zo.db.session.commit()

    def tearDown(self):
        zo.player_partial_profiles.pop(PLAYER_ID, None)
        with zo.app.app_context():
            zo.PowerCurve.query.filter_by(player_id=PLAYER_ID).delete()
            zo.db.session.commit()

    def add_power_curve(self, seconds, power, timestamp):
        with zo.app.app_context():
            zo.db.session.add(zo.PowerCurve(player_id=PLAYER_ID, time=str(seconds),
                                            power=power, power_wkg=0.0, timestamp=timestamp))
            zo.db.session.commit()

    def parse_response(self, data):
        message = profile_pb2.PowerCurveAggregationMsg()
        message.ParseFromString(data)
        return message

    def test_all_time_returns_best_effort_for_every_duration(self):
        now = int(time.time())
        self.add_power_curve(5, 300, now)
        self.add_power_curve(5, 250, now)
        self.add_power_curve(30, 250, now)

        data, status = call_power_curve_best('all-time')

        self.assertEqual(200, status)
        message = self.parse_response(data)
        self.assertEqual({'5', '30'}, set(message.watts.keys()))
        self.assertEqual(300.0, message.watts['5'].power)
        self.assertEqual(250.0, message.watts['30'].power)

    def test_all_time_sets_point_timestamp(self):
        timestamp = int(time.time()) - 1000
        self.add_power_curve(30, 250, timestamp)

        data, status = call_power_curve_best('all-time')

        self.assertEqual(200, status)
        message = self.parse_response(data)
        self.assertEqual(timestamp, message.watts['30'].timestamp)

    def test_all_time_includes_watts_per_kg_from_player_weight(self):
        partial_profile = zo.PartialProfile()
        partial_profile.player_id = PLAYER_ID
        partial_profile.weight_in_grams = 70000
        zo.player_partial_profiles[PLAYER_ID] = partial_profile
        self.add_power_curve(30, 250, int(time.time()))

        data, status = call_power_curve_best('all-time')

        self.assertEqual(200, status)
        message = self.parse_response(data)
        self.assertEqual(3.57, message.watts_per_kg['30'].power)

    def test_last_only_returns_points_inside_the_window(self):
        now = int(time.time())
        self.add_power_curve(60, 400, now - 10 * 86400)
        self.add_power_curve(60, 200, now - 60)

        data, status = call_power_curve_best('last', days=1)

        self.assertEqual(200, status)
        message = self.parse_response(data)
        self.assertEqual({'60'}, set(message.watts.keys()))
        self.assertEqual(200.0, message.watts['60'].power)

    def test_last_without_days_parameter_is_bad_request(self):
        data, status = call_power_curve_best('last')

        self.assertEqual(400, status)

    def test_unknown_option_is_not_found(self):
        data, status = call_power_curve_best('whatever')

        self.assertEqual(404, status)


if __name__ == "__main__":
    unittest.main()
