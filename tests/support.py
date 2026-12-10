"""Shared fixtures: a fake `decky` module and throwaway directories.

The real `decky` module only exists on a Steam Deck (see decky.pyi), so a
stand-in is placed in sys.modules before `main` is imported. Test modules
import `main` from here to guarantee that ordering.
"""

import json
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

fake_decky = types.ModuleType("decky")
sys.modules["decky"] = fake_decky

import main  # noqa: E402  (must come after the fake is installed)


class PluginTestCase(unittest.IsolatedAsyncioTestCase):
    """Gives each test a fresh Plugin, logger, emit and temp filesystem.

    MOUNT_ROOTS is always redirected, so no test reads the real /run/media.
    """

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.media = self.make_dir("media")
        self.settings_dir = self.make_dir("settings")

        fake_decky.logger = mock.MagicMock()
        fake_decky.emit = mock.AsyncMock()
        fake_decky.DECKY_PLUGIN_SETTINGS_DIR = self.settings_dir
        self.logger = fake_decky.logger
        self.emit = fake_decky.emit

        roots = mock.patch.object(main, "MOUNT_ROOTS", [self.media])
        roots.start()
        self.addCleanup(roots.stop)

        self.plugin = main.Plugin()

    def make_dir(self, *parts):
        path = os.path.join(self.tmp, *parts)
        os.makedirs(path, exist_ok=True)
        return path

    def make_drive(self, label, cartridge=None):
        """Create a mounted drive, optionally holding a cartridge.json.

        A dict is written as JSON; a string is written verbatim.
        """
        drive = self.make_dir("media", label)
        if cartridge is not None:
            if not isinstance(cartridge, str):
                cartridge = json.dumps(cartridge)
            self.write_file(os.path.join(drive, main.CARTRIDGE_FILE), cartridge)
        return drive

    def write_file(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
