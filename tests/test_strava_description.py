import os
import shutil
import sys
import time
import unittest
from unittest import mock

# zwift_offline resolves protobuf/ via sys.path[0]; make that the repo root
# so the module imports the same way under unittest discover and pytest.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))

import zwift_offline as zo
import activity_pb2


PLAYER_ID = 1


class StravaDescriptionTests(unittest.TestCase):
    def setUp(self):
        self.profile_dir = os.path.join(zo.STORAGE_DIR, str(PLAYER_ID))
        self.created_profile_dir = not os.path.isdir(self.profile_dir)
        os.makedirs(self.profile_dir, exist_ok=True)
        self.token_path = os.path.join(self.profile_dir, 'strava_token.txt')
        with open(self.token_path, 'w') as f:
            f.write('client-id\nclient-secret\naccess-token\nrefresh-token\n%s\n'
                    % (int(time.time()) + 9999999))

    def tearDown(self):
        if os.path.isfile(self.token_path):
            os.remove(self.token_path)
        if self.created_profile_dir and os.path.isdir(self.profile_dir):
            shutil.rmtree(self.profile_dir)

    def make_activity(self, description):
        activity = activity_pb2.Activity()
        activity.player_id = PLAYER_ID
        activity.course_id = 1
        activity.name = 'Test Ride'
        activity.start_date = '2026-01-01'
        activity.fit_filename = 'test.fit'
        activity.fit = b'fit-bytes'
        if description is not None:
            activity.f5 = description
        return activity

    def upload(self, activity):
        with mock.patch.object(zo, 'Client') as client_class:
            zo.strava_upload(PLAYER_ID, activity)
        return client_class.return_value

    def test_upload_includes_client_composed_description(self):
        activity = self.make_activity('Sandworm Sprint\n- 12:34 Notable moment')

        client = self.upload(activity)

        client.upload_activity.assert_called_once()
        self.assertEqual('Sandworm Sprint\n- 12:34 Notable moment',
                         client.upload_activity.call_args.kwargs.get('description'))

    def test_upload_without_composed_description_sends_none(self):
        activity = self.make_activity(None)

        client = self.upload(activity)

        client.upload_activity.assert_called_once()
        self.assertIsNone(client.upload_activity.call_args.kwargs.get('description'))


if __name__ == "__main__":
    unittest.main()
