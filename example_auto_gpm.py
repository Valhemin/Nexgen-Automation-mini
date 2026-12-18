import os
import asyncio
import json
import sys
import platform
from apis.cli import run_cli
import logging
import time
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from rich.console import Console
from rich.live import Live
from rich.traceback import install
from apis import GPMLoginAPI, PlaywrightAPI

# Turn off logging for Playwright and asyncio
logging.getLogger("playwright").setLevel(logging.CRITICAL)
logging.getLogger("asyncio").setLevel(logging.CRITICAL)
logging.getLogger("websockets").setLevel(logging.CRITICAL)
logging.basicConfig(level=logging.CRITICAL)

install()
console = Console()

# Constants
CONFIG_PATH = os.path.join(os.getcwd(), "config.json")
DEFAULT_API_URL = "http://127.0.0.1:19995"
DEFAULT_MAX_THREADS = 10
DEFAULT_TIME_RETRY = 0
DEFAULT_SELECTED_PROFILES = []
MAX_RETRY_ATTEMPTS = 2
RETRY_DELAY = 3


@dataclass
class WindowConfig:
    """Configuration for browser window layout"""

    winPos: str
    winScale: float
    winSize: str


class ConfigManager:
    """Manages application configuration"""

    @staticmethod
    def load_config() -> dict:
        """Load configuration from config.json"""
        if not os.path.exists(CONFIG_PATH):
            default_config = {
                "apiUrl": DEFAULT_API_URL,
                "selected_profiles": DEFAULT_SELECTED_PROFILES,
                "max_threads": DEFAULT_MAX_THREADS,
                "time_retry": DEFAULT_TIME_RETRY,
            }
            os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
            with open(CONFIG_PATH, "w", encoding="utf-8") as file:
                json.dump(default_config, file, ensure_ascii=False, indent=4)
            return default_config

        with open(CONFIG_PATH, "r", encoding="utf-8") as file:
            return json.load(file)

    @staticmethod
    def save_config(config: dict) -> None:
        """Save configuration to config.json"""
        with open(CONFIG_PATH, "w", encoding="utf-8") as file:
            json.dump(config, file, ensure_ascii=False, indent=4)

    @staticmethod
    def get_selected_profiles() -> List[str]:
        """Get selected profiles from config"""
        config = ConfigManager.load_config()
        return config.get("selected_profiles", DEFAULT_SELECTED_PROFILES)


class BrowserManager:
    """Manages browser operations"""

    def __init__(self, gpm_api: GPMLoginAPI):
        self.gpm_api = gpm_api
        self.status: Dict[str, Tuple[str, str]] = {}

    async def start_browser(
        self, profile_id: str, window_config: WindowConfig, is_one_profile: bool
    ) -> Optional[str]:
        """Start browser with retry mechanism"""
        for attempt in range(MAX_RETRY_ATTEMPTS):
            try:
                start = asyncio.create_task(asyncio.to_thread(
                    self.gpm_api.start,
                    profileId=profile_id,
                    isOneProfile=is_one_profile,
                    winPos=window_config.winPos,
                    winScale=window_config.winScale,
                    winSize=window_config.winSize,
                ))
                try:
                    remote_debug = await asyncio.shield(start)
                except asyncio.CancelledError:
                    # The HTTP request may still succeed after the task is cancelled.
                    if await start:
                        await self.cleanup(None, profile_id)
                    raise
                if remote_debug:
                    return remote_debug
            except Exception as e:
                if attempt == MAX_RETRY_ATTEMPTS - 1:
                    console.print(
                        f"[red]Failed to start browser after {MAX_RETRY_ATTEMPTS} attempts: {e}[/red]"
                    )
                    return None
            await asyncio.sleep(RETRY_DELAY)
        return None

    async def setup_browser(self, remote_debug: str) -> PlaywrightAPI:
        """Setup browser connection"""
        browser = PlaywrightAPI(remote_debug)
        await browser.sleep(1)
        await browser.connect()
        return browser

    async def cleanup(self, browser: Optional[PlaywrightAPI], profile_id: str) -> None:
        """Cleanup browser resources"""
        try:
            if browser:
                await browser.quit_all()
        except Exception as e:
            console.print(
                f"[yellow]Warning: Error during browser cleanup: {e}[/yellow]"
            )
        finally:
            try:
                await asyncio.to_thread(self.gpm_api.stop, profileId=profile_id)
            except Exception as e:
                console.print(
                    f"[yellow]Warning: Error during profile stop: {e}[/yellow]"
                )


class AutomationTask:
    """Handles automation tasks"""

    def __init__(self, browser_manager: BrowserManager):
        self.browser_manager = browser_manager

    async def run_browser_tasks(
        self, browser: PlaywrightAPI, profile_name: str
    ) -> None:
        """Execute browser automation tasks"""
        try:
            # Navigate to Monad
            self.browser_manager.status[profile_name] = ("Go to monad...", "yellow")
            await browser.open_url("https://testnet.monad.xyz/")

            ...
        except Exception as e:
            self.browser_manager.status[profile_name] = (
                f"Error during automation: {str(e)}",
                "bold red",
            )
            raise


