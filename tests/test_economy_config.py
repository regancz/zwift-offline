import json
import os
import tempfile
import unittest


def load_refresh_economy_config(test_case):
    try:
        from economy_config import refresh_economy_config
    except ImportError as exc:
        test_case.fail(f"economy_config.refresh_economy_config is not implemented: {exc}")
    return refresh_economy_config


class RefreshEconomyConfigTests(unittest.TestCase):
    def test_refreshes_stale_cycling_config_to_official_values(self):
        refresh_economy_config = load_refresh_economy_config(self)

        default_config = {
            "cycling_levels": [
                {"level": 100, "xp": 807000, "f4": 3},
                {"level": 101, "xp": 827000},
                {"level": 102, "xp": 847000},
            ],
            "running_levels": [],
            "f3": 100,
        }
        player_config = {
            "cycling_levels": [{"level": 100, "xp": 807000, "f4": 1}],
            "running_levels": [],
            "f3": 60,
        }

        result = refresh_economy_config(default_config, player_config)

        self.assertEqual(default_config, result)

    def test_refreshes_stale_running_config_to_official_values(self):
        refresh_economy_config = load_refresh_economy_config(self)

        default_config = {
            "cycling_levels": [],
            "running_levels": [
                {"level": 30, "xp": 149000},
                {"level": 31, "xp": 158000},
            ],
        }
        player_config = {
            "cycling_levels": [],
            "running_levels": [{"level": 30, "xp": 159000}],
        }

        result = refresh_economy_config(default_config, player_config)

        self.assertEqual(default_config, result)

    def test_keeps_existing_player_config_when_no_levels_are_missing(self):
        refresh_economy_config = load_refresh_economy_config(self)

        default_config = {
            "cycling_levels": [{"level": 1, "xp": 0}],
            "running_levels": [{"level": 1, "xp": 0}],
            "f3": 100,
        }
        player_config = {
            "cycling_levels": [{"level": 1, "xp": 125}],
            "running_levels": [{"level": 1, "xp": 50}],
            "f3": 200,
            "transition_start": 1,
        }

        result = refresh_economy_config(default_config, player_config)

        self.assertEqual(player_config, result)
        self.assertIsNot(player_config, result)

    def test_rewrites_stale_player_config_file_with_official_values(self):
        try:
            from economy_config import refresh_economy_config_file
        except ImportError as exc:
            self.fail(f"economy_config.refresh_economy_config_file is not implemented: {exc}")

        default_config = {
            "cycling_levels": [
                {"level": 100, "xp": 807000},
                {"level": 101, "xp": 827000},
            ],
            "running_levels": [],
        }
        player_config = {
            "cycling_levels": [{"level": 100, "xp": 807000}],
            "running_levels": [],
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            default_path = os.path.join(temp_dir, "default.json")
            player_path = os.path.join(temp_dir, "player.json")
            with open(default_path, "w") as default_file:
                json.dump(default_config, default_file)
            with open(player_path, "w") as player_file:
                json.dump(player_config, player_file)

            result = refresh_economy_config_file(default_path, player_path)

            with open(player_path) as player_file:
                saved_config = json.load(player_file)

        self.assertEqual(default_config, result)
        self.assertEqual(result, saved_config)


if __name__ == "__main__":
    unittest.main()
