import os
import unittest
from unittest.mock import AsyncMock, Mock, patch

import example_chrome
import roam
from apis import GPMLoginAPI


class EntryPointTests(unittest.IsolatedAsyncioTestCase):
    async def test_roam_defaults_to_no_network_changes(self):
        browser = AsyncMock()
        browser.open_url.side_effect = AssertionError("unexpected router connection")
        task = roam.AutomationTask(Mock())
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "ROAM"):
                await task.run_browser_tasks(browser, "test")
        browser.open_url.assert_not_called()

    async def test_no_close_of_existing_gpm_session(self):
        api = GPMLoginAPI()
        with patch("apis.gpm_login_api.requests.get") as get, patch.object(api, "stop") as stop:
            get.return_value.json.return_value = {"success": False, "message": "ALREADY_OPEN"}
            self.assertIsNone(api.start("open"))
            stop.assert_not_called()

    async def test_chrome_releases_browser_between_attempts(self):
        with patch.object(example_chrome.ConfigManager, "load_config", return_value={"time_retry": 1}):
            app = example_chrome.Main()
        first, second = Mock(), Mock()
        app.browser_manager.setup_browser = AsyncMock(side_effect=[first, second])
        app.browser_manager.cleanup = AsyncMock()
        app.automation_task.run_browser_tasks = AsyncMock(side_effect=[RuntimeError("retry"), None])
        with patch("asyncio.sleep", new=AsyncMock()):
            await app.process_run(example_chrome.BrowserProfile("test", "mock"))
        self.assertEqual([c.args[0] for c in app.browser_manager.cleanup.await_args_list], [first, second])
