"""Reading, writing and deleting cartridge.json files."""

import json
import os
import unittest
from unittest import mock

from tests.support import PluginTestCase, main

CARTRIDGE = {"id": "hollow-knight", "name": "Hollow Knight", "appid": "367520"}


class ListCartridgesTests(PluginTestCase):
    async def test_valid_cartridge_is_returned_with_its_mount(self):
        drive = self.make_drive("ssd", CARTRIDGE)

        carts = await self.plugin.list_cartridges()

        self.assertEqual(carts, [{**CARTRIDGE, "_mount": drive}])

    async def test_drive_without_cartridge_file_is_ignored(self):
        self.make_drive("plain-usb")

        self.assertEqual(await self.plugin.list_cartridges(), [])
        self.logger.warning.assert_not_called()

    async def test_malformed_json_is_skipped_and_logged(self):
        self.make_drive("broken", "{not json")
        good = self.make_drive("good", CARTRIDGE)

        carts = await self.plugin.list_cartridges()

        self.assertEqual([c["_mount"] for c in carts], [good])
        self.logger.warning.assert_called_once()
        self.assertIn("broken", self.logger.warning.call_args.args[0])

    async def test_json_that_is_not_an_object_is_skipped_and_logged(self):
        self.make_drive("list", "[1, 2]")

        self.assertEqual(await self.plugin.list_cartridges(), [])
        self.logger.warning.assert_called_once()


class WriteCartridgeTests(PluginTestCase):
    def read_cartridge_file(self, drive):
        path = os.path.join(drive, main.CARTRIDGE_FILE)
        with open(path, encoding="utf-8") as f:
            return json.load(f)

    async def test_writes_slug_name_and_appid_as_string(self):
        drive = self.make_drive("ssd")

        ok = await self.plugin.write_cartridge(
            drive, 367520, "Hollow Knight: Silksong!"
        )

        self.assertTrue(ok)
        self.assertEqual(
            self.read_cartridge_file(drive),
            {
                "id": "hollow-knight-silksong",
                "name": "Hollow Knight: Silksong!",
                "appid": "367520",
            },
        )

    async def test_unwritable_path_returns_false_and_logs(self):
        missing = os.path.join(self.tmp, "no-such-drive")

        ok = await self.plugin.write_cartridge(missing, "1", "Game")

        self.assertFalse(ok)
        self.logger.error.assert_called_once()


class DeleteCartridgeTests(PluginTestCase):
    async def test_removes_the_cartridge_file(self):
        drive = self.make_drive("ssd", CARTRIDGE)

        self.assertTrue(await self.plugin.delete_cartridge(drive))
        self.assertFalse(os.path.exists(os.path.join(drive, main.CARTRIDGE_FILE)))

    async def test_absent_file_still_counts_as_success(self):
        drive = self.make_drive("ssd")

        self.assertTrue(await self.plugin.delete_cartridge(drive))
        self.logger.error.assert_not_called()

    async def test_failed_removal_returns_false_and_logs(self):
        drive = self.make_drive("ssd", CARTRIDGE)

        with mock.patch.object(main.os, "remove", side_effect=OSError("read-only")):
            ok = await self.plugin.delete_cartridge(drive)

        self.assertFalse(ok)
        self.logger.error.assert_called_once()


if __name__ == "__main__":
    unittest.main()
