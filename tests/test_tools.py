import unittest
from unittest.mock import AsyncMock

from mihomo.client import MihomoAPI
from mihomo.models.player import Player
from mihomo.models.v1.player import PlayerSpaceInfo
from mihomo.tools import ASSET_URL, replace_icon_name_with_url


class TestFetch(unittest.IsolatedAsyncioTestCase):
    def test_v1_and_v2_challenge_id_and_progress_agree(self):
        v1 = PlayerSpaceInfo.parse_obj({"ChallengeData": {
            "PreMazeGroupIndex": 8, "MazeGroupID": 10023, "MazeGroupIndex": 5,
        }}).forgotten_hall
        self.assertEqual((v1.memory, v1.memory_of_chaos_id, v1.memory_of_chaos), (8, 10023, 5))

    def test_v2_partial_progress_preserves_known_levels_and_modern_values(self):
        base = {"uid": 123, "nickname": "Tester", "level": 1, "world_level": 0, "friend_count": 1,
                "avatar": {"id": 1, "name": "Player", "icon": "avatar.png"},
                "signature": "", "is_display": True}
        def hall(**fields):
            return Player.parse_obj({**base, "space_info": fields}).forgotten_hall

        self.assertIsNone(hall(memory_data={}))
        partial = hall(challenge_data={"pre_maze_group_index": 0})
        self.assertEqual(partial.memory, 0)
        self.assertIsNone(partial.memory_of_chaos_id)
        self.assertIsNone(partial.memory_of_chaos)
        legacy = {"pre_maze_group_index": 8, "maze_group_id": 10023, "maze_group_index": 5}
        old = hall(challenge_data=legacy)
        self.assertEqual((old.memory, old.memory_of_chaos_id, old.memory_of_chaos), (8, 10023, 5))
        modern = hall(memory_data={"level": 3, "chaos_id": 7, "chaos_level": 0}, challenge_data=legacy)
        self.assertEqual((modern.memory, modern.memory_of_chaos_id, modern.memory_of_chaos), (3, 7, 0))

    async def test_v1_generated_avatar_and_empty_player_space(self):
        client = MihomoAPI()
        for expand in (False, True):
            data = {
                "player": {"uid": "123", "name": "Tester", "level": 1,
                           "icon": "icon/player.png", "signature": "text.png"},
                "PlayerSpaceInfo": {},
                "characters": [{
                    "id": "123", "name": "{NICKNAME}", "rarity": 5, "level": 1, "rank": 0,
                    "rank_icons": [{"icon": "rank.png", "unlock": False}],
                    "preview": "preview.png", "portrait": "portrait.png",
                    "path": "a", "path_icon": "path.png", "element": "b",
                    "element_icon": "element.png", "color": "black",
                    "skill": [], "light_cone": {}, "property": [],
                }],
            }
            client.request = AsyncMock(return_value=data)
            result = await client.fetch_user_v1(123, replace_icon_name_with_url=expand)
            prefix = ASSET_URL + "/" if expand else ""
            hero = result.characters[0]
            self.assertEqual(hero.icon, prefix + "icon/character/123.png")
            self.assertEqual(hero.eidolon_icons[0].icon, prefix + "rank.png")
            self.assertEqual(hero.name, "Tester")
            self.assertIsNone(hero.light_cone)
            self.assertEqual(result.player.signature, "text.png")
            self.assertEqual(result.player_details.achievements, 0)
            self.assertNotIn("_icon_base", hero.dict())

    async def test_v2_absent_challenge_progress_is_optional(self):
        client = MihomoAPI()
        for legacy in (None, {}):
            client.request = AsyncMock(return_value={"characters": [], "player": {
                "uid": 123, "nickname": "Tester", "level": 1, "world_level": 0, "friend_count": 1,
                "avatar": {"id": 1, "name": "name.png", "icon": "avatar.png"},
                "signature": "text.png", "is_display": True, "space_info": {"challenge_data": legacy},
            }})
            result = await client.fetch_user(123, replace_icon_name_with_url=True)
            self.assertIsNone(result.player.forgotten_hall)
            self.assertEqual(result.player.avatar.icon, ASSET_URL + "/avatar.png")
            self.assertEqual(result.player.avatar.name, "name.png")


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
