import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, REPO_ROOT)
sys.path.insert(0, os.path.join(REPO_ROOT, 'scripts'))


def load_fetch_offline_dlc(test_case):
    try:
        import fetch_offline_dlc
    except ImportError as exc:
        test_case.fail(f"scripts/fetch_offline_dlc is not implemented: {exc}")
    return fetch_offline_dlc


class FetchOfflineDlcTests(unittest.TestCase):
    def setUp(self):
        self.fetch = load_fetch_offline_dlc(self)
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.fetch.SERVE_ROOT = self.tmp

    def run_main(self):
        with mock.patch.dict(os.environ, {'ZWIFT_USER': 'user@example.com',
                                          'ZWIFT_PASS': 'secret'}):
            with mock.patch.object(self.fetch, 'bypass_hosts', mock.MagicMock()):
                with mock.patch('online_sync.post_credentials',
                                return_value=('tok', 'refresh', 1)) as login:
                    with mock.patch.object(self.fetch, 'download',
                                           side_effect=[(200, b'{"dlc":1}'),
                                                        (200, b'manifest')]) as download:
                        self.fetch.main()
        return login, download

    def test_login_reuses_online_sync_credentials_flow(self):
        login, _ = self.run_main()

        login.assert_called_once()
        _, user, password = login.call_args.args
        self.assertEqual('user@example.com', user)
        self.assertEqual('secret', password)

    def test_dlc_config_and_patch_manifest_mirrored_to_serve_root(self):
        _, download = self.run_main()

        self.assertEqual(2, download.call_count)
        for call in download.call_args_list:
            self.assertEqual('tok', call.args[1] if len(call.args) > 1
                             else call.kwargs['token'])
        config = os.path.join(self.tmp, 'api', 'assetcms', 'delivery', 'tenant',
                              'production', 'static', 'asset', 'dlc_asset', 'zwift', 'dlc')
        mirrored_configs = [os.path.join(root, name)
                            for root, _, names in os.walk(config) for name in names]
        self.assertEqual(1, len(mirrored_configs))
        with open(mirrored_configs[0], 'rb') as f:
            self.assertEqual(b'{"dlc":1}', f.read())
        with open(os.path.join(self.tmp, 'api', 'game-asset-patching-service', 'manifest'), 'rb') as f:
            self.assertEqual(b'manifest', f.read())


if __name__ == "__main__":
    unittest.main()
