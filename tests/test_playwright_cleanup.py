import asyncio
import unittest
from unittest.mock import AsyncMock, Mock, patch

from apis.playwright_api import PlaywrightAPI


class PlaywrightCleanupTests(unittest.IsolatedAsyncioTestCase):
    async def test_closes_remaining_resources_once_even_when_page_is_gone(self):
        api = PlaywrightAPI("mock")
        page = api.page = AsyncMock()
        context = api.context = AsyncMock()
        browser = api.browser = AsyncMock()
        runtime = api.playwright = AsyncMock()
        page.close.side_effect = RuntimeError("page already gone")

        with self.assertLogs(level="WARNING"):
            await asyncio.gather(api.quit_all(), api.quit_all())
        await api.quit_all()

        page.close.assert_awaited_once()
        context.close.assert_awaited_once()
        browser.close.assert_awaited_once()
        runtime.stop.assert_awaited_once()
        for name in ("page", "context", "browser", "playwright"):
            self.assertIsNone(getattr(api, name))

    async def test_cancelled_connection_stops_runtime(self):
        runtime = AsyncMock()
        runtime.chromium.connect_over_cdp.side_effect = asyncio.CancelledError()
        with patch("apis.playwright_api.async_playwright") as factory:
            factory.return_value.start = AsyncMock(return_value=runtime)
            with self.assertRaises(asyncio.CancelledError):
                await PlaywrightAPI("mock").connect()
        runtime.stop.assert_awaited_once()

    async def test_failed_launch_stops_runtime(self):
        runtime = AsyncMock()
        runtime.chromium.launch_persistent_context.side_effect = RuntimeError("launch failed")
        with patch("apis.playwright_api.async_playwright") as factory:
            factory.return_value.start = AsyncMock(return_value=runtime)
            with self.assertRaisesRegex(Exception, "launch failed"):
                await PlaywrightAPI("mock").launch()
        runtime.stop.assert_awaited_once()


    async def test_touch_uses_the_selected_page_and_stops_at_count(self):
        api = PlaywrightAPI("mock")
        page = Mock()
        locator = page.locator.return_value.first = AsyncMock()
        await api.touch_element("#button", page=page, tap_count=2, num_position_tap=2, delay=0)
        page.locator.assert_called_once_with("#button")
        self.assertEqual(locator.tap.await_count, 4)

    async def test_touch_requires_a_stop_condition(self):
        with self.assertRaises(ValueError):
            await PlaywrightAPI("mock").touch_element("#button", tap_count=None, time_limit=None)

    async def test_checkpoint_requires_manual_verification(self):
        api = PlaywrightAPI("mock")
        page = AsyncMock()
        page.evaluate.return_value = True
        with self.assertLogs(level="WARNING"):
            allowed = await api.bypass_vercel_security_checkpoint(
                "https://example.org", page=page, max_attempts=1
            )
        self.assertFalse(allowed)
        page.click.assert_not_called()
        page.context.add_cookies.assert_not_called()

    async def test_regular_page_reports_success(self):
        page = AsyncMock()
        page.evaluate.return_value = False
        page.goto.return_value.ok = True
        self.assertTrue(await PlaywrightAPI("mock").bypass_vercel_security_checkpoint(
            "https://example.org", page=page
        ))
