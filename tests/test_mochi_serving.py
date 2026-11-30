import os
import shutil
import sys
import unittest

from werkzeug.exceptions import NotFound

# Keep test runners consistent regardless of how they resolve imports.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))

import zwift_offline as zo


SERVE_ROOT = os.path.join(zo.STORAGE_DIR, 'serve_root')
DEBUG_LOG = os.path.join(zo.STORAGE_DIR, 'debug_traffic.log')


def readable(response):
    # send_file responses stream through direct passthrough for the WSGI
    # server; tests read the buffer directly.
    response.direct_passthrough = False
    return response


class ServeRootServingTests(unittest.TestCase):
    def setUp(self):
        os.makedirs(SERVE_ROOT, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(SERVE_ROOT, ignore_errors=True)
        if os.path.isfile(DEBUG_LOG):
            os.remove(DEBUG_LOG)

    def place(self, relpath, content=b'payload'):
        path = os.path.join(SERVE_ROOT, relpath)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as f:
            f.write(content)
        return path

    def call_assetcms(self, path):
        with zo.app.test_request_context('/api/assetcms/%s' % path):
            return readable(zo.api_assetcms(path))

    def test_assetcms_serves_mirrored_file(self):
        self.place('api/assetcms/delivery/dlc_config.json', b'{"dlc":1}')

        response = self.call_assetcms('delivery/dlc_config.json')

        self.assertEqual(b'{"dlc":1}', response.get_data())

    def test_assetcms_download_suffix_is_stripped(self):
        self.place('api/assetcms/delivery/dlc_config.json', b'{"dlc":1}')

        response = self.call_assetcms('delivery/dlc_config.json/download')

        self.assertEqual(b'{"dlc":1}', response.get_data())

    def test_assetcms_zip_served_as_zip(self):
        self.place('api/assetcms/packages/pkg.zip', b'zipbytes')

        response = self.call_assetcms('packages/pkg.zip')

        self.assertEqual(b'zipbytes', response.get_data())
        self.assertEqual('application/zip', response.headers['Content-Type'])

    def test_assetcms_miss_keeps_null_stub(self):
        with zo.app.test_request_context('/api/assetcms/missing.json'):
            response = zo.api_assetcms('missing.json')

        self.assertEqual(200, response.status_code)
        self.assertIsNone(response.get_json())

    def test_asset_patching_content_served_or_404(self):
        self.place('api/game-asset-patching-service/routes/routes16.xml', b'<xml/>')

        with zo.app.test_request_context('/api/game-asset-patching-service/routes/routes16.xml'):
            response = readable(zo.api_asset_patching_content('routes/routes16.xml'))
        self.assertEqual(b'<xml/>', response.get_data())

        with zo.app.test_request_context('/api/game-asset-patching-service/routes/other.xml'):
            data, status = zo.api_asset_patching_content('routes/other.xml')
        self.assertEqual(404, status)

    def test_proto_empty_serves_patched_manifest(self):
        self.place('api/game-asset-patching-service/manifest', b'manifestbytes')

        with zo.app.test_request_context('/api/game-asset-patching-service/manifest'):
            response = readable(zo.api_proto_empty())

        self.assertEqual(b'manifestbytes', response.get_data())

    def test_feature_gate_access_returns_preexisting(self):
        with zo.app.test_request_context('/api/membership/profiles/me/feature-gate-access'):
            data, status, headers = zo.api_feature_gate_access()

        self.assertEqual(b'\x0a\x00', data)
        self.assertEqual(200, status)
        self.assertEqual('application/x-protobuf-lite', headers['Content-Type'])

    def test_unmatched_api_path_served_from_serve_root_and_logged(self):
        self.place('api/new/endpoint.json', b'{"new":1}')

        with zo.app.test_request_context('/api/new/endpoint.json'):
            response = readable(zo.api_not_found(None))

        self.assertEqual(b'{"new":1}', response.get_data())
        with open(DEBUG_LOG) as f:
            self.assertIn('UNMATCHED GET /api/new/endpoint.json', f.read())

    def test_unmatched_path_without_file_stays_404(self):
        error = NotFound()
        with zo.app.test_request_context('/api/nowhere.json'):
            response = zo.api_not_found(error)

        self.assertIs(error, response)


class MochiVariantGatingTests(unittest.TestCase):
    MANIFEST = os.path.join(zo.STORAGE_DIR, 'mochi', 'watopian', 'watopian.manifest.json')

    def tearDown(self):
        if os.path.isfile(self.MANIFEST):
            os.remove(self.MANIFEST)

    def load(self):
        return zo.load_variants(os.path.join(zo.SCRIPT_DIR, 'data', 'variants.txt'))

    def test_mochi_hidden_without_local_content(self):
        if os.path.isfile(self.MANIFEST):
            os.remove(self.MANIFEST)

        variants = self.load()

        self.assertFalse(variants['game_mochi'].value)

    def test_mochi_local_when_content_downloaded(self):
        os.makedirs(os.path.dirname(self.MANIFEST), exist_ok=True)
        with open(self.MANIFEST, 'w') as f:
            f.write('{}')

        variants = self.load()

        self.assertTrue(variants['game_mochi'].value)
        self.assertEqual('https://cdn.zwift.com/mochi',
                         variants['game_mochi'].values.fields['server_address'].string_value)


if __name__ == "__main__":
    unittest.main()
