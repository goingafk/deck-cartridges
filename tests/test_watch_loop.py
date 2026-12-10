"""The polling loop that announces inserted cartridges, and its lifecycle."""

import asyncio
import os
import shutil
import unittest
from unittest import mock

from tests.support import PluginTestCase, main

CARTRIDGE = {"id": "hollow-knight", "name": "Hollow Knight", "appid": "367520"}


class WatchLoopTests(PluginTestCase):
    async def run_polls(self, *between_polls):
        """Run the loop for len(between_polls) + 1 polls, without waiting.

        Each callable runs during the sleep that follows a poll, to change
        what the next poll sees. The final sleep cancels the loop.
        """
        steps = iter(between_polls)

        async def fake_sleep(_seconds):
            step = next(steps, None)
            if step is None:
                raise asyncio.CancelledError
            step()

        self.plugin._seen = set()
        with mock.patch.object(main.asyncio, "sleep", fake_sleep):
            with self.assertRaises(asyncio.CancelledError):
                await self.plugin._watch_loop()

    async def test_new_cartridge_is_announced_once_across_polls(self):
        drive = self.make_drive("ssd", CARTRIDGE)

        await self.run_polls(lambda: None)

        self.emit.assert_awaited_once_with(
            "cartridge_inserted", {**CARTRIDGE, "_mount": drive}
        )

    async def test_reinserted_cartridge_is_announced_again(self):
        drive = self.make_drive("ssd", CARTRIDGE)

        await self.run_polls(
            lambda: shutil.rmtree(drive),
            lambda: self.make_drive("ssd", CARTRIDGE),
            lambda: None,
        )

        self.assertEqual(self.emit.await_count, 2)

    async def test_cartridge_without_id_is_tracked_by_mount(self):
        drive = self.make_drive("ssd", {"name": "Celeste", "appid": "504230"})

        await self.run_polls(lambda: None)

        self.emit.assert_awaited_once()
        self.assertEqual(self.plugin._seen, {drive})

    async def test_error_during_a_poll_is_logged_and_polling_continues(self):
        self.make_drive("ssd", CARTRIDGE)
        self.emit.side_effect = [RuntimeError("frontend gone"), None]

        await self.run_polls(lambda: None)

        self.assertEqual(self.emit.await_count, 2)
        self.logger.error.assert_called_once()


class LifecycleTests(PluginTestCase):
    async def test_main_starts_the_watcher_and_unload_cancels_it(self):
        await self.plugin._main()
        task = self.plugin._watch_task
        self.assertFalse(task.done())

        await self.plugin._unload()

        with self.assertRaises(asyncio.CancelledError):
            await task

    async def test_unload_before_main_does_nothing(self):
        await self.plugin._unload()

        self.assertFalse(hasattr(self.plugin, "_watch_task"))


if __name__ == "__main__":
    unittest.main()
