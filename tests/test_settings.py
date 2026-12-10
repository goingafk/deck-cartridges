"""The persisted auto-launch preference."""

import os
import unittest

from tests.support import PluginTestCase, fake_decky, main


class AutoLaunchTests(PluginTestCase):
    async def test_auto_launch_defaults_to_on(self):
        self.assertTrue(await self.plugin.get_auto_launch())

    async def test_disabled_auto_launch_persists_across_instances(self):
        self.assertTrue(await self.plugin.set_auto_launch(False))

        self.assertIs(await main.Plugin().get_auto_launch(), False)

    async def test_corrupt_settings_file_falls_back_to_default(self):
        self.write_file(os.path.join(self.settings_dir, "settings.json"), "{oops")

        self.assertTrue(await self.plugin.get_auto_launch())

    async def test_failed_save_is_logged(self):
        fake_decky.DECKY_PLUGIN_SETTINGS_DIR = os.path.join(self.tmp, "missing")

        await self.plugin.set_auto_launch(False)

        self.logger.error.assert_called_once()


if __name__ == "__main__":
    unittest.main()
