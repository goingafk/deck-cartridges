"""Discovering installed Steam games from appmanifest files."""

import os
import unittest

from tests.support import PluginTestCase


class ScanSteamGamesTests(PluginTestCase):
    def add_manifest(self, drive, filename, body):
        self.write_file(os.path.join(drive, "steamapps", filename), body)

    async def test_appid_comes_from_filename_and_name_from_body(self):
        drive = self.make_drive("ssd")
        self.add_manifest(
            drive,
            "appmanifest_367520.acf",
            '"AppState"\n{\n\t"appid"\t\t"999"\n\t"name"\t\t"Hollow Knight"\n}\n',
        )

        games = await self.plugin.scan_steam_games(drive)

        self.assertEqual(games, [{"appid": "367520", "name": "Hollow Knight"}])

    async def test_manifest_without_a_name_is_skipped(self):
        drive = self.make_drive("ssd")
        self.add_manifest(drive, "appmanifest_1.acf", '"AppState" { "appid" "1" }')

        self.assertEqual(await self.plugin.scan_steam_games(drive), [])

    async def test_non_matching_filenames_are_ignored(self):
        drive = self.make_drive("ssd")
        for filename in ("appmanifest_abc.acf", "libraryfolders.vdf"):
            self.add_manifest(drive, filename, '"name" "Not A Game"')

        self.assertEqual(await self.plugin.scan_steam_games(drive), [])

    async def test_unreadable_manifest_is_skipped_and_logged(self):
        drive = self.make_drive("ssd")
        # A directory with a manifest's name cannot be opened as a file.
        self.make_dir("media", "ssd", "steamapps", "appmanifest_2.acf")
        self.add_manifest(drive, "appmanifest_3.acf", '"name" "Celeste"')

        games = await self.plugin.scan_steam_games(drive)

        self.assertEqual(games, [{"appid": "3", "name": "Celeste"}])
        self.logger.warning.assert_called_once()

    async def test_drive_without_steamapps_returns_empty_list(self):
        drive = self.make_drive("ssd")

        self.assertEqual(await self.plugin.scan_steam_games(drive), [])

    async def test_drive_label_with_glob_characters_is_scanned(self):
        drive = self.make_drive("Games [SSD]")
        self.add_manifest(drive, "appmanifest_4.acf", '"name" "Hades"')

        games = await self.plugin.scan_steam_games(drive)

        self.assertEqual(games, [{"appid": "4", "name": "Hades"}])


if __name__ == "__main__":
    unittest.main()
