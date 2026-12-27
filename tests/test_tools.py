import unittest
from unittest.mock import AsyncMock

from mihomo.client import MihomoAPI
from mihomo.models.player import Player
from mihomo.models.v1.player import PlayerSpaceInfo
from mihomo.tools import ASSET_URL, merge_character_data, replace_icon_name_with_url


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
        for empty in (None, {}, {"level": None, "chaos_id": None, "chaos_level": None}):
            with self.subTest(empty=empty):
                fallback = hall(memory_data=empty, challenge_data=legacy)
                self.assertEqual((fallback.memory, fallback.memory_of_chaos_id, fallback.memory_of_chaos),
                                 (8, 10023, 5))
        self.assertIsNone(hall(memory_data={"level": 0}, challenge_data=legacy).memory_of_chaos_id)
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

    async def test_player_space_empty_fields_do_not_erase_known_progress(self):
        client = MihomoAPI()
        base = {"uid": 123, "nickname": "Tester", "level": 1, "world_level": 0, "friend_count": 1,
                "avatar": {"id": 1, "name": "Tester", "icon": "avatar.png"},
                "signature": "", "is_display": True}
        for modern, expected in ((None, 8), (0, 0)):
            with self.subTest(modern=modern):
                client.request = AsyncMock(return_value={"characters": [], "player": {
                    **base, "space_info": {"universe_level": modern, "pass_area_progress": 8}}})
                self.assertEqual((await client.fetch_user(123)).player.simulated_universes, expected)
        for empty in ({}, None, {"chaos_level": None}):
            with self.subTest(empty=empty):
                client.request = AsyncMock(return_value={"characters": [], "player": {
                    **base, "memory_data": {"level": 0, "chaos_id": 123},
                    "space_info": {"memory_data": empty, "challenge_data": {"maze_group_id": 456}}}})
                hall = (await client.fetch_user(123)).player.forgotten_hall
                self.assertEqual((hall.memory, hall.memory_of_chaos_id), (0, 123))
        player = Player.parse_obj({**base, "pass_area_progress": 7, "challenge_data": {"maze_group_index": 0},
                                   "space_info": {"challenge_data": {}, "pass_area_progress": None}})
        self.assertEqual(player.simulated_universes, 7)
        self.assertEqual(player.forgotten_hall.memory_of_chaos, 0)
        nested = Player.parse_obj({**base, "memory_data": {"level": 8},
                                   "space_info": {"memory_data": {"level": 0}}})
        self.assertEqual(nested.forgotten_hall.memory, 0)

    def test_shallow_copy_merge_does_not_extend_the_input_while_reading(self):
        class BoundedList(list):
            def append(self, item):
                if len(self) >= 2:
                    raise AssertionError("merge keeps appending to its own input")
                super().append(item)

        from mihomo.models.v1 import Character, StarrailInfoParsedV1
        first = Character.construct(id="123", name="current")
        other = Character.construct(id="456", name="other")
        old = StarrailInfoParsedV1.construct(characters=BoundedList([first, other]))
        new = old.copy()
        self.assertIs(old.characters, new.characters)
        self.assertIs(merge_character_data(new, old), new)
        self.assertEqual(new.characters, [first, other])
        self.assertEqual(old.characters, [first, other])
        self.assertEqual(merge_character_data(old, old).characters, [first, other])
        older = StarrailInfoParsedV1.construct(characters=[first.copy(update={"name": "older"}), other])
        new.characters = [first]
        self.assertEqual(merge_character_data(new, older).characters, [first, other])

    def test_v1_cached_avatar_from_before_icon_expansion(self):
        from mihomo.models.v1 import Character
        cached = Character.__new__(Character)
        cached.__setstate__({"__dict__": {"id": "123"}, "__fields_set__": {"id"},
                             "__private_attribute_values__": {}})
        self.assertEqual(cached.icon, "icon/character/123.png")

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
