import json
import os
import shutil
import sys
import unittest

# zwift_offline resolves protobuf/ via sys.path[0]; make that the repo root
# so the module imports the same way under unittest discover and pytest.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))

import zwift_offline as zo
import login_pb2


PLAYER_ID = 1
STALE_CONFIG = {
    "cycling_levels": [{"level": 1, "xp": 0, "drops": 0}],
    "running_levels": [{"level": 1, "xp": 0, "drops": 0}],
    "f3": 1,
    "f4": 1,
    "f5": 1,
}


class LoginEconomyRefreshTests(unittest.TestCase):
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
        zo.global_relay = {}  # run_standalone() injects this at server start

    def setUp(self):
        self.profile_dir = os.path.join(zo.STORAGE_DIR, str(PLAYER_ID))
        self.created_profile_dir = not os.path.isdir(self.profile_dir)
        os.makedirs(self.profile_dir, exist_ok=True)
        self.config_path = os.path.join(self.profile_dir, 'economy_config.txt')
        with open(self.config_path, 'w') as f:
            json.dump(STALE_CONFIG, f)

    def tearDown(self):
        if os.path.isfile(self.config_path):
            os.remove(self.config_path)
        if self.created_profile_dir and os.path.isdir(self.profile_dir):
            shutil.rmtree(self.profile_dir)

    def test_login_replaces_stale_config_with_official_levels(self):
        request = login_pb2.LoginRequest()
        request.key = b'test-key'

        with zo.app.test_request_context('/api/users/login', method='POST',
                                         data=request.SerializeToString()):
            data, status = zo.api_users_login()

        self.assertEqual(200, status)
        with open(self.config_path) as f:
            saved_config = json.load(f)
        with open(os.path.join(zo.SCRIPT_DIR, 'data', 'economy_config.txt')) as f:
            default_config = json.load(f)

        self.assertEqual(default_config, saved_config)


if __name__ == "__main__":
    unittest.main()
