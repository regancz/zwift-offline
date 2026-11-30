import os
import shutil
import sys
import unittest
from unittest import mock

# Keep test runners consistent regardless of how they resolve imports.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))

import zwift_offline as zo


PLAYER_ID = 991199


def fake_garth():
    garth = mock.MagicMock()
    garth.client.oauth2_token.expired = False
    return garth


class GarminUploadTests(unittest.TestCase):
    def setUp(self):
        self.player_dir = os.path.join(zo.STORAGE_DIR, str(PLAYER_ID))
        self.tokens_dir = os.path.join(self.player_dir, 'garth')
        self.credentials_file = os.path.join(self.player_dir, 'garmin_credentials.bin')
        os.makedirs(self.tokens_dir, exist_ok=True)
        self.activity = mock.Mock(fit_filename='ride.fit', fit=b'fit-bytes')

    def tearDown(self):
        shutil.rmtree(self.player_dir, ignore_errors=True)

    def write_tokens(self):
        with open(os.path.join(self.tokens_dir, 'oauth1_token.json'), 'w') as f:
            f.write('{}')

    def run_upload(self, garth):
        with mock.patch.dict(sys.modules, {'garth': garth}):
            with mock.patch('time.sleep'):
                zo.garmin_upload(PLAYER_ID, self.activity)

    def test_missing_oauth1_token_skips_without_touching_garth(self):
        garth = fake_garth()

        self.run_upload(garth)

        garth.resume.assert_not_called()
        garth.client.post.assert_not_called()

    def test_transient_upload_failure_is_retried(self):
        self.write_tokens()
        garth = fake_garth()
        garth.client.post.side_effect = [RuntimeError('boom'), None]

        self.run_upload(garth)

        self.assertEqual(2, garth.client.post.call_count)

    def test_resume_failure_is_retried(self):
        self.write_tokens()
        garth = fake_garth()
        garth.resume.side_effect = [RuntimeError('expired tokens'), None]

        self.run_upload(garth)

        garth.client.post.assert_called_once()

    def test_relogin_with_saved_credentials_when_retries_exhausted(self):
        self.write_tokens()
        with zo.app.test_request_context('/'):
            zo.encrypt_credentials(self.credentials_file, ('rider@example.com', 'pw'))
        garth = fake_garth()
        garth.client.post.side_effect = RuntimeError('down')

        self.run_upload(garth)

        self.assertEqual(4, garth.client.post.call_count)  # 3 retries + 1 after re-login
        garth.login.assert_called_once_with('rider@example.com', 'pw')


if __name__ == "__main__":
    unittest.main()
