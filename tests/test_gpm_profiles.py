import asyncio
import unittest
from unittest.mock import AsyncMock, Mock, patch

import example_auto_gpm as gpm


class GpmProfileTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        with patch.object(gpm.ConfigManager, "load_config", return_value={}):
            self.app = gpm.Main(2, False)
        self.profile = {"id": "A", "name": "A"}
        self.app.profiles_to_run = [self.profile]
        self.manager = self.app.browser_manager
        self.manager.start_browser = AsyncMock(return_value="mock")
        self.manager.setup_browser = AsyncMock()
        self.manager.cleanup = AsyncMock()

    async def test_failure_after_start_still_closes_profile(self):
        self.manager.setup_browser.side_effect = RuntimeError("connection failed")
        with self.assertRaisesRegex(RuntimeError, "connection failed"):
            await self.app.process_run(self.profile)
        self.manager.cleanup.assert_awaited_once_with(None, "A")

    async def test_cancel_during_connection_still_closes_profile(self):
        self.manager.setup_browser.side_effect = asyncio.CancelledError()
        with self.assertRaises(asyncio.CancelledError):
            await self.app.process_run(self.profile)
        self.manager.cleanup.assert_awaited_once_with(None, "A")

    async def test_no_ownership_when_start_fails(self):
        self.manager.start_browser.return_value = None
        with self.assertRaisesRegex(Exception, "Failed to start"):
            await self.app.process_run(self.profile)
        self.manager.cleanup.assert_not_awaited()

    async def test_more_profiles_than_slots(self):
        profiles = [{"name": str(i), "id": str(i)} for i in range(5)]
        self.app.get_profiles = Mock(return_value=profiles)
        self.app.gpm_api.get_screen_size = Mock(return_value=(1600, 900))
        self.app.automation_task.run_browser_tasks = AsyncMock()
        with patch.object(gpm, "Live"):
            await self.app.start()
        self.assertEqual(self.manager.cleanup.await_count, len(profiles))
        for call in self.manager.start_browser.await_args_list:
            self.assertIsInstance(call.args[1], gpm.WindowConfig)

    async def test_failed_batch_reports_failure_after_releasing_sessions(self):
        self.app.get_profiles = Mock(return_value=[self.profile])
        self.app.gpm_api.get_screen_size = Mock(return_value=(1600, 900))
        self.manager.setup_browser.side_effect = RuntimeError("connection failed")
        with patch.object(gpm, "Live"), self.assertRaises(RuntimeError):
            await self.app.start()
        self.manager.cleanup.assert_awaited_once_with(None, "A")
