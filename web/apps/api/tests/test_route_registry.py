import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import unittest

from services.route_registry import get_route, list_supported_routes


class RouteRegistryTests(unittest.TestCase):
    def test_routes_are_allowlisted(self):
        routes = list_supported_routes()
        self.assertGreaterEqual(len(routes), 3)
        self.assertIsNotNone(get_route("wgs.functional_eggnog"))
        self.assertIsNone(get_route("shell.run_anything"))


if __name__ == "__main__":
    unittest.main()
