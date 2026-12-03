# (c) Copyright 2026 Hewlett Packard Enterprise Development LP
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from flask import Flask
from flask_restful import Api
import g
from api_emulator.path_normalizer import PathNormalizer

# The firmware module starts a perpetual worker at import time.
with patch('threading.Thread.start'):
    from api_emulator.loader import Loader

from api_emulator.resource_dictionary import ResourceDictionary, resdict
from api_emulator.static_loader import Member


class LoaderTests(unittest.TestCase):
    def tearDown(self):
        resdict.clear()

    def test_gen12_startup_and_advertised_bios_settings_patch(self):
        from api_emulator.resource_manager import ResourceManager

        def load_mockup(name, spec, mode, rest_base, dictionary):
            root = Path(__file__).resolve().parents[1] / 'mockups' / 'DL360_Gen12'
            for path in root.rglob('index.json'):
                relative = str(path.parent.relative_to(root))
                dictionary.add_resource('' if relative == '.' else relative,
                                        Member(json.loads(path.read_text())))
            return ''

        app = Flask(__name__)
        app.wsgi_app = PathNormalizer(app.wsgi_app, app)
        with patch.object(g, 'api', Api(app)), \
                patch('api_emulator.resource_manager.load_static', side_effect=load_mockup):
            manager = ResourceManager('/redfish/v1/', 'Redfish', 'Local', {})
            client = app.test_client()
            bios = manager.get_resource('Systems/1/bios')
            settings_uri = bios['@Redfish.Settings']['SettingsObject']['@odata.id']
            response = client.patch(settings_uri, json={'Attributes': {'WorkloadProfile': 'GeneralPeakFrequencyCompute'}},
                                    auth=('root', 'root_password'))
            self.assertEqual(200, response.status_code)
            self.assertEqual('GeneralPeakFrequencyCompute', response.json['Attributes']['WorkloadProfile'])
            self.assertEqual(200, client.get('/redfish/v1/systems/1/', auth=('root', 'root_password')).status_code)

    def test_fc_randomization_supports_both_port_schemas(self):
        for mockup in ('DL360_Gen12', 'DL325_Gen10Plus_FC', 'DL365_Gen10Plus'):
            with self.subTest(mockup=mockup):
                resdict.clear()
                dictionary = ResourceDictionary()
                root = Path(__file__).resolve().parents[1] / 'mockups' / mockup
                for path in root.rglob('index.json'):
                    relative = str(path.parent.relative_to(root))
                    dictionary.add_resource('' if relative == '.' else relative,
                                            Member(json.loads(path.read_text())))
                loader = Loader.__new__(Loader)
                loader.resource_dictionary = dictionary
                loader.fru_random_seed = 'regression'
                loader.mac_schema = 'Random'
                loader.randomize()

                found = 0
                adapters = dictionary.get_resource('Chassis/1/NetworkAdapters')
                for member in adapters['Members']:
                    adapter = dictionary.get_resource(member['@odata.id'].replace('/redfish/v1/', ''))
                    if 'FC' not in adapter.get('Model', ''):
                        continue
                    for function in dictionary.get_resource(
                            adapter['NetworkDeviceFunctions']['@odata.id'].replace('/redfish/v1/', ''))['Members']:
                        path = function['@odata.id'].replace('/redfish/v1/', '')
                        current = dictionary.get_resource(path)['FibreChannel']
                        settings = dictionary.get_resource(path + '/Settings')['FibreChannel']
                        self.assertEqual(current['WWPN'], current['PermanentWWPN'])
                        self.assertEqual(current, settings)
                        self.assertEqual(loader.increment_wwn(current['WWNN']), current['WWPN'])
                        found += 1
                self.assertGreater(found, 0)


if __name__ == '__main__':
    unittest.main()
