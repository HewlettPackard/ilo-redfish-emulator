# (c) Copyright 2026 Hewlett Packard Enterprise Development LP
import unittest

from flask import Flask, request

from api_emulator.path_normalizer import PathNormalizer


class PathNormalizerTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        self.settings = {'WorkloadProfile': 'Original'}

        @app.route('/redfish/v1/Systems/<string:sys_id>/bios/settings', methods=['GET', 'PATCH'])
        def bios(sys_id):
            if request.method == 'PATCH':
                self.settings.update(request.get_json()['Attributes'])
            return {'Attributes': self.settings, 'Id': sys_id}

        @app.route('/redfish/v1/<path:path>')
        def static_resource(path):
            return {'static': path}

        app.wsgi_app = PathNormalizer(app.wsgi_app, app)
        self.client = app.test_client()

    def test_patch_follows_lowercase_and_trailing_slash_links(self):
        for path in ('/redfish/v1/systems/AbC/bios/settings/',
                     '/REDFISH/V1/SYSTEMS/AbC/BIOS/SETTINGS',
                     '/redfish/v1/Systems/AbC/bios/settings'):
            with self.subTest(path=path):
                response = self.client.patch(path, json={'Attributes': {'WorkloadProfile': path}})
                self.assertEqual(200, response.status_code)
                self.assertEqual('AbC', response.json['Id'])
                self.assertEqual(path, self.client.get(path).json['Attributes']['WorkloadProfile'])

    def test_unmatched_static_path_is_unchanged(self):
        response = self.client.get('/redfish/v1/Unknown/Resource/')
        self.assertEqual({'static': 'Unknown/Resource/'}, response.json)


if __name__ == '__main__':
    unittest.main()
