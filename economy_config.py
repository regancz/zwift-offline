import json
from copy import deepcopy


LEVEL_KEYS = ("cycling_levels", "running_levels")


def _level_numbers(levels):
    return {int(level["level"]) for level in levels}


def _has_all_official_levels(default_config, player_config):
    for key in LEVEL_KEYS:
        missing_levels = _level_numbers(default_config.get(key, [])) - _level_numbers(player_config.get(key, []))
        if missing_levels:
            return False
    return True


def refresh_economy_config(default_config, player_config):
    if _has_all_official_levels(default_config, player_config):
        return deepcopy(player_config)
    return deepcopy(default_config)


def refresh_economy_config_file(default_config_path, player_config_path):
    with open(default_config_path) as default_file:
        default_config = json.load(default_file)
    with open(player_config_path) as player_file:
        player_config = json.load(player_file)

    refreshed_config = refresh_economy_config(default_config, player_config)
    if refreshed_config != player_config:
        with open(player_config_path, "w") as player_file:
            json.dump(refreshed_config, player_file, indent=2)

    return refreshed_config
