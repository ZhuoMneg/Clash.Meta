import unittest

from mihomo.tools import ASSET_URL, replace_icon_name_with_url


class TestIcons(unittest.TestCase):
    def test_only_model_image_fields_are_expanded(self):
        data = {
            "player": {"signature": "notes.png", "avatar": {"icon": "/a.PNG?size=2#x"}},
            "characters": [{
                "name": "text.png", "portrait": "https://static.test/a.png",
                "path_icon": "images/p.png", "element_icon": "//static.test/e.png",
                "rank_icons": ["r.png", {"icon": "v1.png", "name": "label.png"}],
            }],
            "extra": ["unrelated.png"],
        }
        result = replace_icon_name_with_url(data)
        self.assertIs(result, data)
        self.assertEqual(result["player"]["signature"], "notes.png")
        self.assertEqual(result["player"]["avatar"]["icon"], ASSET_URL + "/a.PNG?size=2#x")
        self.assertEqual(result["extra"], ["unrelated.png"])
        self.assertEqual(result["characters"][0], {
            "name": "text.png", "portrait": "https://static.test/a.png",
            "path_icon": ASSET_URL + "/images/p.png", "element_icon": "//static.test/e.png",
            "rank_icons": [ASSET_URL + "/r.png", {"icon": ASSET_URL + "/v1.png", "name": "label.png"}],
        })
