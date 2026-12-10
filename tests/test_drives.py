"""Finding mounted drives under MOUNT_ROOTS."""

import os
import unittest
from unittest import mock

from tests.support import PluginTestCase, main


class MountDirsTests(PluginTestCase):
    def test_overlapping_roots_list_each_drive_once(self):
        drive = self.make_drive("ssd")

        with mock.patch.object(main, "MOUNT_ROOTS", [self.media, self.media]):
            self.assertEqual(self.plugin._mount_dirs(), [drive])

    def test_drives_from_every_root_are_listed(self):
        first = self.make_drive("ssd")
        second = self.make_dir("other-root", "card")
        roots = [self.media, os.path.dirname(second)]

        with mock.patch.object(main, "MOUNT_ROOTS", roots):
            self.assertEqual(self.plugin._mount_dirs(), [first, second])

    def test_missing_roots_are_skipped(self):
        drive = self.make_drive("ssd")
        roots = [os.path.join(self.tmp, "missing"), self.media]

        with mock.patch.object(main, "MOUNT_ROOTS", roots):
            self.assertEqual(self.plugin._mount_dirs(), [drive])

    def test_plain_files_are_not_drives(self):
        self.write_file(os.path.join(self.media, "notes.txt"), "hello")

        self.assertEqual(self.plugin._mount_dirs(), [])

    async def test_list_drives_returns_label_and_path(self):
        drive = self.make_drive("GameSSD")

        self.assertEqual(
            await self.plugin.list_drives(), [{"label": "GameSSD", "path": drive}]
        )


if __name__ == "__main__":
    unittest.main()
