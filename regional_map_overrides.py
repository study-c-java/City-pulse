"""Explicit district identities requested for detailed maps, preserving city IDs."""
from source_catalog import normalized


DETAILED_REGIONS = {
    ('BY', 'Zhlobin District'): {
        'subdivision': 'Homyel Region',
        'aliases': ['Zhlobin District', 'Žlobin District', 'Zhlobinski rajon',
                    'Жлобінскі раён', 'Жлобинский район', '日洛宾地区', '日洛宾区'],
        # OSM relation 59167; never use the erroneous transnational feed bbox.
        'bounds': [29.3918551, 52.5474455, 30.3943834, 53.0219255],
        'osm_id': 59167,
    },
}

# A city reference can be a place node while its legal boundary is recorded
# under the full municipality/district name. These aliases are country scoped.
BOUNDARY_ALIASES = {
    ('BM','Hamilton'): ['City of Hamilton'],
    ('GH','Kumasi'): ['Kumasi Metropolitan','Kumasi Metropolitan District','Kumasi Metropolitan Assembly'],
}


def detailed_region(code, city, aliases=()):
    keys = {normalized(name) for name in (city, *aliases) if name}
    for (country, name), region in DETAILED_REGIONS.items():
        if country == code and keys.intersection(normalized(value) for value in (name, *region['aliases'])):
            return region
    return None
