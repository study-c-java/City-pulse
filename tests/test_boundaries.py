import unittest
from pathlib import Path
from city_boundaries import CityBackgrounds
from st_johns_boundaries import st_johns_outline
from gtfs_shapes import matches_endpoints


class TestBoundaries(unittest.TestCase):
    def setUp(self):
        self.web = Path('web')
        self.data_dir = Path('data')
        self.bg = CityBackgrounds(
            data_dir=self.data_dir,
            web_dir=self.web,
            fetch=lambda *a, **kw: None,
            resolve=lambda *a, **kw: None,
            aliases=lambda city: [city]
        )

    def test_st_johns_boundary(self):
        res = st_johns_outline(self.web, 'CA', "St. John's · Newfoundland and Labrador", include_children=True)
        self.assertIsNotNone(res)
        self.assertEqual(res['status'], 'ready')
        self.assertEqual(res['district_count'], 5)
        self.assertEqual(res['scope'], 'districts')
        self.assertEqual(res['country_code'], 'CA')
        features = res['geojson']['features']
        self.assertEqual(len(features), 6)  # 1 outline + 5 wards
        self.assertTrue(features[0]['properties'].get('outline'))
        ward_names = [f['properties'].get('name') for f in features[1:]]
        self.assertEqual(ward_names, ['Ward 1', 'Ward 2', 'Ward 3', 'Ward 4', 'Ward 5'])

    def test_city_backgrounds_outline_st_johns(self):
        res = self.bg.outline('CA', "St. John's · Newfoundland and Labrador")
        self.assertEqual(res['status'], 'ready')
        self.assertEqual(res['district_count'], 5)
        self.assertEqual(res['scope'], 'districts')
        self.assertIn('5 个市政选区', res['message'])

    def test_city_backgrounds_outline_st_johns_city_only(self):
        res = self.bg.outline('CA', "St. John's · Newfoundland and Labrador", detail='city')
        self.assertEqual(res['status'], 'ready')
        self.assertEqual(res['district_count'], 0)
        self.assertEqual(res['scope'], 'city')
        features = res['geojson']['features']
        self.assertEqual(len(features), 1)
        self.assertTrue(features[0]['properties'].get('outline'))

    def test_matches_endpoints_extended_terminal(self):
        # One end matches closely (<= 500m), terminal end matches within 1200m
        path = [[-52.749991, 47.533667], [-52.836299, 47.517746]]
        stations = [{'lon': -52.750122, 'lat': 47.533785}, {'lon': -52.837374, 'lat': 47.523511}]
        self.assertTrue(matches_endpoints(path, stations))


if __name__ == '__main__':
    unittest.main()