class Main:
    """Main application class"""

    def __init__(self, max_threads: int, is_run_hide_ui: bool):
        self.config = ConfigManager.load_config()
        self.profiles_to_run = ConfigManager.get_selected_profiles()
        if max_threads < 1:
            raise ValueError("max_threads must be positive")
        self.max_workers = max_threads
        self.gpm_api = GPMLoginAPI(
            apiUrl=self.config.get("apiUrl") or DEFAULT_API_URL, runHideUi=is_run_hide_ui
        )
        self.browser_manager = BrowserManager(self.gpm_api)
        self.automation_task = AutomationTask(self.browser_manager)
        self.window_configurations: Dict[str, WindowConfig] = {}

    async def start(self):
        """Start the automation process"""
        with console.status("[bold green]Starting...", spinner="dots") as status:
            self.profiles_to_run = await asyncio.to_thread(self.get_profiles)

            if not self.profiles_to_run:
                console.print("[red]There are no profiles to run![/red]")
                return

        failures = 0
        with Live(console=console, refresh_per_second=10) as live:
            self.live = live
            ui_task = asyncio.create_task(self.update_ui())
            try:
                for offset in range(0, len(self.profiles_to_run), self.max_workers):
                    batch = self.profiles_to_run[offset:offset + self.max_workers]
                    layout = self.gpm_api.calculate_window_layout(batch, self.max_workers)
                    self.window_configurations = {
                        item["id"]: WindowConfig(item["winPos"], item["winScale"], item["winSize"])
                        for item in layout
                    }
                    results = await asyncio.gather(
                        *(self.process_run(profile) for profile in batch), return_exceptions=True
                    )
                    for profile, result in zip(batch, results):
                        if isinstance(result, BaseException):
                            failures += 1
                            self.browser_manager.status[profile["name"]] = (str(result), "red")
            finally:
                ui_task.cancel()
                await asyncio.gather(ui_task, return_exceptions=True)
                live.update(self.render_status())
        if failures:
            raise RuntimeError(f"{failures} profile(s) failed")

    async def process_run(self, profile: dict):
        profile_id = profile["id"]
        profile_name = profile["name"]
        remote_debug = await self.browser_manager.start_browser(
            profile_id, self.window_configurations.get(profile_id), len(self.profiles_to_run) == 1
        )
        if not remote_debug:
            raise RuntimeError("Failed to start browser after retry")

        browser = None
        try:
            self.browser_manager.status[profile_name] = ("Connecting...", "yellow")
            browser = await self.browser_manager.setup_browser(remote_debug)
            retries = max(0, int(self.config.get("time_retry", DEFAULT_TIME_RETRY)))
            for attempt in range(retries + 1):
                try:
                    await self.automation_task.run_browser_tasks(browser, profile_name)
                    self.browser_manager.status[profile_name] = ("Done", "green")
                    return
                except Exception:
                    if attempt == retries:
                        raise
                    self.browser_manager.status[profile_name] = (f"Retry {attempt + 1}/{retries}", "yellow")
                    await asyncio.sleep(1)
        finally:
            await self.browser_manager.cleanup(browser, profile_id)

    def get_profiles(self) -> List[dict]:
        """Get profiles from GPM Login"""
        try:
            list_profiles = self.gpm_api.get_profiles()
            if not list_profiles:
                console.print("[bold red]No profiles found in GPM Login![/bold red]")
                return []

            selected = {name.strip().lower() for name in self.profiles_to_run}
            return [
                profile
                for profile in list_profiles
                if profile.get("name", "").strip().lower() in selected
            ]
        except Exception as e:
            console.print(f"[red]Error get profile: {e}[/red]")
            return []

    async def update_ui(self):
        """Update UI status"""
        while True:
            self.live.update(self.render_status())
            await asyncio.sleep(1)

    def render_status(self) -> str:
        """Render current status"""
        return "\n".join(
            f"[{color}]{profile}: {status}[/{color}]"
            for profile, (status, color) in self.browser_manager.status.items()
        )


if __name__ == "__main__":
    try:
        os.system("cls" if platform.system() == "Windows" else "clear")

        # Load and validate configuration
        config = ConfigManager.load_config()

        # Get max_threads configuration
        if "max_threads" not in config:
            max_threads = int(
                input("\nEnter max threads [10]: ") or str(DEFAULT_MAX_THREADS)
            )
            config["max_threads"] = max_threads
            ConfigManager.save_config(config)
        else:
            max_threads = config["max_threads"]

        # Get time_retry configuration
        if "time_retry" not in config:
            time_retry = int(
                input("\nEnter time retry if run error [0]: ")
                or str(DEFAULT_TIME_RETRY)
            )
            config["time_retry"] = time_retry
            ConfigManager.save_config(config)

        # Get selected profiles configuration
        if "selected_profiles" not in config:
            selected_profiles = (
                input("\nEnter selected profiles (comma-separated): ")
                .strip()
                .split(",")
            )
            config["selected_profiles"] = [
                p.strip() for p in selected_profiles if p.strip()
            ]
            ConfigManager.save_config(config)

        is_hide_ui = (
            input("\nRuns the UI in the background? (y/N): ").strip().lower() == "y"
        )

        # Display configuration
        console.print(
            "\nConfiguration:\n"
            f"[bold]Max threads[/bold]: {max_threads}\n"
            f"[bold]Time retry[/bold]: {config['time_retry']}\n"
            f"[bold]Selected profiles[/bold]: {', '.join(config['selected_profiles'])}\n"
            f"[bold]Run UI in the background[/bold]: {is_hide_ui}\n"
            f"To update the config, please edit the file config.json\n"
        )

        time.sleep(3)
        os.system("cls" if platform.system() == "Windows" else "clear")
        time.sleep(1)

        console.print("\n[bold green]Welcome to Nextgen Automation Team![/bold green]")
        console.print(
            "\n[bold green]Starting the program... (Ctrl + C onetime to stop the program)[/bold green]\n"
        )

        run_cli(Main(max_threads, is_hide_ui).start())

    except Exception as e:
        console.print(f"[red]Error app: {e}[/red]")
        sys.exit(1)
    else:
        console.print("\n[bold green]Run Done ![/bold green]\n")
